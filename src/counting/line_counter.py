"""
Logique de franchissement de ligne virtuelle et comptage de véhicules.
Utilise le produit vectoriel 2D pour détecter le côté de la ligne
sur lequel se trouve le centroïde d'un véhicule.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from collections import defaultdict

import numpy as np

from src.tracking.byte_tracker import Track


@dataclass
class CrossingEvent:
    """Un franchissement de ligne détecté."""
    frame_idx: int
    track_id: int
    class_name: str
    direction: str  # "IN" ou "OUT"
    position: tuple[float, float]  # coordonnées du centroïde au moment du franchissement


@dataclass
class CounterState:
    """État courant des compteurs — mis à jour à chaque frame."""
    counts: dict[str, dict[str, int]] = field(
        default_factory=lambda: defaultdict(lambda: {"IN": 0, "OUT": 0})
    )
    events: list[CrossingEvent] = field(default_factory=list)

    def total_in(self) -> int:
        return sum(v["IN"] for v in self.counts.values())

    def total_out(self) -> int:
        return sum(v["OUT"] for v in self.counts.values())

    def summary(self) -> dict:
        return {
            cls: dict(dirs) for cls, dirs in self.counts.items()
        }


class LineCounter:
    """
    Détecte et compte les véhicules qui franchissent une ligne virtuelle.
    """

    def __init__(
        self,
        line_start: tuple[float, float],
        line_end: tuple[float, float],
        frame_width: int,
        frame_height: int,
        cooldown_frames: int = 5,
    ) -> None:
        # Convertir les coordonnées normalisées en pixels
        self.p1 = np.array([line_start[0] * frame_width, line_start[1] * frame_height])
        self.p2 = np.array([line_end[0] * frame_width, line_end[1] * frame_height])
        self.cooldown_frames = cooldown_frames

        # Vecteur de la ligne et normale
        self._line_vec = self.p2 - self.p1
        self._normal = np.array([self._line_vec[1], -self._line_vec[0]], dtype=np.float64)

        # État interne
        self._prev_side: dict[int, float] = {}
        self._last_counted_frame: dict[int, int] = {}

        self.state = CounterState()

    def update(self, tracks: list[Track], frame_idx: int) -> CounterState:
        """
        Met à jour les compteurs avec les tracks de la frame courante.
        """
        self.state.events = [] # Vider les événements de la frame précédente
        for track in tracks:
            cx, cy = track.centroid
            centroid = np.array([cx, cy])

            # Calcul du signe du produit vectoriel
            vec_to_point = centroid - self.p1
            cross = float(vec_to_point[0] * self._line_vec[1] - vec_to_point[1] * self._line_vec[0])
            current_sign = np.sign(cross)

            track_id = track.track_id

            if track_id not in self._prev_side:
                self._prev_side[track_id] = current_sign
                continue

            prev_sign = self._prev_side[track_id]

            # Franchissement détecté
            if prev_sign != 0 and current_sign != 0 and prev_sign != current_sign:
                last_frame = self._last_counted_frame.get(track_id, -999)
                if frame_idx - last_frame < self.cooldown_frames:
                    self._prev_side[track_id] = current_sign
                    continue

                # Déterminer la direction
                dot = float(np.dot(vec_to_point, self._normal))
                direction = "IN" if dot > 0 else "OUT"

                # Enregistrement
                self.state.counts[track.class_name][direction] += 1
                self._last_counted_frame[track_id] = frame_idx

                event = CrossingEvent(
                    frame_idx=frame_idx,
                    track_id=track_id,
                    class_name=track.class_name,
                    direction=direction,
                    position=(float(cx), float(cy)),
                )
                self.state.events.append(event)

            self._prev_side[track_id] = current_sign

        return self.state

    def reset(self) -> None:
        """Réinitialise tous les compteurs."""
        self._prev_side.clear()
        self._last_counted_frame.clear()
        self.state = CounterState()
