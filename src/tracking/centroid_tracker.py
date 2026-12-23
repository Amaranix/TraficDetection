"""
Suivi classique par distance des centroïdes (cahier des charges, sujet 21) :
chaque détection est associée au véhicule connu le plus proche, s'il est assez près.
Même interface que ByteTracker : update(detections, frame_shape) -> list[Track].
"""

from __future__ import annotations

import numpy as np

from src.detection.yolo_detector import Detection
from src.tracking.byte_tracker import Track


class CentroidTracker:
    def __init__(self, max_distance_ratio: float = 0.06, max_missing: int = 15) -> None:
        self.max_distance_ratio = max_distance_ratio  # fraction de la diagonale de l'image
        self.max_missing = max_missing                 # frames sans détection avant d'oublier un véhicule
        self._next_id = 1
        self._objects: dict[int, np.ndarray] = {}      # id -> dernier centroïde
        self._missing: dict[int, int] = {}

    def update(self, detections: list[Detection], frame_shape: tuple[int, int]) -> list[Track]:
        max_dist = self.max_distance_ratio * float(np.hypot(*frame_shape))
        centers = [np.array(d.centroid) for d in detections]

        # Association gloutonne : les paires les plus proches d'abord, chaque id et détection une seule fois
        pairs = sorted(
            (float(np.linalg.norm(c - pos)), oid, j)
            for oid, pos in self._objects.items() for j, c in enumerate(centers)
        )
        assigned: dict[int, int] = {}
        used_ids: set[int] = set()
        for dist, oid, j in pairs:
            if dist > max_dist:
                break
            if oid in used_ids or j in assigned:
                continue
            assigned[j] = oid
            used_ids.add(oid)

        for oid in list(self._objects):
            if oid not in used_ids:
                self._missing[oid] += 1
                if self._missing[oid] > self.max_missing:
                    del self._objects[oid], self._missing[oid]

        tracks = []
        for j, det in enumerate(detections):
            oid = assigned.get(j)
            if oid is None:
                oid, self._next_id = self._next_id, self._next_id + 1
            self._objects[oid] = centers[j]
            self._missing[oid] = 0
            tracks.append(Track(oid, det.bbox, det.confidence, det.class_id, det.class_name))
        return tracks
