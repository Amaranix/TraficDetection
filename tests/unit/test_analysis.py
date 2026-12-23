"""Tests des fonctions d'analyse : lignes multiples, congestion, floutage, carte de chaleur,
rapport Excel, base de données et pipeline complet (détecteur simulé, sans modèle YOLO)."""

import json
import sqlite3
from io import BytesIO

import cv2
import numpy as np
import pandas as pd
import pytest

from src.analysis.traffic import Heatmap, QueueMonitor, congestion_level, od_matrix
from src.config import Config, LineConfig, ZoneConfig
from src.counting.line_counter import CounterState, LineCounter
from src.db.database import DatabaseManager
from src.detection.yolo_detector import Detection
from src.io.report import build_excel
from src.pipeline import run
from src.tracking.byte_tracker import Track
from src.visualization.privacy import blur_privacy


def track_at(track_id: int, x: float, y: float) -> Track:
    return Track(track_id, (x - 5, y - 10, x + 5, y), 0.9, 2, "car")


def test_crossing_outside_segment_is_ignored():
    # Ligne de x=10 à x=40 : un véhicule qui passe à x=80 franchit son prolongement, pas la ligne
    counter = LineCounter((0.1, 0.5), (0.4, 0.5), 100, 100, name="Voie A")
    counter.update([track_at(1, 80, 40)], 0)
    assert counter.update([track_at(1, 80, 60)], 1).events == []
    counter.update([track_at(2, 20, 40)], 2)
    events = counter.update([track_at(2, 20, 60)], 3).events
    assert [e.line_name for e in events] == ["Voie A"]


def test_merged_state_sums_lines():
    a, b = LineCounter((0, 0.5), (0.5, 0.5), 100, 100, name="A"), LineCounter((0.5, 0.5), (1, 0.5), 100, 100, name="B")
    for counter, x in ((a, 20), (b, 80)):
        counter.update([track_at(1, x, 40)], 0)
        counter.update([track_at(1, x, 60)], 1)
    merged = CounterState.merged([a.state, b.state])
    assert merged.total_out() == 2 and len(merged.events) == 2


def test_line_names_must_be_unique():
    with pytest.raises(ValueError):
        Config(lines=[LineConfig(name="X"), LineConfig(name="X")])


@pytest.mark.parametrize("vehicles,occupancy,speed,expected", [
    (0, 0.0, None, "fluide"),
    (5, 0.05, 40.0, "fluide"),
    (5, 0.05, 20.0, "dense"),
    (5, 0.20, None, "dense"),
    (5, 0.05, 3.0, "bouché"),
    (2, 0.40, 30.0, "bouché"),
])
def test_congestion_level(vehicles, occupancy, speed, expected):
    assert congestion_level(vehicles, occupancy, speed) == expected


def test_blur_hides_plate_zone_only():
    rng = np.random.default_rng(0)
    frame = rng.integers(0, 255, (100, 100, 3), dtype=np.uint8)
    out = blur_privacy(frame, [(0, 0, 100, 100)], [])
    assert not np.array_equal(out[80:100, 30:70], frame[80:100, 30:70])  # bas-centre : plaque
    assert np.array_equal(out[0:50], frame[0:50])                          # haut du véhicule intact


def test_heatmap_highlights_visited_area():
    heat = Heatmap(100, 100)
    for _ in range(20):
        heat.add([(50, 50)])
    out = heat.render(np.zeros((100, 100, 3), dtype=np.uint8))
    assert out[50, 50].any() and not out[0, 0].any()


