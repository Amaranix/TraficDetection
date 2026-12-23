"""Rapport Excel d'une session : résumé, passages, détail par ligne, alertes, congestion."""

from __future__ import annotations

from io import BytesIO

import pandas as pd

from src.analysis.traffic import od_matrix
from src.db.database import DatabaseManager
from src.detection.yolo_detector import CLASS_LABELS_FR


def build_excel(db: DatabaseManager, session_id: str) -> bytes:
    session = db.get_session(session_id) or {}
    stats = db.get_session_stats(session_id)
    events = pd.DataFrame(db.get_events(session_id))
    if not events.empty:
        events["class_name"] = events["class_name"].map(lambda c: CLASS_LABELS_FR.get(c, c))
    alerts = pd.DataFrame(db.get_alerts(session_id))
    samples = pd.DataFrame(db.get_samples(session_id))
    od = pd.DataFrame(od_matrix(db.get_events(session_id)))
    waits = pd.DataFrame(db.get_waits(session_id))

    summary = pd.DataFrame([
        ("Vidéo", session.get("video")),
        ("Début", session.get("started_at")),
        ("Fin", session.get("finished_at")),
        ("Statut", session.get("status")),
        ("Entrées (IN)", stats["total_in"]),
        ("Sorties (OUT)", stats["total_out"]),
        ("Vitesse moyenne au passage (km/h)", stats["avg_speed"]),
        ("Vitesse", "estimée (taille des véhicules)" if session.get("speed_is_estimate") else "calibrée"),
        ("Alertes", len(alerts)),
    ], columns=["Indicateur", "Valeur"])

    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        summary.to_excel(xw, sheet_name="Résumé", index=False)
        if not events.empty:
            cols = ["timestamp_s", "line_name", "track_id", "class_name", "direction", "speed_kmh"]
            events[cols].to_excel(xw, sheet_name="Passages", index=False)
            per_line = events.pivot_table(index=["line_name", "class_name"], columns="direction",
                                          values="track_id", aggfunc="count", fill_value=0)
            per_line.to_excel(xw, sheet_name="Par ligne")
        if not alerts.empty:
            alerts.drop(columns="session_id").to_excel(xw, sheet_name="Alertes", index=False)
        if not samples.empty:
            samples.drop(columns="session_id").to_excel(xw, sheet_name="Congestion", index=False)
        if not od.empty:
            od.pivot_table(index="origin", columns="destination", values="count", aggfunc="sum",
                           fill_value=0).to_excel(xw, sheet_name="Origine-destination")
        if not waits.empty:
            waits.drop(columns="session_id").to_excel(xw, sheet_name="Attentes", index=False)
    return buf.getvalue()
