"""Tests du détecteur YOLO (modèle simulé), du lancement des analyses et de la ligne de commande."""

import subprocess
import sys
from types import SimpleNamespace

import cv2
import numpy as np

import src.api as api
import src.detection.yolo_detector as yolo
import src.pipeline as pipeline
from src.config import Config, LineConfig
from src.db.database import DatabaseManager
from tests.unit.test_classical import moving_box_frames


class FakeBox:
    def __init__(self, xyxy, conf, cls):
        self.xyxy, self.conf, self.cls = [np.array(xyxy, dtype=float)], [conf], [cls]


class FakeYOLO:
    """Remplace ultralytics.YOLO : enregistre les appels et renvoie des boîtes fixes."""

    def __init__(self, path, task):
        self.path, self.device, self.calls = path, None, []

    def to(self, device):
        self.device = device

    def predict(self, **kwargs):
        self.calls.append(kwargs)
        return [SimpleNamespace(boxes=[FakeBox([10, 20, 30, 40], 0.9, 2), FakeBox([0, 0, 5, 5], 0.4, 9)]),
                SimpleNamespace(boxes=None)]


def test_yolo_detector_converts_boxes(monkeypatch):
    monkeypatch.setattr(yolo, "YOLO", FakeYOLO)
    det = yolo.YOLODetector("models/m.pt", confidence_threshold=0.4, iou_threshold=0.6, classes=[2])
    assert det._model.device == "cpu" and det.model_name == "m"

    found = det.detect(np.zeros((50, 50, 3), dtype=np.uint8))
    assert [(d.class_name, d.bbox, d.confidence) for d in found] == [
        ("car", (10.0, 20.0, 30.0, 40.0), 0.9), ("9", (0.0, 0.0, 5.0, 5.0), 0.4)]
    assert found[0].centroid == (20.0, 40.0) and found[0].center == (20.0, 30.0)
    call = det._model.calls[0]
    assert call["conf"] == 0.4 and call["iou"] == 0.6 and call["classes"] == [2]


def test_yolo_detector_skips_empty_frames_and_exported_models(monkeypatch):
    monkeypatch.setattr(yolo, "YOLO", FakeYOLO)
    det = yolo.YOLODetector("models/m_openvino_model")  # format exporté : pas de .to(device)
    assert det._model.device is None
    assert det.classes == list(yolo.COCO_VEHICLE_CLASSES)
    assert det.detect(np.zeros((0, 0, 3), dtype=np.uint8)) == [] and det._model.calls == []


def test_launch_pipeline_starts_process_and_releases_log(monkeypatch, tmp_path):
    seen = {}

    def fake_popen(cmd, cwd, stdout, stderr, creationflags):
        seen["cmd"], seen["log"] = cmd, stdout
        return SimpleNamespace(pid=4242)

    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    pid = api.launch_pipeline(tmp_path / "v.mp4", tmp_path / "c.yaml", "abc", tmp_path / "out",
                              tmp_path / "t.db", tmp_path / "log.txt")
    assert pid == 4242
    assert seen["cmd"][:3] == [sys.executable, "-m", "src.pipeline"] and "abc" in seen["cmd"]
    assert seen["log"].closed  # le fichier n'est plus tenu ouvert par l'API


def test_web_video_failure_keeps_going(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=1, stderr="codec absent"))
    pipeline._to_web_video(tmp_path / "a.mp4", tmp_path / "b.mp4")
    assert "codec absent" in capsys.readouterr().out


def test_write_image_replaces_atomically(tmp_path):
    target = tmp_path / "preview.jpg"
    pipeline._write_image(target, np.zeros((10, 10, 3), dtype=np.uint8))
    assert target.exists() and not (tmp_path / "preview.tmp.jpg").exists()


def test_command_line_analysis(monkeypatch, capsys, tmp_path):
    video = tmp_path / "v.avi"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 20, (320, 200))
    for f in moving_box_frames():
        writer.write(f)
    writer.release()
    cfg = Config(lines=[LineConfig(name="Centre")])
    cfg.model.method = "classical"  # pas de poids YOLO nécessaires
    cfg.video.resize_width = None
    cfg.export.save_video = False
    cfg.to_yaml(tmp_path / "c.yaml")

    monkeypatch.setattr(sys, "argv", ["pipeline", "--input", str(video), "--config", str(tmp_path / "c.yaml"),
                                      "--output", str(tmp_path / "out"), "--db", str(tmp_path / "t.db")])
    pipeline.main()

    out = capsys.readouterr().out
    assert "Terminé (done)" in out
    (session,) = DatabaseManager(tmp_path / "t.db").list_sessions()
    assert session["status"] == "done" and session["total_in"] + session["total_out"] == 1
