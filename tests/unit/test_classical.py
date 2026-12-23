"""Tests de la méthode classique du cahier des charges : MOG2 + contours + suivi par distance."""

import cv2
import numpy as np

from src.config import Config, LineConfig
from src.counting.line_counter import LineCounter
from src.db.database import DatabaseManager
from src.detection.classical_detector import ClassicalDetector
from src.detection.yolo_detector import Detection
from src.pipeline import run
from src.tracking.centroid_tracker import CentroidTracker


def moving_box_frames(n=60, h=200, w=320):
    """Fond gris fixe, puis un « véhicule » blanc qui descend de y=20 à y=180."""
    frames = []
    for i in range(n):
        f = np.full((h, w, 3), 90, dtype=np.uint8)
        if i >= 20:  # MOG2 apprend d'abord le fond
            y = 20 + (i - 20) * 4
            cv2.rectangle(f, (140, y), (180, y + 25), (255, 255, 255), -1)
        frames.append(f)
    return frames


def test_mog2_isolates_the_moving_object():
    det = ClassicalDetector()
    found = [det.detect(f) for f in moving_box_frames()]
    assert all(d == [] for d in found[:20])  # fond seul : rien
    assert all(len(d) == 1 for d in found[30:50])
    x1, y1, x2, y2 = found[40][0].bbox
    assert 130 <= x1 <= 145 and 175 <= x2 <= 190 and found[40][0].class_name == "vehicle"


def test_centroid_tracker_keeps_identity_and_forgets_lost_objects():
    tracker = CentroidTracker(max_missing=2)
    ids = [tracker.update([Detection((100, y, 120, y + 20), 1, -1, "vehicle")], (200, 320))[0].track_id
           for y in range(20, 100, 5)]
    assert set(ids) == {ids[0]}  # un seul véhicule, un seul identifiant
    far = tracker.update([Detection((280, 10, 300, 30), 1, -1, "vehicle")], (200, 320))
    assert far[0].track_id != ids[0]  # trop loin : nouveau véhicule
    for _ in range(3):
        tracker.update([], (200, 320))
    assert tracker._objects == {}


def test_two_close_objects_get_two_identities():
    tracker = CentroidTracker()
    a, b = Detection((100, 50, 120, 70), 1, -1, "vehicle"), Detection((140, 50, 160, 70), 1, -1, "vehicle")
    first = {t.track_id for t in tracker.update([a, b], (200, 320))}
    second = {t.track_id for t in tracker.update([b, a], (200, 320))}
    assert len(first) == 2 and first == second


def test_classical_chain_counts_one_crossing():
    det, tracker = ClassicalDetector(), CentroidTracker()
    counter = LineCounter((0.1, 0.5), (0.9, 0.5), 320, 200)
    for i, f in enumerate(moving_box_frames()):
        state = counter.update(tracker.update(det.detect(f), f.shape[:2]), i)
    assert state.total_in() + state.total_out() == 1


def test_pipeline_runs_in_classical_mode(tmp_path):
    video = tmp_path / "v.avi"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 20, (320, 200))
    for f in moving_box_frames():
        writer.write(f)
    writer.release()

    cfg = Config(lines=[LineConfig(name="Centre")])
    cfg.model.method = "classical"
    cfg.video.resize_width = None
    db = DatabaseManager(tmp_path / "t.db")
    db.create_session("s1", "v.avi", str(tmp_path / "out"), "")
    summary = run(video, cfg, db, "s1", tmp_path / "out")
    assert summary["method"] == "classical"
    assert summary["grand_total_in"] + summary["grand_total_out"] == 1
    assert set(summary["total_in"]) | set(summary["total_out"]) == {"vehicle"}  # pas de type de véhicule
