"""Indicateurs de trafic : congestion, files d'attente, origine-destination, carte de chaleur."""

from __future__ import annotations

from collections import Counter

import cv2
import numpy as np

CONGESTION_ALERT_S = 10.0  # durée de « bouché » continue avant une alerte
MIN_WAIT_S = 1.0           # attente plus courte : simple ralentissement, ignorée
LOST_AFTER_S = 2.0         # véhicule absent plus longtemps : sorti de la zone (et non masqué un instant)


def congestion_level(vehicles: int, occupancy: float, mean_speed: float | None) -> str:
    """
    Niveau de trafic dans la zone d'intérêt.

    occupancy : surface des véhicules / surface de la zone (indépendant de la résolution).
    mean_speed : vitesse moyenne des véhicules mesurés (0 = à l'arrêt), None si inconnue.
    Seuils empiriques, à ajuster selon les scènes.
    """
    if vehicles == 0:
        return "fluide"
    slow = mean_speed is not None and mean_speed < 10
    if occupancy >= 0.30 or (slow and vehicles >= 3):
        return "bouché"
    if occupancy >= 0.15 or (mean_speed is not None and mean_speed < 25):
        return "dense"
    return "fluide"


class Heatmap:
    """Accumule les positions des véhicules pour montrer les zones les plus fréquentées."""

    SCALE = 4  # grille 4x plus petite que l'image : suffisant et léger

    def __init__(self, width: int, height: int) -> None:
        self.width, self.height = width, height
        self._grid = np.zeros((height // self.SCALE + 1, width // self.SCALE + 1), dtype=np.float32)

    def add(self, points: list[tuple[float, float]]) -> None:
        for x, y in points:
            gx, gy = int(x) // self.SCALE, int(y) // self.SCALE
            if 0 <= gy < self._grid.shape[0] and 0 <= gx < self._grid.shape[1]:
                self._grid[gy, gx] += 1

    def render(self, background: np.ndarray) -> np.ndarray:
        """Superpose la carte de chaleur (bleu = rare, rouge = fréquent) sur une image BGR."""
        heat = cv2.GaussianBlur(self._grid, (0, 0), sigmaX=3)
        heat = cv2.resize(heat, (self.width, self.height), interpolation=cv2.INTER_LINEAR)
        if heat.max() <= 0:
            return background.copy()
        heat_u8 = (255 * heat / heat.max()).astype(np.uint8)
        colored = cv2.applyColorMap(heat_u8, cv2.COLORMAP_JET)
        mask = (heat_u8 > 8)[..., None]
        blended = cv2.addWeighted(background, 0.45, colored, 0.55, 0)
        return np.where(mask, blended, background)


class QueueMonitor:
    """
    Files d'attente : véhicules arrêtés (vitesse mesurée 0) dans des zones, et durée de leur arrêt.
    Une attente se termine quand le véhicule repart, sort de la zone ou disparaît plus de LOST_AFTER_S.
    """

    def __init__(self, zones: dict[str, np.ndarray]) -> None:
        self.zones = zones  # nom -> polygone en pixels (float32)
        self._waiting: dict[tuple[str, int], dict] = {}  # (zone, track_id) -> attente en cours

    def update(self, tracks: list, speeds: dict[int, float], t_s: float) -> tuple[dict[str, int], list[dict]]:
        """Retourne (véhicules arrêtés par zone, attentes terminées)."""
        stopped = {name: 0 for name in self.zones}
        finished = []
        for name, polygon in self.zones.items():
            for track in tracks:
                key = (name, track.track_id)
                inside = cv2.pointPolygonTest(polygon, track.centroid, False) >= 0
                if inside and speeds.get(track.track_id) == 0.0:
                    stopped[name] += 1
                    wait = self._waiting.setdefault(key, {"zone": name, "track_id": track.track_id,
                                                          "class_name": track.class_name, "start_s": t_s})
                    wait["last_s"] = t_s
                elif key in self._waiting:
                    finished.append(self._close(key, t_s))
        for key in [k for k, w in self._waiting.items() if t_s - w["last_s"] > LOST_AFTER_S]:
            finished.append(self._close(key, self._waiting[key]["last_s"]))
        return stopped, [w for w in finished if w["wait_s"] >= MIN_WAIT_S]

    def flush(self, t_s: float) -> list[dict]:
        """Fin de vidéo : clôt les attentes encore en cours."""
        return [w for w in (self._close(k, t_s) for k in list(self._waiting)) if w["wait_s"] >= MIN_WAIT_S]

    def _close(self, key: tuple[str, int], end_s: float) -> dict:
        wait = self._waiting.pop(key)
        return {"zone": wait["zone"], "track_id": wait["track_id"], "class_name": wait["class_name"],
                "start_s": wait["start_s"], "wait_s": end_s - wait["start_s"]}


def od_matrix(events: list[dict]) -> list[dict]:
    """
    Matrice origine-destination : pour chaque véhicule, première ligne franchie -> dernière ligne franchie.
    Les véhicules qui n'ont franchi qu'une seule ligne ne sont pas comptés (trajet inconnu).
    `events` : passages avec track_id, line_name, frame_id, class_name.
    """
    paths: dict[int, list[dict]] = {}
    for e in sorted(events, key=lambda e: e["frame_id"]):
        paths.setdefault(e["track_id"], []).append(e)
    counts = Counter(
        (p[0]["line_name"], p[-1]["line_name"], p[-1]["class_name"])
        for p in paths.values() if p[0]["line_name"] != p[-1]["line_name"]
    )
    return [{"origin": o, "destination": d, "class_name": c, "count": n} for (o, d, c), n in sorted(counts.items())]
