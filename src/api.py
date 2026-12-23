"""
API web : vidéos, analyses (avec file d'attente), résultats et fichiers.
Sert aussi l'interface React compilée (web/dist).

    uvicorn src.api:app --port 8000

Une seule analyse tourne à la fois (le processeur est saturé par la détection) ;
les suivantes attendent dans la file et démarrent automatiquement.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import threading
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Literal

import cv2
import psutil
import yaml
from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ValidationError

from src.analysis.traffic import od_matrix
from src.config import Config, LineConfig, ZoneConfig
from src.db.database import DatabaseManager
from src.io.report import build_excel
from src.io.video_reader import VideoReader

ROOT = Path(__file__).resolve().parents[1]
VIDEO_EXT = {".mp4", ".avi", ".mov", ".mkv"}
ACTIVE = ("running", "stopping")
FINISHED = ("done", "stopped", "error")
# Fichiers téléchargeables d'une analyse (liste fermée : aucun chemin fourni par le client)
FILES = {
    "video": ("result_web.mp4", "video/mp4"),
    "video_raw": ("result_annotated.mp4", "video/mp4"),
    "csv": ("result_events.csv", "text/csv"),
    "json": ("result_summary.json", "application/json"),
    "heatmap": ("heatmap.jpg", "image/jpeg"),
    "preview": ("preview.jpg", "image/jpeg"),
}


class SessionRequest(BaseModel):
    video: str
    lines: list[LineConfig]
    roi: list[tuple[float, float]]
    zones: list[ZoneConfig] = []
    confidence: float
    speed_limit: float | None = None
    blur_plates: bool = True
    blur_people: bool = True
    method: Literal["yolo", "classical"] = "yolo"


def launch_pipeline(video: Path, config_path: Path, session_id: str, output_root: Path, db_path: Path,
                    log_path: Path) -> int:
    """Lance l'analyse dans un processus séparé et retourne son PID."""
    # Le processus enfant garde sa propre copie du fichier : on ferme la nôtre (sinon un fichier ouvert par analyse)
    with log_path.open("w", encoding="utf-8") as log:
        proc = subprocess.Popen(
            [sys.executable, "-m", "src.pipeline", "--input", str(video), "--config", str(config_path),
             "--session", session_id, "--output", str(output_root), "--db", str(db_path)],
            cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    return proc.pid


def create_app(
    config_path: Path = ROOT / "configs" / "default.yaml",
    data_dir: Path = ROOT / "data",
    web_dist: Path = ROOT / "web" / "dist",
    launcher=launch_pipeline,
    poll_s: float = 2.0,
) -> FastAPI:
    input_dir = data_dir / "input"
    output_root = data_dir / "output"
    db = DatabaseManager(data_dir / "omniroute.db")
    base_cfg = Config.from_yaml(config_path)
    lock = threading.Lock()

    def tick() -> None:
        """Marque en erreur les analyses dont le processus a disparu, puis lance la suivante de la file."""
        with lock:
            sessions = db.list_sessions()
            busy = False
            for s in sessions:
                if s["status"] in ACTIVE:
                    if s["pid"] and not psutil.pid_exists(s["pid"]):
                        db.set_status(s["id"], "error",
                                      "Le processus d'analyse s'est arrêté. Voir log.txt dans le dossier de résultats.")
                    else:
                        busy = True
            queued = sorted((s for s in sessions if s["status"] == "queued"), key=lambda s: s["started_at"])
            if busy or not queued:
                return
            s = queued[0]
            out = Path(s["output_dir"])
            pid = launcher(input_dir / s["video"], out / "config.yaml", s["id"], output_root,
                           db.db_path, out / "log.txt")
            db.mark_launched(s["id"], pid)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        stop = threading.Event()

        def loop() -> None:
            while not stop.wait(poll_s):
                tick()

        if poll_s > 0:
            threading.Thread(target=loop, daemon=True).start()
        yield
        stop.set()

    app = FastAPI(title="Omniroute", lifespan=lifespan)
    app.state.tick = tick
    app.state.db = db

    def video_path(name: str) -> Path:
        path = input_dir / Path(name).name
        if path.suffix.lower() not in VIDEO_EXT or not path.is_file():
            raise HTTPException(404, f"Vidéo introuvable : {name}")
        return path

    def open_video(name: str) -> VideoReader:
        try:
            return VideoReader(video_path(name), resize_width=base_cfg.video.resize_width)
        except RuntimeError as exc:
            raise HTTPException(422, f"Vidéo illisible (fichier abîmé ou codec non pris en charge) : {name}") from exc

    def session_or_404(session_id: str) -> dict:
        s = db.get_session(session_id)
        if s is None:
            raise HTTPException(404, "Analyse introuvable")
        return s

    # ------------------------------------------------------------------ vidéos

    @app.get("/api/videos")
    def list_videos() -> list[dict]:
        if not input_dir.exists():
            return []
        files = [(p, p.stat()) for p in input_dir.iterdir() if p.suffix.lower() in VIDEO_EXT]
        return [{"name": p.name, "size_mb": round(st.st_size / 1e6, 1),
                 "modified": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")}
                for p, st in sorted(files, key=lambda f: f[1].st_mtime, reverse=True)]

    @app.post("/api/videos")
    def upload_video(file: UploadFile) -> dict:
        name = Path(file.filename or "").name
        if not name or name.startswith(".") or Path(name).suffix.lower() not in VIDEO_EXT:
            raise HTTPException(400, f"Format non pris en charge. Formats acceptés : {', '.join(sorted(VIDEO_EXT))}")
        input_dir.mkdir(parents=True, exist_ok=True)
        tmp = input_dir / f".{name}.part"
        try:
            with tmp.open("wb") as f:
                shutil.copyfileobj(file.file, f, length=4 * 1024 * 1024)
            tmp.replace(input_dir / name)
        except OSError as exc:
            tmp.unlink(missing_ok=True)  # ex. disque plein : ne pas laisser un fichier partiel
            raise HTTPException(507, "Envoi interrompu : espace disque insuffisant ou erreur d'écriture.") from exc
        return {"name": name}

    @app.get("/api/videos/{name}/info")
    def video_info(name: str) -> dict:
        reader = open_video(name)
        return {"name": name, "width": reader.width, "height": reader.height, "fps": reader.fps,
                "frames": reader.total_frames, "duration_s": round(reader.duration_seconds, 1)}

    @app.get("/api/videos/{name}/frame.jpg")
    def video_frame(name: str) -> Response:
        first = next(iter(open_video(name)), None)
        if first is None:
            raise HTTPException(422, f"Vidéo vide ou illisible : {name}")
        _, frame = first
        return Response(cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes(),
                        media_type="image/jpeg")

    # ------------------------------------------------------------------ analyses

    @app.get("/api/defaults")
    def defaults() -> dict:
        return {
            "lines": [line.model_dump() for line in base_cfg.lines],
            "roi": base_cfg.roi.points,
            "zones": [z.model_dump() for z in base_cfg.zones],
            "confidence": base_cfg.model.confidence_threshold,
            "speed_limit": base_cfg.analysis.speed_limit_kmh,
            "blur_plates": base_cfg.privacy.blur_plates,
            "blur_people": base_cfg.privacy.blur_people,
            "method": base_cfg.model.method,
        }

    @app.post("/api/sessions", status_code=201)
    def create_session(req: SessionRequest) -> dict:
        video = video_path(req.video)
        data = base_cfg.model_dump()
        data["lines"] = [line.model_dump() for line in req.lines]
        data["roi"] = {"points": req.roi}
        data["zones"] = [z.model_dump() for z in req.zones]
        data["model"]["confidence_threshold"] = req.confidence
        data["model"]["method"] = req.method
        data["analysis"]["speed_limit_kmh"] = req.speed_limit or None
        data["privacy"] = {"blur_plates": req.blur_plates, "blur_people": req.blur_people}
        try:
            cfg = Config.model_validate(data)
        except ValidationError as exc:
            raise HTTPException(422, [e["msg"].removeprefix("Value error, ") for e in exc.errors()]) from exc

        session_id = uuid.uuid4().hex[:12]
        out = output_root / session_id
        out.mkdir(parents=True, exist_ok=True)
        cfg.to_yaml(out / "config.yaml")
        db.create_session(session_id, video.name, str(out), (out / "config.yaml").read_text(encoding="utf-8"),
                          status="queued")
        tick()
        return session_detail(session_id)

    @app.get("/api/sessions")
    def list_sessions() -> list[dict]:
        sessions = db.list_sessions()
        queued = sorted((s for s in sessions if s["status"] == "queued"), key=lambda s: s["started_at"])
        position = {s["id"]: i + 1 for i, s in enumerate(queued)}
        return [_public(s) | {"queue_position": position.get(s["id"])} for s in sessions]

    @app.get("/api/sessions/{session_id}")
    def session_detail(session_id: str) -> dict:
        s = session_or_404(session_id)
        events = db.get_events(session_id)
        samples = db.get_samples(session_id)
        per_line: dict[str, dict[str, int]] = {}
        per_class: dict[str, dict[str, int]] = {}
        for e in events:
            per_line.setdefault(e["line_name"], {"IN": 0, "OUT": 0})[e["direction"]] += 1
            per_class.setdefault(e["class_name"], {"IN": 0, "OUT": 0})[e["direction"]] += 1
        eta_s = None
        if s["status"] in ACTIVE and s["frames_done"] and s["total_frames"] and s["started_at"]:
            elapsed = (datetime.now() - datetime.fromisoformat(s["started_at"])).total_seconds()
            eta_s = round(elapsed / s["frames_done"] * (s["total_frames"] - s["frames_done"]))
        out = Path(s["output_dir"])
        cfg = yaml.safe_load(s["config_yaml"] or "") or {}
        return _public(s) | {
            "stats": db.get_session_stats(session_id),
            "per_line": per_line,
            "per_class": per_class,
            "level": samples[-1]["level"] if samples else None,
            "alerts": len(db.get_alerts(session_id)),
            "eta_s": eta_s,
            "files": [k for k, (name, _) in FILES.items() if (out / name).exists()],
            "lines": [line["name"] for line in cfg.get("lines", [])],
            "zones": [z["name"] for z in cfg.get("zones", [])],
            "method": cfg.get("model", {}).get("method", "yolo"),
        }

    @app.post("/api/sessions/{session_id}/stop")
    def stop_session(session_id: str) -> dict:
        s = session_or_404(session_id)
        if s["status"] == "queued":
            db.set_status(session_id, "stopped")  # jamais lancée : retirée de la file
        elif s["status"] == "running":
            db.set_status(session_id, "stopping")
        else:
            raise HTTPException(409, "Cette analyse n'est pas en cours.")
        return session_detail(session_id)

    # ------------------------------------------------------------------ résultats

    @app.get("/api/sessions/{session_id}/events")
    def events(session_id: str, class_name: str | None = None, direction: str | None = None,
               line: str | None = None, min_speed: float | None = None) -> list[dict]:
        session_or_404(session_id)
        return [e for e in db.get_events(session_id)
                if (class_name is None or e["class_name"] == class_name)
                and (direction is None or e["direction"] == direction)
                and (line is None or e["line_name"] == line)
                and (min_speed is None or (e["speed_kmh"] is not None and e["speed_kmh"] >= min_speed))]

    @app.get("/api/sessions/{session_id}/alerts")
    def alerts(session_id: str) -> list[dict]:
        session_or_404(session_id)
        return db.get_alerts(session_id)

    @app.get("/api/sessions/{session_id}/samples")
    def samples(session_id: str) -> list[dict]:
        session_or_404(session_id)
        return db.get_samples(session_id)

    @app.get("/api/sessions/{session_id}/od")
    def od(session_id: str) -> list[dict]:
        session_or_404(session_id)
        return od_matrix(db.get_events(session_id))

    @app.get("/api/sessions/{session_id}/queues")
    def queues(session_id: str) -> dict:
        session_or_404(session_id)
        samples = db.get_queue_samples(session_id)
        waits = db.get_waits(session_id)
        summary = {}
        for zone in sorted({q["zone"] for q in samples}):
            zone_waits = [w["wait_s"] for w in waits if w["zone"] == zone]
            summary[zone] = {
                "max_stopped": max((q["stopped"] for q in samples if q["zone"] == zone), default=0),
                "vehicles_waited": len(zone_waits),
                "mean_wait_s": round(sum(zone_waits) / len(zone_waits), 1) if zone_waits else None,
                "max_wait_s": round(max(zone_waits), 1) if zone_waits else None,
            }
        return {"summary": summary, "samples": samples, "waits": waits}

    @app.get("/api/sessions/{session_id}/files/{key}")
    def session_file(session_id: str, key: str) -> Response:
        s = session_or_404(session_id)
        if key == "report":
            return Response(build_excel(db, session_id),
                            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            headers={"Content-Disposition": f'attachment; filename="omniroute_{session_id}.xlsx"'})
        if key not in FILES:
            raise HTTPException(404, "Fichier inconnu")
        name, media = FILES[key]
        path = Path(s["output_dir"]) / name
        if not path.exists():
            raise HTTPException(404, "Fichier pas encore disponible")
        headers = {"Cache-Control": "no-store"} if key == "preview" else None
        return FileResponse(path, media_type=media, headers=headers,
                            filename=None if key in ("preview", "heatmap", "video") else f"omniroute_{session_id}_{name}")

    # ------------------------------------------------------------------ interface

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str, request: Request) -> Response:
        if path.startswith("api/"):
            raise HTTPException(404, "Route inconnue")
        index = web_dist / "index.html"
        if not index.exists():
            return Response("Interface non compilée : lancez « npm run build » dans web/.", status_code=503)
        target = (web_dist / path).resolve()
        if path and target.is_file() and web_dist.resolve() in target.parents:
            return FileResponse(target)
        return FileResponse(index)  # routes de l'application (ex. /analyses/abc) gérées par React

    return app


def _public(s: dict) -> dict:
    """Champs de session exposés (sans le PID ni la configuration brute)."""
    return {k: v for k, v in s.items() if k not in ("pid", "config_yaml", "output_dir")}


app = create_app()
