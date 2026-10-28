"""
Annotateur de frames : dessine les bounding boxes, labels, trajectoires,
ligne de comptage et overlay des compteurs.
Utilise la bibliothèque supervision pour les annotations visuelles.
"""

from __future__ import annotations

from collections import defaultdict, deque

import cv2
import numpy as np
import supervision as sv

from src.counting.line_counter import CounterState
from src.tracking.byte_tracker import Track


# Palette de couleurs par classe (BGR)
CLASS_COLORS: dict[str, tuple[int, int, int]] = {
    "car":        (0, 200, 255),   # jaune-orange
    "motorcycle": (255, 100, 0),   # bleu vif
    "bus":        (0, 255, 100),   # vert vif
    "truck":      (180, 0, 255),   # violet
}
DEFAULT_COLOR = (200, 200, 200)


class Annotator:
    """
    Dessine les annotations sur une frame BGR :
      - Bounding boxes colorées par classe
      - Labels (ID + classe + confiance + vitesse)
      - Trajectoires (historique des centroïdes)
      - Ligne de comptage
      - Overlay des compteurs IN/OUT par classe
    """

    def __init__(
        self,
        frame_width: int,
        frame_height: int,
        line_p1: tuple[int, int],
        line_p2: tuple[int, int],
        line_color: tuple[int, int, int] = (0, 255, 0),
        in_color: tuple[int, int, int] = (255, 0, 0),
        out_color: tuple[int, int, int] = (0, 0, 255),
        box_thickness: int = 2,
        text_scale: float = 0.5,
        trail_length: int = 30,
        show_trajectories: bool = True,
        show_confidence: bool = False,
    ) -> None:
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.line_p1 = line_p1
        self.line_p2 = line_p2
        self.line_color = line_color
        self.in_color = in_color
        self.out_color = out_color
        self.box_thickness = box_thickness
        self.text_scale = text_scale
        self.trail_length = trail_length
        self.show_trajectories = show_trajectories
        self.show_confidence = show_confidence

        # Historique des centroïdes par track_id pour les trajectoires
        self._trails: dict[int, deque[tuple[int, int]]] = defaultdict(
            lambda: deque(maxlen=trail_length)
        )

    def annotate(
        self,
        frame: np.ndarray,
        tracks: list[Track],
        state: CounterState,
        speeds: dict[int, float] = None,
    ) -> np.ndarray:
        """
        Dessine toutes les annotations sur une copie de la frame.
        """
        output = frame.copy()

        # 1. Trajectoires
        if self.show_trajectories:
            self._draw_trails(output, tracks)

        # 2. Ligne de comptage
        self._draw_line(output)

        # 3. Bounding boxes + labels + vitesse
        self._draw_boxes(output, tracks, speeds)

        # 4. Overlay compteurs
        self._draw_counters(output, state)

        return output

    # ------------------------------------------------------------------
    # Méthodes de dessin privées
    # ------------------------------------------------------------------

    def _draw_trails(self, frame: np.ndarray, tracks: list[Track]) -> None:
        """Dessine les trajectoires."""
        for track in tracks:
            cx, cy = track.centroid
            self._trails[track.track_id].append((int(cx), int(cy)))

        for track_id, trail in self._trails.items():
            color = self._get_class_color_by_id(track_id)
            pts = list(trail)
            for i in range(1, len(pts)):
                alpha = i / len(pts)
                thickness = max(1, int(2 * alpha))
                cv2.line(frame, pts[i - 1], pts[i], color, thickness, cv2.LINE_AA)

    def _draw_line(self, frame: np.ndarray) -> None:
        """Dessine la ligne de comptage."""
        p1 = (int(self.line_p1[0]), int(self.line_p1[1]))
        p2 = (int(self.line_p2[0]), int(self.line_p2[1]))

        cv2.line(frame, p1, p2, self.line_color, 2, cv2.LINE_AA)
        cv2.circle(frame, p1, 5, self.line_color, -1)
        cv2.circle(frame, p2, 5, self.line_color, -1)

        # Labels IN / OUT
        mid_x = (self.line_p1[0] + self.line_p2[0]) // 2
        mid_y = (self.line_p1[1] + self.line_p2[1]) // 2
        cv2.putText(
            frame, "IN →",
            (int(mid_x + 10), int(mid_y - 8)),
            cv2.FONT_HERSHEY_SIMPLEX, self.text_scale,
            self.in_color, 1, cv2.LINE_AA,
        )
        cv2.putText(
            frame, "← OUT",
            (int(mid_x - 70), int(mid_y + 16)),
            cv2.FONT_HERSHEY_SIMPLEX, self.text_scale,
            self.out_color, 1, cv2.LINE_AA,
        )

    def _draw_boxes(self, frame: np.ndarray, tracks: list[Track], speeds: dict[int, float] = None) -> None:
        """Dessine les bounding boxes, labels et vitesse."""
        speeds = speeds or {}
        for track in tracks:
            x1, y1, x2, y2 = (int(v) for v in track.bbox)
            color = CLASS_COLORS.get(track.class_name, DEFAULT_COLOR)

            # Bounding box
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, self.box_thickness, cv2.LINE_AA)

            # Label
            label = f"#{track.track_id} {track.class_name}"
            if speeds and track.track_id in speeds:
                label += f" {speeds[track.track_id]:.0f}km/h"
            if self.show_confidence:
                label += f" {track.confidence:.2f}"

            # Fond du label
            (tw, th), _ = cv2.getTextSize(
                label, cv2.FONT_HERSHEY_SIMPLEX, self.text_scale, 1
            )
            label_y = max(y1 - 4, th + 4)
            cv2.rectangle(
                frame,
                (x1, label_y - th - 4),
                (x1 + tw + 4, label_y),
                color, -1,
            )
            cv2.putText(
                frame, label,
                (x1 + 2, label_y - 2),
                cv2.FONT_HERSHEY_SIMPLEX, self.text_scale,
                (0, 0, 0), 1, cv2.LINE_AA,
            )

    def _draw_counters(self, frame: np.ndarray, state: CounterState) -> None:
        """Dessine l'overlay des compteurs."""
        padding = 10
        line_h = int(22 * max(self.text_scale * 1.6, 1.0))
        summary = state.summary()

        # Fond semi-transparent
        overlay_w = 220
        n_lines = max(len(summary) + 2, 3)
        overlay_h = n_lines * line_h + padding * 2

        overlay = frame.copy()
        cv2.rectangle(overlay, (padding, padding),
                      (padding + overlay_w, padding + overlay_h),
                      (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)

        # Titre
        cv2.putText(
            frame, "VEHICLE COUNT",
            (padding + 6, padding + line_h),
            cv2.FONT_HERSHEY_SIMPLEX, self.text_scale * 0.9,
            (255, 255, 255), 1, cv2.LINE_AA,
        )

        # Totaux
        y = padding + line_h * 2
        cv2.putText(
            frame, f"IN : {state.total_in()}",
            (padding + 6, y),
            cv2.FONT_HERSHEY_SIMPLEX, self.text_scale,
            self.in_color, 1, cv2.LINE_AA,
        )
        y += line_h
        cv2.putText(
            frame, f"OUT: {state.total_out()}",
            (padding + 6, y),
            cv2.FONT_HERSHEY_SIMPLEX, self.text_scale,
            self.out_color, 1, cv2.LINE_AA,
        )

        # Détail par classe
        y += line_h
        for cls_name, dirs in sorted(summary.items()):
            color = CLASS_COLORS.get(cls_name, DEFAULT_COLOR)
            text = f"  {cls_name}: {dirs.get('IN',0)}in {dirs.get('OUT',0)}out"
            cv2.putText(
                frame, text,
                (padding + 6, y),
                cv2.FONT_HERSHEY_SIMPLEX, self.text_scale * 0.85,
                color, 1, cv2.LINE_AA,
            )
            y += line_h

    def _get_class_color_by_id(self, track_id: int) -> tuple[int, int, int]:
        """Couleur de trajectoire basée sur le track_id."""
        hue = (track_id * 47) % 180
        hsv = np.uint8([[[hue, 220, 200]]])
        bgr = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)[0][0]
        return (int(bgr[0]), int(bgr[1]), int(bgr[2]))

    def clear_trails(self) -> None:
        """Vide l'historique des trajectoires."""
        self._trails.clear()
