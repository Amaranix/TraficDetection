"""
Module de calcul de vitesse et de densité de trafic.
"""

from __future__ import annotations

from collections import deque
import numpy as np

class SpeedCalculator:
    def __init__(self, pixels_per_meter: float, fps: float, history_len: int = 15) -> None:
        self.ppm = pixels_per_meter
        self.fps = fps
        self.history_len = history_len
        # Dictionnaire : track_id -> deque de (position_centroid, timestamp_frame)
        self.history: dict[int, deque[tuple[np.ndarray, int]]] = {}

    def update(self, tracks: list, frame_idx: int) -> dict[int, float]:
        """
        Calcule la vitesse lissée pour chaque track_id.
        Retourne un dictionnaire {track_id: vitesse_kmh}.
        """
        speeds = {}
        for track in tracks:
            track_id = track.track_id
            centroid = np.array(track.centroid)

            if track_id not in self.history:
                self.history[track_id] = deque(maxlen=self.history_len)

            self.history[track_id].append((centroid, frame_idx))

            # Calcul de la vitesse sur l'historique lissé
            if len(self.history[track_id]) >= 5:
                p1, f1 = self.history[track_id][0]
                p2, f2 = self.history[track_id][-1]

                dist_px = np.linalg.norm(p2 - p1)
                dist_m = dist_px / self.ppm

                time_s = (f2 - f1) / self.fps

                if time_s > 0:
                    speed_mps = dist_m / time_s
                    speed_kmh = speed_mps * 3.6

                    # Filtrage et bornage pour éliminer les aberrations (2 à 150 km/h)
                    if 5.0 <= speed_kmh <= 160.0:
                        speeds[track_id] = speed_kmh

        return speeds

    def cleanup(self, active_track_ids: list[int]) -> None:
        """Supprime l'historique des tracks qui ne sont plus actifs."""
        self.history = {k: v for k, v in self.history.items() if k in active_track_ids}
