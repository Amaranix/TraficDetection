"""Tests de la logique pure : comptage, vitesse, base de données, export."""

import csv
import sqlite3

import cv2
import numpy as np
import pytest

from src.analysis.speed_calculator import SpeedCalculator
from src.config import CalibrationConfig
from src.counting.line_counter import CrossingEvent, LineCounter
from src.db.database import DatabaseManager
from src.detection.yolo_detector import Detection
from src.io.exporter import Exporter
from src.io.video_reader import VideoReader
from src.tracking.byte_tracker import ByteTracker, Track
from src.visualization.annotator import Annotator


def track_at(track_id: int, x: float, y: float) -> Track:
    """Track dont le centroïde (centre bas de la bbox) est en (x, y)."""
    return Track(track_id, (x - 5, y - 10, x + 5, y), 0.9, 2, "car")


def make_counter() -> LineCounter:
    # Ligne horizontale y=50 de x=10 à x=90 sur une frame 100x100
    return LineCounter((0.1, 0.5), (0.9, 0.5), frame_width=100, frame_height=100, cooldown_frames=5)


def test_crossing_counted_once_and_events_are_per_frame():
    counter = make_counter()
    counter.update([track_at(1, 50, 40)], 0)
    state = counter.update([track_at(1, 50, 60)], 1)
    assert state.total_out() == 1 and state.total_in() == 0
    assert len(state.events) == 1

    state = counter.update([track_at(1, 50, 70)], 2)
    assert state.events == []
    assert state.total_out() == 1


def test_counter_forgets_vehicles_gone_for_long():
    from src.counting.line_counter import FORGET_AFTER_FRAMES

    counter = make_counter()
    counter.update([track_at(1, 50, 40)], 0)
    counter.update([track_at(1, 50, 60)], 1)
    counter.update([track_at(2, 50, 40)], FORGET_AFTER_FRAMES)
    assert 1 in counter._prev_side  # encore dans le délai
    counter.update([track_at(2, 50, 40)], FORGET_AFTER_FRAMES + 2)
    assert set(counter._prev_side) == {2} and 1 not in counter._last_counted_frame
    assert counter.state.total_out() == 1  # les compteurs ne bougent pas


def test_crossing_back_within_cooldown_is_ignored():
    counter = make_counter()
    counter.update([track_at(1, 50, 40)], 0)
    counter.update([track_at(1, 50, 60)], 1)
    state = counter.update([track_at(1, 50, 40)], 2)
    assert state.total_in() + state.total_out() == 1


def test_speed_estimated_from_vehicle_size():
    # Boîte de 10 px de long, 5 px/frame à 10 FPS -> une demi-voiture (2,25 m) par frame = 81 km/h
    calc = SpeedCalculator(fps=10)
    speeds = {}
    for f in range(5):
        speeds = calc.update([track_at(1, 10 + 5 * f, 50)], f)
    assert calc.is_estimate
    assert abs(speeds[1] - 81.0) < 1e-6


def test_stopped_vehicle_has_zero_speed():
    calc = SpeedCalculator(fps=10)
    for f in range(6):
        speeds = calc.update([track_at(1, 50, 50)], f)
    assert speeds[1] == 0.0


def test_speed_history_forgets_absent_tracks():
    calc = SpeedCalculator(fps=10)
    calc.update([track_at(1, 10, 50)], 0)
    calc.update([], 100)
    assert calc.history == {}


def test_db_timestamp_uses_video_fps(tmp_path):
    db = DatabaseManager(tmp_path / "test.db")
    event = CrossingEvent(frame_idx=50, track_id=1, class_name="car", direction="IN", position=(1.0, 2.0))
    db.insert_event("s1", event, fps=25.0, speed=40.0)
    with sqlite3.connect(tmp_path / "test.db") as conn:
        (timestamp_s,) = conn.execute("SELECT timestamp_s FROM crossings").fetchone()
    assert timestamp_s == 2.0
    assert db.get_session_stats("s1")["total_in"] == 1


def test_exporter_counts_all_events_across_frames(tmp_path):
    counter = make_counter()
    exporter = Exporter(tmp_path, "test", 100, 100, fps=10, save_video=False)
    for f, y in enumerate([40, 60, 70]):
        state = counter.update([track_at(1, 50, y)], f)
        exporter.write_events(state)
    summary = exporter.finalize(counter.state)

    assert summary["events_count"] == 1
    with (tmp_path / "test_events.csv").open(encoding="utf-8") as f:
        assert len(list(csv.DictReader(f))) == 1


