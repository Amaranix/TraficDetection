"""
Wrapper ByteTrack pour le suivi de véhicules.
Utilise l'implémentation ByteTrack intégrée dans la bibliothèque supervision.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import supervision as sv

from src.detection.yolo_detector import Detection


@dataclass
class Track:
    """Un véhicule tracké sur une frame donnée."""

    track_id: int
    bbox: tuple[float, float, float, float]  # (x1, y1, x2, y2)
    confidence: float
    class_id: int
    class_name: str

    @property
    def centroid(self) -> tuple[float, float]:
        """Centre bas de la bbox — point de référence pour le line crossing."""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2, y2)

    @property
    def center(self) -> tuple[float, float]:
        """Centre géométrique de la bbox."""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2, (y1 + y2) / 2)


class ByteTracker:
    """
    Wrapper autour de sv.ByteTrack pour attribuer des IDs stables
    aux véhicules détectés entre les frames.

    Args:
        track_activation_threshold: Seuil de confiance pour activer un nouveau track.
        lost_track_buffer: Frames de mémoire avant de supprimer un track perdu.
        minimum_matching_threshold: Seuil IoU pour l'association détection ↔ track.
        frame_rate: FPS de la vidéo source (affecte la durée du buffer).
        minimum_consecutive_frames: Frames consécutives avant de confirmer un track.
    """

    def __init__(
        self,
        track_activation_threshold: float = 0.25,
        lost_track_buffer: int = 30,
        minimum_matching_threshold: float = 0.8,
        frame_rate: int = 30,
        minimum_consecutive_frames: int = 1,
    ) -> None:
        self._tracker = sv.ByteTrack(
            track_activation_threshold=track_activation_threshold,
            lost_track_buffer=lost_track_buffer,
            minimum_matching_threshold=minimum_matching_threshold,
            frame_rate=frame_rate,
            minimum_consecutive_frames=minimum_consecutive_frames,
        )

    def update(self, detections: list[Detection], frame_shape: tuple[int, int]) -> list[Track]:
        """
        Met à jour les tracks avec les nouvelles détections.

        Args:
            detections: Liste de détections de la frame courante.
            frame_shape: (height, width) de la frame — requis par supervision.

        Returns:
            Liste de Track avec IDs stables.
        """
        if not detections:
            # Pas de détections : on met à jour le tracker avec un objet vide
            # pour qu'il décrémente les compteurs de frames perdues
            empty = sv.Detections.empty()
            tracked = self._tracker.update_with_detections(empty)
            return []

        # Convertir nos Detection en sv.Detections
        sv_detections = self._detections_to_sv(detections)

        # Mettre à jour le tracker
        tracked = self._tracker.update_with_detections(sv_detections)

        # Convertir les résultats en Track
        return self._sv_to_tracks(tracked, detections)

    def reset(self) -> None:
        """Réinitialise le tracker (utile entre deux vidéos)."""
        self._tracker.reset()

    # ------------------------------------------------------------------
    # Méthodes privées de conversion
    # ------------------------------------------------------------------

    def _detections_to_sv(self, detections: list[Detection]) -> sv.Detections:
        """Convertit une liste de Detection en sv.Detections."""
        n = len(detections)
        xyxy = np.array([d.bbox for d in detections], dtype=np.float32)
        confidence = np.array([d.confidence for d in detections], dtype=np.float32)
        class_id = np.array([d.class_id for d in detections], dtype=int)

        return sv.Detections(
            xyxy=xyxy,
            confidence=confidence,
            class_id=class_id,
        )

    def _sv_to_tracks(
        self,
        sv_det: sv.Detections,
        original_detections: list[Detection],
    ) -> list[Track]:
        """
        Convertit sv.Detections trackées en liste de Track.
        Récupère le class_name depuis les détections originales via l'index.
        """
        tracks: list[Track] = []

        if sv_det.tracker_id is None or len(sv_det.tracker_id) == 0:
            return tracks

        for i in range(len(sv_det)):
            track_id = int(sv_det.tracker_id[i])
            x1, y1, x2, y2 = sv_det.xyxy[i].tolist()
            conf = float(sv_det.confidence[i]) if sv_det.confidence is not None else 0.0
            cls_id = int(sv_det.class_id[i]) if sv_det.class_id is not None else -1

            # Retrouver le class_name depuis les détections originales
            # (supervision ne conserve pas les strings)
            from src.detection.yolo_detector import COCO_VEHICLE_CLASSES
            cls_name = COCO_VEHICLE_CLASSES.get(cls_id, str(cls_id))

            tracks.append(Track(
                track_id=track_id,
                bbox=(x1, y1, x2, y2),
                confidence=conf,
                class_id=cls_id,
                class_name=cls_name,
            ))

        return tracks
