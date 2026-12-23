"""
Base SQLite : sessions d'analyse, passages, échantillons de congestion et alertes.
Le traitement (processus de fond) écrit pendant que l'interface lit : mode WAL.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS crossings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT,
    frame_id INTEGER,
    timestamp_s REAL,
    track_id INTEGER,
    class_name TEXT,
    direction TEXT,
    speed_kmh REAL,
    x REAL,
    y REAL,
    created_at TEXT,
    line_name TEXT
);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    video TEXT,
    status TEXT,            -- queued | running | stopping | stopped | done | error
    progress REAL DEFAULT 0,
    frames_done INTEGER DEFAULT 0,
    total_frames INTEGER,
    fps REAL,
    speed_is_estimate INTEGER,
    pid INTEGER,
    output_dir TEXT,
    config_yaml TEXT,
    started_at TEXT,
    finished_at TEXT,
    error TEXT
);
CREATE TABLE IF NOT EXISTS samples (
    session_id TEXT,
    t_s REAL,
    vehicles INTEGER,
    occupancy REAL,
    mean_speed REAL,
    level TEXT
);
CREATE TABLE IF NOT EXISTS alerts (
    session_id TEXT,
    t_s REAL,
    kind TEXT,              -- vitesse | contresens | congestion
    track_id INTEGER,
    line_name TEXT,
    detail TEXT
);
CREATE TABLE IF NOT EXISTS queue_samples (
    session_id TEXT,
    t_s REAL,
    zone TEXT,
    stopped INTEGER         -- véhicules arrêtés dans la zone
);
CREATE TABLE IF NOT EXISTS waits (
    session_id TEXT,
    zone TEXT,
    track_id INTEGER,
    class_name TEXT,
    start_s REAL,
    wait_s REAL
);
CREATE INDEX IF NOT EXISTS idx_queue_samples_session ON queue_samples(session_id);
CREATE INDEX IF NOT EXISTS idx_waits_session ON waits(session_id);
CREATE INDEX IF NOT EXISTS idx_crossings_session ON crossings(session_id);
CREATE INDEX IF NOT EXISTS idx_samples_session ON samples(session_id);
CREATE INDEX IF NOT EXISTS idx_alerts_session ON alerts(session_id);
"""


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class DatabaseManager:
    def __init__(self, db_path: str | Path = "data/omniroute.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        return conn

    def _write(self, sql: str, params: tuple = ()) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute(sql, params)

    def _read(self, sql: str, params: tuple = ()) -> list[dict]:
        with closing(self._connect()) as conn:
            return [dict(row) for row in conn.execute(sql, params).fetchall()]

    def _init_db(self) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute("PRAGMA journal_mode=WAL")
            # Bases créées avant les lignes multiples : ajouter la colonne avant de créer l'index
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(crossings)")}
            if cols and "line_name" not in cols:
                conn.execute("ALTER TABLE crossings ADD COLUMN line_name TEXT")
            conn.executescript(SCHEMA)

    # ------------------------------------------------------------------
    # Sessions
    # ------------------------------------------------------------------

    def create_session(self, session_id: str, video: str, output_dir: str, config_yaml: str,
                       status: str = "running") -> None:
        self._write(
            "INSERT INTO sessions (id, video, status, output_dir, config_yaml, started_at) VALUES (?, ?, ?, ?, ?, ?)",
            (session_id, video, status, output_dir, config_yaml, _now()),
        )

    def mark_launched(self, session_id: str, pid: int) -> None:
        """Session sortie de la file : en cours, avec le processus qui la traite.
        Sans effet si l'analyse a déjà fini (ou échoué) entre-temps : son statut final est conservé."""
        self._write("UPDATE sessions SET status = 'running', pid = ?, started_at = ? WHERE id = ? AND status = 'queued'",
                    (pid, _now(), session_id))

    def start_session(self, session_id: str, *, total_frames: int, fps: float, speed_is_estimate: bool, pid: int) -> None:
        self._write(
            "UPDATE sessions SET total_frames = ?, fps = ?, speed_is_estimate = ?, pid = ? WHERE id = ?",
            (total_frames, fps, int(speed_is_estimate), pid, session_id),
        )

    def update_progress(self, session_id: str, frames_done: int, progress: float) -> None:
        self._write("UPDATE sessions SET frames_done = ?, progress = ? WHERE id = ?", (frames_done, progress, session_id))

    def set_status(self, session_id: str, status: str, error: str | None = None) -> None:
        finished = _now() if status in ("done", "stopped", "error") else None
        self._write(
            "UPDATE sessions SET status = ?, error = COALESCE(?, error), finished_at = COALESCE(?, finished_at) WHERE id = ?",
            (status, error, finished, session_id),
        )

    def get_session(self, session_id: str) -> dict | None:
        rows = self._read("SELECT rowid AS number, * FROM sessions WHERE id = ?", (session_id,))
        return rows[0] if rows else None

    def list_sessions(self) -> list[dict]:
        return self._read("""
            SELECT s.rowid AS number, s.*,
                   SUM(CASE WHEN c.direction = 'IN' THEN 1 ELSE 0 END) AS total_in,
                   SUM(CASE WHEN c.direction = 'OUT' THEN 1 ELSE 0 END) AS total_out
            FROM sessions s LEFT JOIN crossings c ON c.session_id = s.id
            GROUP BY s.id ORDER BY s.started_at DESC
        """)

    # ------------------------------------------------------------------
    # Données de session
    # ------------------------------------------------------------------

    def insert_event(self, session_id: str, event, *, fps: float, speed: float | None = None) -> None:
        """Insère un passage ; speed=None si aucune vitesse fiable (NULL, ignoré par AVG)."""
        self._write("""
            INSERT INTO crossings (
                session_id, frame_id, timestamp_s, track_id, class_name, direction,
                speed_kmh, x, y, created_at, line_name
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            session_id, event.frame_idx, event.frame_idx / fps, event.track_id, event.class_name,
            event.direction, speed, event.position[0], event.position[1], _now(), event.line_name,
        ))

    def insert_sample(self, session_id: str, t_s: float, vehicles: int, occupancy: float,
                      mean_speed: float | None, level: str) -> None:
        self._write(
            "INSERT INTO samples VALUES (?, ?, ?, ?, ?, ?)",
            (session_id, t_s, vehicles, occupancy, mean_speed, level),
        )

    def insert_alert(self, session_id: str, t_s: float, kind: str, detail: str,
                     track_id: int | None = None, line_name: str | None = None) -> None:
        self._write(
            "INSERT INTO alerts VALUES (?, ?, ?, ?, ?, ?)",
            (session_id, t_s, kind, track_id, line_name, detail),
        )

    def get_session_stats(self, session_id: str) -> dict:
        row = self._read("""
            SELECT
                SUM(CASE WHEN direction = 'IN' THEN 1 ELSE 0 END) AS total_in,
                SUM(CASE WHEN direction = 'OUT' THEN 1 ELSE 0 END) AS total_out,
                COUNT(*) AS total_events,
                AVG(speed_kmh) AS avg_speed
            FROM crossings WHERE session_id = ?
        """, (session_id,))[0]
        return {
            "total_in": row["total_in"] or 0,
            "total_out": row["total_out"] or 0,
            "total_events": row["total_events"] or 0,
            "avg_speed": round(row["avg_speed"], 1) if row["avg_speed"] is not None else None,
        }

    def get_events(self, session_id: str) -> list[dict]:
        return self._read("SELECT * FROM crossings WHERE session_id = ? ORDER BY frame_id", (session_id,))

    def get_samples(self, session_id: str) -> list[dict]:
        return self._read("SELECT * FROM samples WHERE session_id = ? ORDER BY t_s", (session_id,))

    def insert_queue_sample(self, session_id: str, t_s: float, zone: str, stopped: int) -> None:
        self._write("INSERT INTO queue_samples VALUES (?, ?, ?, ?)", (session_id, t_s, zone, stopped))

    def insert_wait(self, session_id: str, wait: dict) -> None:
        self._write("INSERT INTO waits VALUES (?, ?, ?, ?, ?, ?)",
                    (session_id, wait["zone"], wait["track_id"], wait["class_name"], wait["start_s"], wait["wait_s"]))

    def get_queue_samples(self, session_id: str) -> list[dict]:
        return self._read("SELECT * FROM queue_samples WHERE session_id = ? ORDER BY t_s", (session_id,))

    def get_waits(self, session_id: str) -> list[dict]:
        return self._read("SELECT * FROM waits WHERE session_id = ? ORDER BY start_s", (session_id,))

    def get_alerts(self, session_id: str) -> list[dict]:
        return self._read("SELECT * FROM alerts WHERE session_id = ? ORDER BY t_s", (session_id,))
