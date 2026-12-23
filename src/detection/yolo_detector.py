"""
Détecteur de véhicules basé sur YOLOv8.
Filtre les détections par classe (COCO) et seuil de confiance.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from ultralytics import YOLO

# Mapping ID COCO → nom lisible
COCO_VEHICLE_CLASSES: dict[int, str] = {
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}
# Libellés affichés (ASCII : utilisables aussi dans les textes dessinés par OpenCV)
CLASS_LABELS_FR: dict[str, str] = {"car": "voiture", "motorcycle": "moto", "bus": "bus", "truck": "camion", "vehicle": "vehicule"}


@dataclass
class Detection:
    """Une détection unique sur une frame."""
    bbox: tuple[float, float, float, float]  # (x1, y1, x2, y2) en pixels
    confidence: float
    class_id: int
    class_name: str

    @property
    def centroid(self) -> tuple[float, float]:
        """Centre bas de la bounding box (point de contact avec le sol)."""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2, y2)

    @property
    def center(self) -> tuple[float, float]:
        """Centre géométrique de la bounding box."""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2, (y1 + y2) / 2)


class YOLODetector:
    """
    Wrapper YOLOv8 pour la détection de véhicules.

    Args:
        model_path: Chemin vers les poids .pt du modèle.
        confidence_threshold: Seuil de confiance minimum (0.0 - 1.0).
        iou_threshold: Seuil IoU pour le NMS.
        device: Périphérique d'inférence ("cpu", "cuda", "mps").
        classes: Liste des IDs de classes COCO à détecter.
    """

    def __init__(
        self,
        model_path: str | Path = "models/yolov8m.pt",
        confidence_threshold: float = 0.3,
        iou_threshold: float = 0.5,
        device: str = "cpu",
        classes: list[int] | None = None,
    ) -> None:
        self.model_path = Path(model_path)
        self.confidence_threshold = confidence_threshold
        self.iou_threshold = iou_threshold
        self.device = device
        self.classes = classes or list(COCO_VEHICLE_CLASSES.keys())

        # Chargement du modèle
        self._model = YOLO(str(self.model_path), task="detect")
        if self.model_path.suffix == ".pt":  # les formats exportés (OpenVINO...) choisissent leur device à l'inférence
            self._model.to(device)

    def detect(self, frame: np.ndarray) -> list[Detection]:
        """
        Détecte les véhicules dans une frame.

        Args:
            frame: Image BGR (numpy array HxWx3).

        Returns:
            Liste de Detection, vide si aucun véhicule trouvé.
        """
        if frame is None or frame.size == 0:
            return []

        results = self._model.predict(
            source=frame,
            conf=self.confidence_threshold,
            iou=self.iou_threshold,
            classes=self.classes,
            device=self.device,
            verbose=False,
        )

        detections: list[Detection] = []
        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue
            for box in boxes:
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                conf = float(box.conf[0])
                cls_id = int(box.cls[0])
                cls_name = COCO_VEHICLE_CLASSES.get(cls_id, str(cls_id))
                detections.append(
                    Detection(
                        bbox=(x1, y1, x2, y2),
                        confidence=conf,
                        class_id=cls_id,
                        class_name=cls_name,
                    )
                )

        return detections

    @property
    def model_name(self) -> str:
        return self.model_path.stem
