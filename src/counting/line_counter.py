"""
Logique de franchissement de ligne virtuelle et comptage de véhicules.
Utilise le produit vectoriel 2D pour détecter le côté de la ligne
sur lequel se trouve le centroïde d'un véhicule.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np

from src.tracking.byte_tracker import Track

# Véhicule absent plus longtemps : oublié. Bien au-delà de la mémoire des trackers (ByteTrack 30 frames,
# suivi classique 15) : un identifiant qui revient après ce délai serait de toute façon un nouveau véhicule.
FORGET_AFTER_FRAMES = 300


@dataclass
class CrossingEvent:
    """Un franchissement de ligne détecté."""
    frame_idx: int
    track_id: int
    class_name: str
    direction: str  # "IN" ou "OUT"
    position: tuple[float, float]  # coordonnées du centroïde au moment du franchissement
    line_name: str = ""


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

    @classmethod
    def merged(cls, states: list[CounterState]) -> CounterState:
        """Additionne les compteurs de plusieurs lignes (événements de la frame courante inclus)."""
        out = cls()
        for state in states:
            for cls_name, dirs in state.counts.items():
                for direction, n in dirs.items():
                    out.counts[cls_name][direction] += n
            out.events.extend(state.events)
        return out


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
        name: str = "Ligne 1",
    ) -> None:
        self.name = name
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
        self._last_seen: dict[int, int] = {}

        self.state = CounterState()

    @property
    def in_direction(self) -> np.ndarray:
        """Vecteur unitaire pointant vers le côté « IN » de la ligne (pour le dessin)."""
        return self._normal / np.linalg.norm(self._normal)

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
            if current_sign == 0:
                # Pile sur la ligne : on garde le côté précédent, le passage sera compté à la frame suivante
                continue

            track_id = track.track_id
            self._last_seen[track_id] = frame_idx

            if track_id not in self._prev_side:
                self._prev_side[track_id] = current_sign
                continue

            prev_sign = self._prev_side[track_id]

            # Position le long du segment : hors de [0, 1], le véhicule passe à côté de la ligne
            t = float(np.dot(vec_to_point, self._line_vec) / np.dot(self._line_vec, self._line_vec))

            # Franchissement détecté
            if prev_sign != 0 and current_sign != 0 and prev_sign != current_sign and 0.0 <= t <= 1.0:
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
                    line_name=self.name,
                )
                self.state.events.append(event)

            self._prev_side[track_id] = current_sign

        self._forget_absent(frame_idx)
        return self.state

    def _forget_absent(self, frame_idx: int) -> None:
        """Oublie les véhicules disparus, sinon la mémoire grossit sur les longues vidéos."""
        gone = [tid for tid, seen in self._last_seen.items() if frame_idx - seen > FORGET_AFTER_FRAMES]
        for tid in gone:
            del self._last_seen[tid]
            self._prev_side.pop(tid, None)
            self._last_counted_frame.pop(tid, None)

    def reset(self) -> None:
        """Réinitialise tous les compteurs."""
        self._prev_side.clear()
        self._last_counted_frame.clear()
        self._last_seen.clear()
        self.state = CounterState()
