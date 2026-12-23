"""
Lecteur vidéo basé sur OpenCV.
Itère sur les frames d'un fichier vidéo avec gestion du resize et du FPS.
"""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import cv2
import numpy as np


class VideoReader:
    """
    Itérateur sur les frames d'une vidéo.

    Args:
        video_path: Chemin vers le fichier vidéo.
        resize_width: Largeur cible (hauteur calculée automatiquement). None = pas de resize.
        fps_process: FPS de traitement (skip frames si vidéo plus rapide). None = toutes les frames.
    """

    def __init__(
        self,
        video_path: str | Path,
        resize_width: int | None = None,
        fps_process: float | None = None,
    ) -> None:
        self.video_path = Path(video_path)
        if not self.video_path.exists():
            raise FileNotFoundError(f"Vidéo introuvable : {self.video_path}")

        self.resize_width = resize_width
        self.fps_process = fps_process

        # Ouvrir la capture pour lire les métadonnées
        cap = cv2.VideoCapture(str(self.video_path))
        if not cap.isOpened():
            raise RuntimeError(f"Impossible d'ouvrir la vidéo : {self.video_path}")

        self._native_fps: float = cap.get(cv2.CAP_PROP_FPS) or 25.0
        self._total_frames: int = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self._native_width: int = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self._native_height: int = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap.release()
        if self.resize_width and self._native_width <= 0:
            # Largeur absente des métadonnées (certains flux) : impossible de calculer la hauteur, pas de resize
            self.resize_width = None

        # Calcul du pas de frame (pour le skip)
        if fps_process and fps_process < self._native_fps:
            self._frame_step = max(1, round(self._native_fps / fps_process))
        else:
            self._frame_step = 1

    # ------------------------------------------------------------------
    # Propriétés
    # ------------------------------------------------------------------

    @property
    def fps(self) -> float:
        """FPS natif de la vidéo."""
        return self._native_fps

    @property
    def total_frames(self) -> int:
        """Nombre total de frames dans la vidéo."""
        return self._total_frames

    @property
    def width(self) -> int:
        """Largeur après resize (ou native si pas de resize)."""
        if self.resize_width:
            return self.resize_width
        return self._native_width

    @property
    def height(self) -> int:
        """Hauteur après resize (ou native si pas de resize)."""
        if self.resize_width:
            scale = self.resize_width / self._native_width
            return int(self._native_height * scale)
        return self._native_height

    @property
    def duration_seconds(self) -> float:
        """Durée totale en secondes."""
        return self._total_frames / self._native_fps if self._native_fps > 0 else 0.0

    # ------------------------------------------------------------------
    # Itération
    # ------------------------------------------------------------------

    def __iter__(self) -> Generator[tuple[int, np.ndarray], None, None]:
        """
        Itère sur les frames de la vidéo.

        Yields:
            (frame_index, frame_bgr) — index absolu dans la vidéo et frame BGR.
        """
        cap = cv2.VideoCapture(str(self.video_path))
        if not cap.isOpened():
            raise RuntimeError(f"Impossible d'ouvrir la vidéo : {self.video_path}")

        frame_idx = 0
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break

                # Skip frames si fps_process < fps natif
                if frame_idx % self._frame_step == 0:
                    if self.resize_width:
                        frame = cv2.resize(
                            frame,
                            (self.width, self.height),
                            interpolation=cv2.INTER_LINEAR,
                        )
                    yield frame_idx, frame

                frame_idx += 1
        finally:
            cap.release()

    def __len__(self) -> int:
        """Nombre de frames qui seront effectivement traitées (après skip)."""
        return max(1, self._total_frames // self._frame_step)

    def __repr__(self) -> str:
        return (
            f"VideoReader({self.video_path.name}, "
            f"{self._native_width}x{self._native_height}, "
            f"{self._native_fps:.1f}fps, "
            f"{self.duration_seconds:.1f}s)"
        )