def test_video_reader_resizes_frames(tmp_path):
    path = tmp_path / "clip.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 20, (200, 100))
    for _ in range(3):
        writer.write(np.zeros((100, 200, 3), dtype=np.uint8))
    writer.release()

    reader = VideoReader(path, resize_width=100)
    frames = list(reader)
    assert reader.fps == 20
    assert len(frames) == 3
    assert frames[0][1].shape == (reader.height, reader.width, 3) == (50, 100, 3)


def test_annotator_draws_without_changing_input(blank_frame):
    counter = make_counter()
    state = counter.update([track_at(1, 50, 40)], 0)
    annotator = Annotator(1280, 720, [counter])
    out = annotator.annotate(blank_frame, [track_at(1, 50, 40)], state, {1: 42.0})
    assert out.shape == blank_frame.shape
    assert out.any() and not blank_frame.any()


def test_tracker_keeps_majority_class():
    tracker = ByteTracker()
    car = Detection((100, 100, 200, 180), 0.9, 2, "car")
    bus = Detection((102, 101, 202, 181), 0.9, 5, "bus")
    for det in [car, car, car, bus]:
        tracks = tracker.update([det], frame_shape=(720, 1280))
    assert len(tracks) == 1 and tracks[0].class_name == "car"


def test_tracker_vote_favors_large_clear_views():
    # Bus vu petit et flou (pris pour une voiture), puis grand et net
    tracker = ByteTracker()
    far = [Detection((100, 100, 140 + 4 * i, 130 + 3 * i), 0.4, 2, "car") for i in range(4)]
    near = [Detection((100, 100, 160 + 20 * i, 145 + 15 * i), 0.9, 5, "bus") for i in range(2)]
    for det in far + near:
        tracks = tracker.update([det], frame_shape=(720, 1280))
    assert len(tracks) == 1 and tracks[0].class_name == "bus"


def test_tracker_vote_follows_recent_frames():
    # Long passé en "car" puis le même ID devient un bus : seules les 30 dernières frames comptent
    tracker = ByteTracker()
    for cls_id, name, n in [(2, "car", 60), (5, "bus", 31)]:
        for _ in range(n):
            tracks = tracker.update([Detection((100, 100, 200, 180), 0.9, cls_id, name)], frame_shape=(720, 1280))
    assert len(tracks) == 1 and tracks[0].class_name == "bus"


def test_perspective_calibration_same_speed_near_and_far():
    # Trapèze : 10 m de large font 50 px en haut (loin) et 100 px en bas (près)
    calc = SpeedCalculator(
        fps=10,
        ground_points_px=[(25, 0), (75, 0), (100, 100), (0, 100)], ground_size_m=(10, 20),
    )
    for f in range(5):
        speeds = calc.update([track_at(1, 30 + 5 * f, 0), track_at(2, 10 + 10 * f, 100)], f)
    assert abs(speeds[1] - 36.0) < 1e-3
    assert abs(speeds[2] - 36.0) < 1e-3


def test_speed_keeps_last_valid_value_and_is_absent_before():
    calc = SpeedCalculator(fps=10)
    for f in range(4):
        assert 1 not in calc.update([track_at(1, 10 + 5 * f, 50)], f)
    speeds = calc.update([track_at(1, 30, 50)], 4)
    assert abs(speeds[1] - 81.0) < 1e-6
    speeds = calc.update([track_at(1, 5000, 50)], 5)  # saut aberrant (> 160 km/h)
    assert abs(speeds[1] - 81.0) < 1e-6


def test_unknown_speed_is_empty_in_csv(tmp_path):
    counter = make_counter()
    exporter = Exporter(tmp_path, "test", 100, 100, fps=10, save_video=False)
    counter.update([track_at(1, 50, 40)], 0)
    exporter.write_events(counter.update([track_at(1, 50, 60)], 1), speeds={})
    exporter.finalize(counter.state)
    with (tmp_path / "test_events.csv").open(encoding="utf-8") as f:
        assert next(csv.DictReader(f))["speed_kmh"] == ""


def test_ground_points_require_dimensions():
    with pytest.raises(ValueError):
        CalibrationConfig(ground_points=[(0, 0), (1, 0), (1, 1), (0, 1)])


def test_centroid_exactly_on_line_still_counts():
    counter = make_counter()
    for f, y in enumerate([40, 50, 60]):
        state = counter.update([track_at(1, 50, y)], f)
    assert state.total_out() == 1
