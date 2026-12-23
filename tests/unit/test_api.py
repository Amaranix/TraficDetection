"""Tests de l'API : vidéos, file d'analyses, résultats et fichiers (sans modèle YOLO)."""

import os
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from src.api import create_app
from src.config import Config
from src.pipeline import run
from tests.unit.test_analysis import FakeDetector


def write_video(path: Path, frames: int = 30) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 20, (200, 100))
    for _ in range(frames):
        writer.write(np.full((100, 200, 3), 90, dtype=np.uint8))
    writer.release()


def session_body(**overrides) -> dict:
    body = {
        "video": "v.avi",
        "lines": [{"name": "Nord", "start": [0.1, 0.5], "end": [0.9, 0.5]},
                  {"name": "Sud", "start": [0.1, 0.9], "end": [0.9, 0.9]}],
        "roi": [[0, 0], [1, 0], [1, 1], [0, 1]],
        "zones": [{"name": "Feu", "points": [[0, 0], [0.3, 0], [0.3, 0.4], [0, 0.4]]}],
        "confidence": 0.3, "speed_limit": 1, "blur_plates": True, "blur_people": True,
    }
    return body | overrides


@pytest.fixture
def make_client(tmp_path):
    def factory(launcher):
        write_video(tmp_path / "data" / "input" / "v.avi")
        # Pas de redimensionnement : le détecteur simulé donne des positions pour une image 200x100
        config = tmp_path / "config.yaml"
        cfg = Config.from_yaml("configs/default.yaml")
        cfg.video.resize_width = None
        cfg.to_yaml(config)
        app = create_app(config_path=config, data_dir=tmp_path / "data", web_dist=tmp_path / "dist",
                         launcher=launcher, poll_s=0)
        return TestClient(app), app
    return factory


def idle_launcher(calls):
    def launch(video, config_path, session_id, output_root, db_path, log_path):
        calls.append(session_id)
        return os.getpid()  # processus vivant : l'analyse est considérée en cours
    return launch


def test_upload_lists_and_previews_video(make_client):
    client, _ = make_client(idle_launcher([]))
    r = client.post("/api/videos", files={"file": ("../evil.mp4", b"not really a video")})
    assert r.status_code == 200 and r.json() == {"name": "evil.mp4"}  # chemin retiré du nom
    assert client.post("/api/videos", files={"file": ("x.exe", b"x")}).status_code == 400
    assert {v["name"] for v in client.get("/api/videos").json()} == {"v.avi", "evil.mp4"}

    info = client.get("/api/videos/v.avi/info").json()
    assert info["fps"] == 20 and info["frames"] == 30
    frame = client.get("/api/videos/v.avi/frame.jpg")
    assert frame.status_code == 200 and frame.headers["content-type"] == "image/jpeg"
    assert client.get("/api/videos/absente.mp4/info").status_code == 404
    # Fichier accepté à l'envoi mais illisible : message clair, pas d'erreur serveur
    assert client.get("/api/videos/evil.mp4/info").status_code == 422
    assert client.get("/api/videos/evil.mp4/frame.jpg").status_code == 422


def test_invalid_settings_are_rejected_with_readable_messages(make_client):
    client, _ = make_client(idle_launcher([]))
    r = client.post("/api/sessions", json=session_body(roi=[[0, 0], [1, 1]]))
    assert r.status_code == 422
    assert any("au moins 3 points" in m for m in r.json()["detail"])


def test_queue_runs_one_analysis_at_a_time(make_client):
    calls = []
    client, app = make_client(idle_launcher(calls))
    first = client.post("/api/sessions", json=session_body()).json()
    second = client.post("/api/sessions", json=session_body()).json()
    assert first["status"] == "running" and second["status"] == "queued"
    assert calls == [first["id"]]
    assert {s["id"]: s["queue_position"] for s in client.get("/api/sessions").json()}[second["id"]] == 1

    app.state.db.set_status(first["id"], "done")
    app.state.tick()
    assert calls == [first["id"], second["id"]]
    assert client.get(f"/api/sessions/{second['id']}").json()["status"] == "running"


def test_stop_removes_queued_and_requests_stop_of_running(make_client):
    client, _ = make_client(idle_launcher([]))
    running = client.post("/api/sessions", json=session_body()).json()
    queued = client.post("/api/sessions", json=session_body()).json()
    assert client.post(f"/api/sessions/{queued['id']}/stop").json()["status"] == "stopped"
    assert client.post(f"/api/sessions/{running['id']}/stop").json()["status"] == "stopping"
    assert client.post(f"/api/sessions/{queued['id']}/stop").status_code == 409


def test_dead_process_is_marked_as_error(make_client):
    client, app = make_client(lambda *args: 999_999_999)  # PID qui n'existe pas
    s = client.post("/api/sessions", json=session_body()).json()
    app.state.tick()
    detail = client.get(f"/api/sessions/{s['id']}").json()
    assert detail["status"] == "error" and "processus" in detail["error"]


def test_results_and_files_of_a_finished_analysis(make_client):
    def inline_launcher(video, config_path, session_id, output_root, db_path, log_path):
        run(video, Config.from_yaml(config_path), app.state.db, session_id, output_root / session_id,
            detector=FakeDetector())
        return os.getpid()

    client, app = make_client(inline_launcher)
    sid = client.post("/api/sessions", json=session_body()).json()["id"]
    detail = client.get(f"/api/sessions/{sid}").json()
    assert detail["status"] == "done"
    assert detail["per_line"] == {"Nord": {"IN": 0, "OUT": 1}}
    assert detail["lines"] == ["Nord", "Sud"] and detail["zones"] == ["Feu"]
    assert {"video", "csv", "json", "heatmap", "preview"} <= set(detail["files"])

    assert len(client.get(f"/api/sessions/{sid}/events", params={"direction": "OUT"}).json()) == 1
    assert client.get(f"/api/sessions/{sid}/events", params={"class_name": "bus"}).json() == []
    assert {a["kind"] for a in client.get(f"/api/sessions/{sid}/alerts").json()} == {"vitesse"}
    assert client.get(f"/api/sessions/{sid}/od").json() == []  # une seule ligne franchie
    assert "Feu" in client.get(f"/api/sessions/{sid}/queues").json()["summary"]

    partial = client.get(f"/api/sessions/{sid}/files/video", headers={"Range": "bytes=0-99"})
    assert partial.status_code == 206 and len(partial.content) == 100  # avance rapide dans la vidéo
    report = client.get(f"/api/sessions/{sid}/files/report")
    assert report.status_code == 200 and report.content[:2] == b"PK"  # fichier xlsx
    assert client.get(f"/api/sessions/{sid}/files/config").status_code == 404
    assert client.get("/api/sessions/inconnue").status_code == 404


def test_serves_frontend_with_spa_fallback(make_client, tmp_path):
    client, _ = make_client(idle_launcher([]))
    assert client.get("/").status_code == 503  # interface pas encore compilée
    (tmp_path / "dist" / "assets").mkdir(parents=True)
    (tmp_path / "dist" / "index.html").write_text("<html>app</html>", encoding="utf-8")
    (tmp_path / "dist" / "assets" / "a.js").write_text("js", encoding="utf-8")
    assert client.get("/analyses/abc").text == "<html>app</html>"
    assert client.get("/assets/a.js").text == "js"
    assert client.get("/../../configs/default.yaml").text == "<html>app</html>"
    assert client.get("/api/inconnue").status_code == 404
