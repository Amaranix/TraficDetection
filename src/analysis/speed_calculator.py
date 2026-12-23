"""
Estimation de la vitesse des véhicules suivis.

Deux modes :
  - automatique (par défaut) : la taille connue de chaque type de véhicule sert de règle.
    Un véhicule parcourt N fois sa propre longueur à l'image -> N x sa longueur réelle.
    La perspective est prise en compte d'elle-même (un véhicule lointain est plus petit),
    sans aucun réglage par vidéo. Erreur typique 20-30 % : c'est une estimation.
  - calibré : un rectangle réel au sol (homographie), plus précis mais à mesurer par vidéo.
"""

from __future__ import annotations

from collections import deque

import cv2
import numpy as np

# Dimensions moyennes (longueur, largeur) en mètres
VEHICLE_SIZE_M: dict[str, tuple[float, float]] = {
    "car": (4.5, 1.8),
    "motorcycle": (2.1, 0.8),
    "bus": (12.0, 2.5),
    "truck": (8.0, 2.5),
}
MIN_SPEED_KMH = 5.0    # en dessous : bruit de détection, le véhicule est considéré à l'arrêt
MAX_SPEED_KMH = 160.0  # au-dessus : mesure aberrante, ignorée


class SpeedCalculator:
    def __init__(
        self,
        fps: float,
        history_len: int = 15,
        ground_points_px: list[tuple[float, float]] | None = None,
        ground_size_m: tuple[float, float] | None = None,
    ) -> None:
        """
        ground_points_px : 4 coins d'un rectangle réel au sol (haut-gauche, haut-droit,
        bas-droit, bas-gauche) en pixels ; ground_size_m : (largeur, longueur) en mètres.
        Sans eux, la vitesse est estimée par la taille des véhicules.
        """
        self.fps = fps
        self.history_len = history_len
        self._homography: np.ndarray | None = None
        if ground_points_px is not None:
            w, length = ground_size_m
            dst = np.float32([[0, 0], [w, 0], [w, length], [0, length]])
            self._homography = cv2.getPerspectiveTransform(np.float32(ground_points_px), dst)
        # track_id -> deque de (centroïde px, frame, largeur px, hauteur px)
        self.history: dict[int, deque[tuple[np.ndarray, int, float, float]]] = {}
        self._last_speed: dict[int, float] = {}

    @property
    def is_estimate(self) -> bool:
        """True en mode automatique (vitesse approximative)."""
        return self._homography is None

    def update(self, tracks: list, frame_idx: int) -> dict[int, float]:
        """
        Retourne {track_id: vitesse_kmh} lissée sur les dernières frames.
        0.0 = véhicule à l'arrêt ; absent tant qu'aucune mesure fiable n'existe.
        """
        speeds = {}
        for track in tracks:
            x1, y1, x2, y2 = track.bbox
            history = self.history.setdefault(track.track_id, deque(maxlen=self.history_len))
            history.append((np.asarray(track.centroid, dtype=float), frame_idx, x2 - x1, y2 - y1))

            if len(history) >= 5:
                time_s = (history[-1][1] - history[0][1]) / self.fps
                if time_s > 0:
                    speed_kmh = self._distance_m(history, track.class_name) / time_s * 3.6
                    if speed_kmh < MIN_SPEED_KMH:
                        self._last_speed[track.track_id] = 0.0
                    elif speed_kmh <= MAX_SPEED_KMH:
                        self._last_speed[track.track_id] = speed_kmh

            if track.track_id in self._last_speed:
                speeds[track.track_id] = self._last_speed[track.track_id]

        # Oublie les véhicules absents depuis plus d'une fenêtre, sinon la mémoire grossit sur les longues vidéos
        self.history = {k: v for k, v in self.history.items() if frame_idx - v[-1][1] <= self.history_len}
        self._last_speed = {k: v for k, v in self._last_speed.items() if k in self.history}
        return speeds

    def _distance_m(self, history: deque, class_name: str) -> float:
        start, end = history[0][0], history[-1][0]
        if self._homography is not None:
            pts = cv2.perspectiveTransform(np.float32([[start, end]]), self._homography)[0]
            return float(np.linalg.norm(pts[1] - pts[0]))

        disp = end - start
        dist_px = float(np.linalg.norm(disp))
        if dist_px == 0:
            return 0.0
        ux, uy = abs(disp[0]) / dist_px, abs(disp[1]) / dist_px
        # Étendue de la boîte dans le sens du mouvement, médiane pour lisser le bruit de détection
        extent_px = float(np.median([ux * w + uy * h for _, _, w, h in history]))
        length_m, width_m = VEHICLE_SIZE_M.get(class_name, VEHICLE_SIZE_M["car"])
        # En diagonale, la boîte englobe aussi la largeur du véhicule (0 dans l'axe, max à 45°)
        extent_m = length_m + width_m * 2 * ux * uy
        return dist_px / extent_px * extent_m if extent_px > 0 else 0.0
