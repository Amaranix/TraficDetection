"""
Détection classique, sans apprentissage profond (cahier des charges, sujet 21) :
1. prétraitement : soustraction de fond OpenCV (MOG2) pour isoler ce qui bouge ;
2. extraction : nettoyage morphologique, contours externes, boîte et centroïde de chaque objet.
Ne connaît pas le type des véhicules : tout objet assez grand est un « vehicle ».
"""

from __future__ import annotations

import cv2
import numpy as np

from src.detection.yolo_detector import Detection

VEHICLE_CLASS_ID = -1
SHADOW = 127  # valeur que MOG2 donne aux ombres détectées


class ClassicalDetector:
    """Même interface que YOLODetector : detect(frame) -> list[Detection]."""

    def __init__(self, min_area_ratio: float = 0.0015, history: int = 500, var_threshold: float = 25) -> None:
        self.min_area_ratio = min_area_ratio
        self._bg = cv2.createBackgroundSubtractorMOG2(history=history, varThreshold=var_threshold, detectShadows=True)
        self._open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        self._close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))

    def detect(self, frame: np.ndarray) -> list[Detection]:
        mask = self._bg.apply(cv2.GaussianBlur(frame, (5, 5), 0))
        mask[mask == SHADOW] = 0  # les ombres ne sont pas des véhicules
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, self._open)    # enlève le bruit
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, self._close)  # recolle les morceaux d'un même véhicule
        mask = cv2.dilate(mask, self._open, iterations=2)

        min_area = self.min_area_ratio * frame.shape[0] * frame.shape[1]
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        detections = []
        for c in contours:
            if cv2.contourArea(c) < min_area:
                continue
            x, y, w, h = cv2.boundingRect(c)
            detections.append(Detection((float(x), float(y), float(x + w), float(y + h)), 1.0,
                                        VEHICLE_CLASS_ID, "vehicle"))
        return detections
