"""Floutage (pixellisation) des plaques et des têtes de piétons avant affichage et export."""

from __future__ import annotations

import cv2
import numpy as np

Box = tuple[float, float, float, float]


def _pixelate(frame: np.ndarray, x1: float, y1: float, x2: float, y2: float) -> None:
    h_img, w_img = frame.shape[:2]
    xa, ya = max(0, int(x1)), max(0, int(y1))
    xb, yb = min(w_img, int(x2)), min(h_img, int(y2))
    if xb - xa < 2 or yb - ya < 2:
        return
    region = frame[ya:yb, xa:xb]
    small = cv2.resize(region, (max(1, (xb - xa) // 6), max(1, (yb - ya) // 6)), interpolation=cv2.INTER_AREA)
    frame[ya:yb, xa:xb] = cv2.resize(small, (xb - xa, yb - ya), interpolation=cv2.INTER_NEAREST)


def blur_privacy(frame: np.ndarray, vehicle_boxes: list[Box], person_boxes: list[Box]) -> np.ndarray:
    """Retourne une copie de la frame avec plaques et têtes pixellisées."""
    out = frame.copy()
    for x1, y1, x2, y2 in vehicle_boxes:
        w, h = x2 - x1, y2 - y1
        # shortcut: zone de plaque supposée (bas-centre de la boîte, avant ou arrière), sans détecteur
        # de plaques ; passer à un modèle de détection de plaques si des plaques restent lisibles
        _pixelate(out, x1 + 0.2 * w, y2 - 0.35 * h, x2 - 0.2 * w, y2)
    for x1, y1, x2, y2 in person_boxes:
        _pixelate(out, x1, y1, x2, y1 + 0.3 * (y2 - y1))
    return out
