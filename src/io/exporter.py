"""
Exporteur de résultats : vidéo annotée, CSV des événements, JSON du résumé.
"""

from __future__ import annotations

import csv
import json
import time
from pathlib import Path

import cv2
import numpy as np

from src.counting.line_counter import CounterState


class Exporter:
    """
    Gère l'export des résultats du pipeline :
      - Vidéo annotée (MP4)
      - CSV des événements de franchissement
      - JSON du résumé final

    Args:
        output_dir: Dossier de sortie.
        video_name: Nom de base pour les fichiers de sortie (sans extension).
        frame_width: Largeur de la frame en pixels.
        frame_height: Hauteur de la frame en pixels.
        fps: FPS de la vidéo de sortie.
        save_video: Écrire la vidéo annotée.
        save_csv: Écrire le CSV des événements.
        save_json: Écrire le JSON du résumé.
    """

    def __init__(
        self,
        output_dir: str | Path,
        video_name: str,
        frame_width: int,
        frame_height: int,
        fps: float,
        save_video: bool = True,
        save_csv: bool = True,
        save_json: bool = True,
    ) -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.video_name = video_name
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.fps = fps
        self.save_video = save_video
        self.save_csv = save_csv
        self.save_json = save_json

        self._video_writer: cv2.VideoWriter | None = None
        self._csv_file = None
        self._csv_writer = None
        self._start_time: float = time.perf_counter()
        self._frame_count: int = 0

        # Initialiser les fichiers de sortie
        if self.save_video:
            self._init_video_writer()
        if self.save_csv:
            self._init_csv()

    # ------------------------------------------------------------------
    # API publique
    # ------------------------------------------------------------------

    def write_frame(self, frame: np.ndarray) -> None:
        """Écrit une frame annotée dans la vidéo de sortie."""
        if self._video_writer is not None:
            self._video_writer.write(frame)
        self._frame_count += 1

    def write_events(self, state: CounterState, speeds: dict[int, float] = None) -> None:
        """
        Écrit les nouveaux événements de franchissement dans le CSV, avec vitesse si disponible.
        À appeler après chaque update du LineCounter.
        """
        if self._csv_writer is None:
            return
        speeds = speeds or {}
        for event in state.events:
            timestamp = event.frame_idx / self.fps
            speed = speeds.get(event.track_id)
            self._csv_writer.writerow({
                "frame_id":    event.frame_idx,
                "timestamp_s": f"{timestamp:.3f}",
                "line":        event.line_name,
                "track_id":    event.track_id,
                "class":       event.class_name,
                "direction":   event.direction,
                "speed_kmh":   f"{speed:.1f}" if speed is not None else "",
                "x":           f"{event.position[0]:.1f}",
                "y":           f"{event.position[1]:.1f}",
            })

    def finalize(self, state: CounterState, input_video_name: str = "", extra: dict | None = None) -> dict:
        """
        Ferme les fichiers ouverts et écrit le JSON de résumé.

        Returns:
            Dictionnaire du résumé (même contenu que le JSON).
        """
        elapsed = time.perf_counter() - self._start_time
        processing_fps = self._frame_count / elapsed if elapsed > 0 else 0.0

        # Fermer la vidéo
        if self._video_writer is not None:
            self._video_writer.release()
            self._video_writer = None

        # Fermer le CSV
        if self._csv_file is not None:
            self._csv_file.close()
            self._csv_file = None

        # Construire le résumé
        summary = {
            "video":            input_video_name or self.video_name,
            "frames_processed": self._frame_count,
            "duration_s":       round(self._frame_count / self.fps, 2) if self.fps > 0 else 0,
            "fps_processing":   round(processing_fps, 2),
            "total_in":         {cls: d.get("IN", 0) for cls, d in state.summary().items()},
            "total_out":        {cls: d.get("OUT", 0) for cls, d in state.summary().items()},
            "grand_total_in":   state.total_in(),
            "grand_total_out":  state.total_out(),
            # state.events ne contient que la frame courante ; chaque passage incrémente un compteur
            "events_count":     state.total_in() + state.total_out(),
        }

        summary.update(extra or {})

        if self.save_json:
            json_path = self.output_dir / f"{self.video_name}_summary.json"
            with json_path.open("w", encoding="utf-8") as f:
                json.dump(summary, f, indent=2, ensure_ascii=False)
            print(f"[OK] JSON  : {json_path}")

        if self.save_video:
            print(f"[OK] Vidéo : {self.output_dir / (self.video_name + '_annotated.mp4')}")
        if self.save_csv:
            print(f"[OK] CSV   : {self.output_dir / (self.video_name + '_events.csv')}")

        return summary

    # ------------------------------------------------------------------
    # Initialisation privée
    # ------------------------------------------------------------------

    def _init_video_writer(self) -> None:
        out_path = self.output_dir / f"{self.video_name}_annotated.mp4"
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        self._video_writer = cv2.VideoWriter(
            str(out_path), fourcc, self.fps,
            (self.frame_width, self.frame_height),
        )
        if not self._video_writer.isOpened():
            print(f"[WARN] Impossible d'ouvrir le VideoWriter pour {out_path}")
            self._video_writer = None

    def _init_csv(self) -> None:
        csv_path = self.output_dir / f"{self.video_name}_events.csv"
        self._csv_file = csv_path.open("w", newline="", encoding="utf-8")
        fieldnames = ["frame_id", "timestamp_s", "line", "track_id", "class", "direction", "speed_kmh", "x", "y"]
        self._csv_writer = csv.DictWriter(self._csv_file, fieldnames=fieldnames)
        self._csv_writer.writeheader()
