"""
Pipeline complet d'analyse d'une vidéo : détection, suivi, comptage par ligne, vitesse,
congestion, alertes, floutage, exports et enregistrement en base.

Utilisé par l'interface (lancé en processus de fond, il continue même si le navigateur est fermé)
et en ligne de commande :
    python -m src.pipeline --input data/input/video.mp4 [--config configs/default.yaml]
"""

from __future__ import annotations

import argparse
import contextlib
import os
import subprocess
import time
import uuid
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np

from src.analysis.speed_calculator import SpeedCalculator
from src.analysis.traffic import CONGESTION_ALERT_S, Heatmap, QueueMonitor, congestion_level
from src.config import Config
from src.counting.line_counter import CounterState, LineCounter
from src.db.database import DatabaseManager
from src.detection.classical_detector import ClassicalDetector
from src.detection.yolo_detector import CLASS_LABELS_FR, YOLODetector
from src.io.exporter import Exporter
from src.io.video_reader import VideoReader
from src.tracking.byte_tracker import ByteTracker
from src.tracking.centroid_tracker import CentroidTracker
from src.visualization.annotator import Annotator
from src.visualization.privacy import blur_privacy

PERSON_CLASS = 0
PREVIEW_EVERY_S = 1.0  # fréquence de mise à jour de l'aperçu et de la progression (temps réel)


def run(
    video_path: str | Path,
    cfg: Config,
    db: DatabaseManager,
    session_id: str,
    output_dir: Path,
    detector=None,
) -> dict:
    """Analyse la vidéo et retourne le résumé. `detector` est injectable pour les tests."""
    reader = VideoReader(video_path, resize_width=cfg.video.resize_width)
    width, height, fps = reader.width, reader.height, reader.fps

    classical = cfg.model.method == "classical"
    if detector is None:
        classes = cfg.model.classes + ([PERSON_CLASS] if cfg.privacy.blur_people else [])
        detector = ClassicalDetector() if classical else YOLODetector(
            cfg.model.path, cfg.model.confidence_threshold, cfg.model.iou_threshold, cfg.model.device, classes)
    tracker = CentroidTracker() if classical else ByteTracker(
        track_activation_threshold=cfg.tracker.track_activation_threshold,
        lost_track_buffer=cfg.tracker.lost_track_buffer,
        minimum_matching_threshold=cfg.tracker.minimum_matching_threshold,
        frame_rate=max(1, round(fps)),
        minimum_consecutive_frames=cfg.tracker.minimum_consecutive_frames,
    )
    counters = [LineCounter(line.start, line.end, width, height, line.crossing_cooldown_frames, name=line.name)
                for line in cfg.lines]
    expected = {line.name: line.expected_direction for line in cfg.lines}
    roi_px = np.array([[x * width, y * height] for x, y in cfg.roi.points], dtype=np.float32)
    roi_area = cv2.contourArea(roi_px) or float(width * height)
    zones_px = {z.name: np.array([[x * width, y * height] for x, y in z.points], dtype=np.float32) for z in cfg.zones}
    queues = QueueMonitor(zones_px)

    calib = cfg.calibration
    speed = SpeedCalculator(
        fps,
        ground_points_px=[(x * width, y * height) for x, y in calib.ground_points] if calib.ground_points else None,
        ground_size_m=(calib.ground_width_m, calib.ground_length_m),
    )
    vis = cfg.visualization
    annotator = Annotator(width, height, counters, roi_px, speed.is_estimate, zones_px,
                          line_color=vis.line_color, in_color=vis.in_color, out_color=vis.out_color,
                          box_thickness=vis.box_thickness, text_scale=vis.text_scale,
                          show_trajectories=cfg.export.show_trajectories)
    exporter = Exporter(output_dir, "result", width, height, fps,
                        save_video=cfg.export.save_video, save_csv=cfg.export.save_csv, save_json=cfg.export.save_json)
    heatmap = Heatmap(width, height)
    db.start_session(session_id, total_frames=len(reader), fps=fps, speed_is_estimate=speed.is_estimate,
                     pid=os.getpid())

    min_area = cfg.model.min_box_area * width * height
    limit = cfg.analysis.speed_limit_kmh
    speeding_alerted: set[int] = set()
    jam_since: float | None = None
    jam_alerted = False
    next_sample_t = 0.0
    last_tick = 0.0
    frames_done = 0
    last_frame = None
    status = "done"

    try:
        for frame_idx, frame in reader:
            t_s = frame_idx / fps
            detections = detector.detect(frame)
            people = [d for d in detections if d.class_id == PERSON_CLASS]
            vehicles = [d for d in detections if d.class_id != PERSON_CLASS
                        and (d.bbox[2] - d.bbox[0]) * (d.bbox[3] - d.bbox[1]) >= min_area]
            in_roi = [d for d in vehicles if cv2.pointPolygonTest(roi_px, d.centroid, False) >= 0]

            tracks = tracker.update(in_roi, frame_shape=frame.shape[:2])
            speeds = speed.update(tracks, frame_idx)
            state = CounterState.merged([c.update(tracks, frame_idx) for c in counters])
            heatmap.add([t.centroid for t in tracks])

            for event in state.events:
                v = speeds.get(event.track_id)
                db.insert_event(session_id, event, fps=fps, speed=v)
                if limit and v is not None and v > limit and event.track_id not in speeding_alerted:
                    speeding_alerted.add(event.track_id)
                    db.insert_alert(session_id, t_s, "vitesse", f"{CLASS_LABELS_FR.get(event.class_name, event.class_name)} à {v:.0f} km/h (limite {limit:.0f})",
                                    event.track_id, event.line_name)
                wanted = expected[event.line_name]
                if wanted and event.direction != wanted:
                    db.insert_alert(session_id, t_s, "contresens",
                                    f"{CLASS_LABELS_FR.get(event.class_name, event.class_name)} passé en {event.direction} (attendu {wanted})",
                                    event.track_id, event.line_name)
            exporter.write_events(state, speeds)

            stopped, finished_waits = queues.update(tracks, speeds, t_s)
            for wait in finished_waits:
                db.insert_wait(session_id, wait)

            if t_s >= next_sample_t:
                next_sample_t += 1.0
                measured = [speeds[t.track_id] for t in tracks if t.track_id in speeds]
                mean_speed = float(np.mean(measured)) if measured else None
                occupancy = sum((t.bbox[2] - t.bbox[0]) * (t.bbox[3] - t.bbox[1]) for t in tracks) / roi_area
                level = congestion_level(len(tracks), occupancy, mean_speed)
                db.insert_sample(session_id, t_s, len(tracks), occupancy, mean_speed, level)
                for zone, n in stopped.items():
                    db.insert_queue_sample(session_id, t_s, zone, n)
                if level == "bouché":
                    jam_since = t_s if jam_since is None else jam_since
                    if t_s - jam_since >= CONGESTION_ALERT_S and not jam_alerted:
                        jam_alerted = True
                        db.insert_alert(session_id, t_s, "congestion", f"trafic bouché depuis {CONGESTION_ALERT_S:.0f} s")
                else:
                    jam_since, jam_alerted = None, False

            if cfg.privacy.blur_plates or cfg.privacy.blur_people:
                frame = blur_privacy(frame,
                                     [d.bbox for d in vehicles] if cfg.privacy.blur_plates else [],
                                     [d.bbox for d in people] if cfg.privacy.blur_people else [])
            annotated = annotator.annotate(frame, tracks, state, speeds)
            exporter.write_frame(annotated)
            frames_done += 1
            last_frame = frame

            now = time.monotonic()
            if now - last_tick >= PREVIEW_EVERY_S:
                last_tick = now
                _write_image(output_dir / "preview.jpg", annotated)
                db.update_progress(session_id, frames_done, min(frames_done / max(len(reader), 1), 1.0))
                if (db.get_session(session_id) or {}).get("status") == "stopping":
                    status = "stopped"
                    break
    except Exception as exc:
        status = "error"
        db.set_status(session_id, "error", f"{type(exc).__name__}: {exc}")
        raise
    finally:
        totals = CounterState.merged([c.state for c in counters])
        per_line = {c.name: {"IN": c.state.total_in(), "OUT": c.state.total_out()} for c in counters}
        summary = exporter.finalize(totals, input_video_name=Path(video_path).name, extra={
            "per_line": per_line,
            "speed_is_estimate": speed.is_estimate,
            "method": cfg.model.method,
            "status": status,
        })
        for wait in queues.flush(frames_done / fps):
            db.insert_wait(session_id, wait)
        if last_frame is not None:
            _write_image(output_dir / "heatmap.jpg", heatmap.render(last_frame))
        if cfg.export.save_video and frames_done:
            _to_web_video(output_dir / "result_annotated.mp4", output_dir / "result_web.mp4")
        db.update_progress(session_id, frames_done, 1.0 if status == "done" else frames_done / max(len(reader), 1))
        if status != "error":
            db.set_status(session_id, status)
    return summary


