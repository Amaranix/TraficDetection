"""
Script de vérification Phase 4 : pipeline complet avec visualisation et export.
Génère la vidéo annotée, le CSV et le JSON dans data/output/.
Usage : python scripts/run_pipeline.py
"""

from __future__ import annotations

import time
from pathlib import Path

from src.config import Config
from src.detection.yolo_detector import YOLODetector
from src.io.video_reader import VideoReader
from src.io.exporter import Exporter
from src.tracking.byte_tracker import ByteTracker
from src.counting.line_counter import LineCounter
from src.visualization.annotator import Annotator


def main() -> None:
    config = Config.from_yaml("configs/default.yaml")

    video_path = Path(config.video.input_path)
    if not video_path.exists():
        print(f"[ERREUR] Vidéo introuvable : {video_path}")
        return

    print("=" * 60)
    print("  VEHICLE COUNTING PIPELINE — Phase 4")
    print("=" * 60)
    print(f"  Vidéo  : {video_path}")
    print(f"  Output : {config.video.output_path}")
    print(f"  Device : {config.model.device}")
    print("=" * 60)

    # --- Initialisation ---
    reader = VideoReader(video_path, resize_width=config.video.resize_width)

    detector = YOLODetector(
        model_path=config.model.path,
        confidence_threshold=config.model.confidence_threshold,
        iou_threshold=config.model.iou_threshold,
        device=config.model.device,
        classes=config.model.classes,
    )

    tracker = ByteTracker(
        track_activation_threshold=config.tracker.track_activation_threshold,
        lost_track_buffer=config.tracker.lost_track_buffer,
        minimum_matching_threshold=config.tracker.minimum_matching_threshold,
        frame_rate=config.tracker.frame_rate,
        minimum_consecutive_frames=config.tracker.minimum_consecutive_frames,
    )

    counter = LineCounter(
        line_start=config.line.start,
        line_end=config.line.end,
        frame_width=reader.width,
        frame_height=reader.height,
        cooldown_frames=config.line.crossing_cooldown_frames,
    )

    line_p1, line_p2 = counter.line_pixels
    vis_cfg = config.visualization

    annotator = Annotator(
        frame_width=reader.width,
        frame_height=reader.height,
        line_p1=line_p1,
        line_p2=line_p2,
        line_color=tuple(vis_cfg.line_color),
        in_color=tuple(vis_cfg.in_color),
        out_color=tuple(vis_cfg.out_color),
        box_thickness=vis_cfg.box_thickness,
        text_scale=vis_cfg.text_scale,
        show_trajectories=config.export.show_trajectories,
    )

    video_name = video_path.stem
    exporter = Exporter(
        output_dir=config.video.output_path,
        video_name=video_name,
        frame_width=reader.width,
        frame_height=reader.height,
        fps=reader.fps,
        save_video=config.export.save_video,
        save_csv=config.export.save_csv,
        save_json=config.export.save_json,
    )

    print(f"\n[OK] Pipeline prêt — {reader}")
    print(f"[OK] Ligne : {line_p1} → {line_p2}")
    print("\n[INFO] Traitement en cours...\n")

    # --- Boucle principale ---
    frame_times: list[float] = []
    prev_event_count = 0

    for frame_idx, frame in reader:
        t0 = time.perf_counter()

        detections = detector.detect(frame)
        tracks = tracker.update(detections, frame_shape=(frame.shape[0], frame.shape[1]))
        state = counter.update(tracks, frame_idx=frame_idx)

        # Écrire les nouveaux événements dans le CSV
        if len(state.events) > prev_event_count:
            exporter.write_events(state)
            prev_event_count = len(state.events)

        annotated = annotator.annotate(frame, tracks, state)
        exporter.write_frame(annotated)

        dt = time.perf_counter() - t0
        if frame_idx > 0:
            frame_times.append(dt)

        # Affichage progression toutes les 60 frames
        if frame_idx % 60 == 0:
            fps = 1.0 / dt if dt > 0 else 0
            pct = (frame_idx / max(reader.total_frames, 1)) * 100
            print(
                f"  [{pct:5.1f}%] Frame {frame_idx:5d} | "
                f"IN={state.total_in():3d} OUT={state.total_out():3d} | "
                f"{fps:.1f} FPS"
            )

    # --- Finalisation ---
    print()
    summary = exporter.finalize(state, input_video_name=video_path.name)

    avg_fps = 1.0 / (sum(frame_times) / len(frame_times)) if frame_times else 0

    print("\n" + "=" * 60)
    print("  RÉSULTATS FINAUX")
    print("=" * 60)
    print(f"  Frames traitées  : {summary['frames_processed']}")
    print(f"  Durée vidéo      : {summary['duration_s']}s")
    print(f"  FPS moyen        : {avg_fps:.1f}")
    print(f"  Total IN         : {summary['grand_total_in']}")
    print(f"  Total OUT        : {summary['grand_total_out']}")
    print(f"  Événements       : {summary['events_count']}")
    print("\n  Par classe :")
    for cls in sorted(set(list(summary["total_in"]) + list(summary["total_out"]))):
        print(f"    {cls:<12} → IN: {summary['total_in'].get(cls,0):3d}  OUT: {summary['total_out'].get(cls,0):3d}")

    print("\n" + "=" * 60)
    if summary["grand_total_in"] + summary["grand_total_out"] > 0:
        print("✅ Phase 4 OK — vidéo annotée + exports générés")
    else:
        print("⚠️  Aucun franchissement compté")
    if avg_fps >= 8:
        print(f"✅ FPS OK — {avg_fps:.1f} FPS")
    else:
        print(f"⚠️  FPS bas — {avg_fps:.1f} FPS")
    print("=" * 60)


if __name__ == "__main__":
    main()
