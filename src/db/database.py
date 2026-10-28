"""
Module de gestion de la base de données SQLite pour l'historique des franchissements.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from datetime import datetime


class DatabaseManager:
    def __init__(self, db_path: str | Path = "data/omniroute.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        """Crée la table des événements si elle n'existe pas."""
        with self._connect() as conn:
            conn.execute("""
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
                    created_at TEXT
                )
            """)
            conn.commit()

    def insert_event(self, session_id: str, event, speed: float = 0.0) -> None:
        """Insère un événement de franchissement en base de données."""
        timestamp = datetime.now().isoformat()
        with self._connect() as conn:
            conn.execute("""
                INSERT INTO crossings (
                    session_id, frame_id, timestamp_s, track_id,
                    class_name, direction, speed_kmh, x, y, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                session_id,
                event.frame_idx,
                event.frame_idx / 30.0,  # Approximation du timestamp
                event.track_id,
                event.class_name,
                event.direction,
                speed,
                event.position[0],
                event.position[1],
                timestamp
            ))
            conn.commit()

    def get_session_stats(self, session_id: str) -> dict:
        """Récupère les statistiques globales d'une session."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT
                    SUM(CASE WHEN direction = 'IN' THEN 1 ELSE 0 END) as total_in,
                    SUM(CASE WHEN direction = 'OUT' THEN 1 ELSE 0 END) as total_out,
                    COUNT(*) as total_events,
                    AVG(speed_kmh) as avg_speed
                FROM crossings
                WHERE session_id = ?
            """, (session_id,))
            row = cursor.fetchone()
            return {
                "total_in": row["total_in"] or 0,
                "total_out": row["total_out"] or 0,
                "total_events": row["total_events"] or 0,
                "avg_speed": round(row["avg_speed"] or 0.0, 1)
            }

    def get_events(self, session_id: str) -> list[dict]:
        """Récupère tous les événements d'une session."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM crossings WHERE session_id = ? ORDER BY frame_id ASC
            """, (session_id,))
            return [dict(row) for row in cursor.fetchall()]