def _write_image(path: Path, image: np.ndarray) -> None:
    """Écrit puis remplace d'un coup, pour que l'interface ne lise jamais une image à moitié écrite."""
    tmp = path.with_suffix(".tmp.jpg")
    cv2.imwrite(str(tmp), image)
    # Image en cours de lecture par l'interface (Windows) : la suivante la remplacera
    with contextlib.suppress(OSError):
        os.replace(tmp, path)


def _to_web_video(src: Path, dst: Path) -> None:
    """Réencode en H.264 : le codec mp4v d'OpenCV n'est pas lu par les navigateurs."""
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(src),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", str(dst)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        # La vidéo mp4v reste téléchargeable ; seule la lecture dans le navigateur manquera
        print(f"[WARN] Vidéo web non créée : {result.stderr.strip()[:300]}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyse de trafic sur une vidéo")
    parser.add_argument("--input", default=None, help="Chemin de la vidéo (défaut : video.input_path)")
    parser.add_argument("--config", default="configs/default.yaml")
    parser.add_argument("--output", default=None, help="Dossier racine des résultats (défaut : video.output_path)")
    parser.add_argument("--session", default=None, help="Session déjà créée par l'interface")
    parser.add_argument("--db", default="data/omniroute.db")
    args = parser.parse_args()

    cfg = Config.from_yaml(args.config)
    video = args.input or str(cfg.video.input_path)
    db = DatabaseManager(args.db)
    session_id = args.session or uuid.uuid4().hex[:12]
    output_dir = Path(args.output or cfg.video.output_path) / session_id
    output_dir.mkdir(parents=True, exist_ok=True)
    if args.session is None:
        db.create_session(session_id, Path(video).name, str(output_dir),
                          Path(args.config).read_text(encoding="utf-8"))

    print(f"Session {session_id} - {video}")
    summary = run(video, cfg, db, session_id, output_dir)
    print(f"Terminé ({summary['status']}) : IN={summary['grand_total_in']} OUT={summary['grand_total_out']} "
          f"en {summary['frames_processed']} frames ({summary['fps_processing']} FPS)")
    print(f"Résultats : {output_dir}")


if __name__ == "__main__":
    main()