def test_db_migrates_old_crossings_table(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE crossings (id INTEGER PRIMARY KEY, session_id TEXT, direction TEXT)")
    DatabaseManager(path)
    with sqlite3.connect(path) as conn:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(crossings)")}
    assert "line_name" in cols


class FakeDetector:
    """Une voiture qui descend de y=20 à y=80 (franchit y=50) et un piéton immobile."""

    def __init__(self):
        self.i = 0

    def detect(self, frame):
        y = 20 + 2 * self.i
        self.i += 1
        return [Detection((90, y - 20, 110, y), 0.9, 2, "car"), Detection((10, 10, 20, 40), 0.9, 0, "0")]


def test_pipeline_end_to_end(tmp_path):
    video = tmp_path / "v.avi"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 20, (200, 100))
    for _ in range(30):
        writer.write(np.full((100, 200, 3), 120, dtype=np.uint8))
    writer.release()

    cfg = Config(lines=[LineConfig(name="Voie A", expected_direction="IN")],
                 zones=[ZoneConfig(name="Trottoir", points=[(0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)])])
    cfg.video.resize_width = None
    cfg.analysis.speed_limit_kmh = 1
    db = DatabaseManager(tmp_path / "t.db")
    db.create_session("s1", "v.avi", str(tmp_path / "out"), "")
    summary = run(video, cfg, db, "s1", tmp_path / "out", detector=FakeDetector())

    assert summary["status"] == "done" and summary["grand_total_out"] == 1
    assert summary["per_line"] == {"Voie A": {"IN": 0, "OUT": 1}}
    session = db.get_session("s1")
    assert session["status"] == "done" and session["frames_done"] == 30 and session["progress"] == 1.0
    assert {a["kind"] for a in db.get_alerts("s1")} == {"vitesse", "contresens"}
    assert len(db.get_samples("s1")) >= 1
    assert {q["zone"] for q in db.get_queue_samples("s1")} == {"Trottoir"}
    for name in ("result_annotated.mp4", "result_web.mp4", "result_events.csv", "result_summary.json",
                 "heatmap.jpg", "preview.jpg"):
        assert (tmp_path / "out" / name).exists(), name
    assert json.loads((tmp_path / "out" / "result_summary.json").read_text(encoding="utf-8"))["speed_is_estimate"]

    sheets = pd.read_excel(BytesIO(build_excel(db, "s1")), sheet_name=None)
    assert {"Résumé", "Passages", "Par ligne", "Alertes", "Congestion"} <= set(sheets)


def test_pipeline_stops_on_request(tmp_path, monkeypatch):
    video = tmp_path / "v.avi"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 20, (200, 100))
    for _ in range(30):
        writer.write(np.zeros((100, 200, 3), dtype=np.uint8))
    writer.release()
    monkeypatch.setattr("src.pipeline.PREVIEW_EVERY_S", 0.0)

    cfg = Config()
    cfg.video.resize_width = None
    db = DatabaseManager(tmp_path / "t.db")
    db.create_session("s1", "v.avi", str(tmp_path / "out"), "")
    db.set_status("s1", "stopping")
    summary = run(video, cfg, db, "s1", tmp_path / "out", detector=FakeDetector())
    assert summary["status"] == "stopped"
    assert db.get_session("s1")["status"] == "stopped"
    assert summary["frames_processed"] == 1


def test_queue_monitor_measures_stop_and_wait():
    zone = np.array([[0, 0], [100, 0], [100, 100], [0, 100]], dtype=np.float32)
    monitor = QueueMonitor({"Feu": zone})
    car = track_at(1, 50, 50)
    for t in range(4):  # arrêté 3 s dans la zone
        stopped, done = monitor.update([car], {1: 0.0}, float(t))
        assert stopped == {"Feu": 1} and done == []
    stopped, done = monitor.update([car], {1: 30.0}, 4.0)  # repart
    assert stopped == {"Feu": 0}
    assert done == [{"zone": "Feu", "track_id": 1, "class_name": "car", "start_s": 0.0, "wait_s": 4.0}]


def test_queue_monitor_ignores_short_stops_and_closes_lost_vehicles():
    zone = np.array([[0, 0], [100, 0], [100, 100], [0, 100]], dtype=np.float32)
    monitor = QueueMonitor({"Feu": zone})
    monitor.update([track_at(1, 50, 50)], {1: 0.0}, 0.0)
    assert monitor.update([track_at(1, 50, 50)], {1: 20.0}, 0.5)[1] == []  # 0,5 s : ignoré
    for t in range(3):
        monitor.update([track_at(2, 50, 50)], {2: 0.0}, float(t))
    _, done = monitor.update([], {}, 5.0)  # disparu depuis plus de 2 s
    assert [w["wait_s"] for w in done] == [2.0]


def test_od_matrix_uses_first_and_last_line():
    events = [
        {"track_id": 1, "line_name": "Nord", "frame_id": 1, "class_name": "car"},
        {"track_id": 1, "line_name": "Est", "frame_id": 9, "class_name": "car"},
        {"track_id": 2, "line_name": "Nord", "frame_id": 2, "class_name": "bus"},
        {"track_id": 2, "line_name": "Sud", "frame_id": 8, "class_name": "bus"},
        {"track_id": 3, "line_name": "Nord", "frame_id": 3, "class_name": "car"},  # une seule ligne : ignoré
        {"track_id": 4, "line_name": "Nord", "frame_id": 4, "class_name": "car"},
        {"track_id": 4, "line_name": "Est", "frame_id": 7, "class_name": "car"},
    ]
    assert od_matrix(events) == [
        {"origin": "Nord", "destination": "Est", "class_name": "car", "count": 2},
        {"origin": "Nord", "destination": "Sud", "class_name": "bus", "count": 1},
    ]
