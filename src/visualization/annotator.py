"""
Annotateur de frames : dessine les bounding boxes, labels, trajectoires,
lignes de comptage, zone d'intérêt et overlay des compteurs.
Les polices OpenCV ne gèrent que l'ASCII : pas d'accents ni de flèches dans les textes dessinés.
"""

from __future__ import annotations

import unicodedata
from collections import defaultdict, deque

import cv2
import numpy as np

from src.counting.line_counter import CounterState, LineCounter
from src.detection.yolo_detector import CLASS_LABELS_FR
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
      - Lignes de comptage avec une flèche vers le côté IN
      - Zone d'intérêt (si fournie)
      - Overlay des compteurs IN/OUT par classe
    """

    def __init__(
        self,
        frame_width: int,
        frame_height: int,
        lines: list[LineCounter],
        roi_px: np.ndarray | None = None,
        speed_is_estimate: bool = True,
        zones_px: dict[str, np.ndarray] | None = None,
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
        self.lines = lines
        self.roi_px = roi_px
        self.zones_px = zones_px or {}
        self.speed_is_estimate = speed_is_estimate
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

        # 2. Zone d'intérêt et lignes de comptage
        self.draw_layout(output)

        # 3. Bounding boxes + labels + vitesse
        self._draw_boxes(output, tracks, speeds)

        # 4. Overlay compteurs
        self._draw_counters(output, state)

        return output

    def draw_layout(self, frame: np.ndarray) -> np.ndarray:
        """Dessine la zone d'intérêt et les lignes (aussi utilisé pour l'aperçu des réglages)."""
        if self.roi_px is not None:
            cv2.polylines(frame, [self.roi_px.astype(np.int32)], True, (255, 255, 255), 1, cv2.LINE_AA)
        for name, polygon in self.zones_px.items():
            pts = polygon.astype(np.int32)
            cv2.polylines(frame, [pts], True, (0, 165, 255), 2, cv2.LINE_AA)
            cv2.putText(frame, _ascii(name), (int(pts[:, 0].min()) + 4, int(pts[:, 1].min()) + 14),
                        cv2.FONT_HERSHEY_SIMPLEX, self.text_scale, (0, 165, 255), 1, cv2.LINE_AA)
        for line in self.lines:
            self._draw_line(frame, line)
        return frame

    # ------------------------------------------------------------------
    # Méthodes de dessin privées
    # ------------------------------------------------------------------

    def _draw_trails(self, frame: np.ndarray, tracks: list[Track]) -> None:
        """Dessine les trajectoires."""
        for track in tracks:
            cx, cy = track.centroid
            self._trails[track.track_id].append((int(cx), int(cy)))
        # Les véhicules sortis de l'image n'ont plus de trajectoire affichée
        active = {t.track_id for t in tracks}
        self._trails = defaultdict(self._trails.default_factory, {k: v for k, v in self._trails.items() if k in active})

        for track_id, trail in self._trails.items():
            color = self._get_class_color_by_id(track_id)
            pts = list(trail)
            for i in range(1, len(pts)):
                alpha = i / len(pts)
                thickness = max(1, int(2 * alpha))
                cv2.line(frame, pts[i - 1], pts[i], color, thickness, cv2.LINE_AA)

    def _draw_line(self, frame: np.ndarray, line: LineCounter) -> None:
        """Dessine une ligne, son nom et une flèche vers le côté IN (OUT de l'autre côté)."""
        p1 = (int(line.p1[0]), int(line.p1[1]))
        p2 = (int(line.p2[0]), int(line.p2[1]))
        cv2.line(frame, p1, p2, self.line_color, 2, cv2.LINE_AA)
        cv2.circle(frame, p1, 5, self.line_color, -1)
        cv2.circle(frame, p2, 5, self.line_color, -1)

        mid = (line.p1 + line.p2) / 2
        tip = mid + line.in_direction * 35
        in_pos = mid + line.in_direction * 50  # texte au-delà de la pointe, pour ne pas chevaucher la flèche
        out_pos = mid - line.in_direction * 45
        cv2.arrowedLine(frame, (int(mid[0]), int(mid[1])), (int(tip[0]), int(tip[1])),
                        self.in_color, 2, cv2.LINE_AA, tipLength=0.35)
        font = cv2.FONT_HERSHEY_SIMPLEX
        cv2.putText(frame, "IN", (int(in_pos[0]) - 8, int(in_pos[1]) + 5), font, self.text_scale, self.in_color, 1, cv2.LINE_AA)
        cv2.putText(frame, "OUT", (int(out_pos[0]) - 14, int(out_pos[1]) + 5), font, self.text_scale, self.out_color, 1, cv2.LINE_AA)
        cv2.putText(frame, _ascii(line.name), (p1[0] + 6, p1[1] - 8), font, self.text_scale, self.line_color, 1, cv2.LINE_AA)

    def _draw_boxes(self, frame: np.ndarray, tracks: list[Track], speeds: dict[int, float] = None) -> None:
        """Dessine les bounding boxes, labels et vitesse."""
        speeds = speeds or {}
        for track in tracks:
            x1, y1, x2, y2 = (int(v) for v in track.bbox)
            color = CLASS_COLORS.get(track.class_name, DEFAULT_COLOR)

            # Bounding box
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, self.box_thickness, cv2.LINE_AA)

            # Label
            label = f"#{track.track_id} {CLASS_LABELS_FR.get(track.class_name, track.class_name)}"
            if track.track_id in speeds:
                prefix = "~" if self.speed_is_estimate else ""
                label += f" {prefix}{speeds[track.track_id]:.0f}km/h"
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
            frame, "COMPTAGE",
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
            text = f"  {CLASS_LABELS_FR.get(cls_name, cls_name)}: {dirs.get('IN', 0)} in, {dirs.get('OUT', 0)} out"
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


def _ascii(text: str) -> str:
    """Retire les accents (« Entrée » -> « Entree ») : OpenCV ne les dessine pas."""
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
