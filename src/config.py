"""
Configuration du pipeline — chargement et validation depuis un fichier YAML.
Utilise Pydantic v2 pour la validation des types et des valeurs.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator


class ModelConfig(BaseModel):
    path: Path = Path("models/yolov8n.pt")
    confidence_threshold: float = Field(0.3, ge=0.0, le=1.0)
    iou_threshold: float = Field(0.5, ge=0.0, le=1.0)
    device: Literal["cpu", "cuda", "mps"] = "cpu"
    # IDs COCO : 2=car, 3=motorcycle, 5=bus, 7=truck
    classes: list[int] = Field(default=[2, 3, 5, 7])
    skip_frames: int = Field(1, ge=1)


    @field_validator("classes")
    @classmethod
    def classes_not_empty(cls, v: list[int]) -> list[int]:
        if not v:
            raise ValueError("La liste de classes ne peut pas être vide.")
        return v


class TrackerConfig(BaseModel):
    type: Literal["bytetrack", "botsort"] = "bytetrack"
    track_activation_threshold: float = Field(0.25, ge=0.0, le=1.0)
    lost_track_buffer: int = Field(30, ge=1)
    minimum_matching_threshold: float = Field(0.8, ge=0.0, le=1.0)
    frame_rate: int = Field(30, ge=1)
    minimum_consecutive_frames: int = Field(1, ge=1)


class LineConfig(BaseModel):
    # Coordonnées normalisées [0, 1] — multipliées par (width, height) au runtime
    start: tuple[float, float] = (0.1, 0.5)
    end: tuple[float, float] = (0.9, 0.5)
    crossing_cooldown_frames: int = Field(5, ge=0)

    @field_validator("start", "end", mode="before")
    @classmethod
    def parse_point(cls, v: object) -> tuple[float, float]:
        """Accepte une liste [x, y] ou un tuple (x, y)."""
        if isinstance(v, (list, tuple)) and len(v) == 2:
            return (float(v[0]), float(v[1]))
        raise ValueError(f"Un point doit être [x, y], reçu : {v}")

    @model_validator(mode="after")
    def points_in_range(self) -> "LineConfig":
        for name, point in [("start", self.start), ("end", self.end)]:
            for coord in point:
                if not 0.0 <= coord <= 1.0:
                    raise ValueError(
                        f"La coordonnée {name}={point} doit être dans [0, 1]."
                    )
        if self.start == self.end:
            raise ValueError("Les points start et end de la ligne ne peuvent pas être identiques.")
        return self


class VideoConfig(BaseModel):
    input_path: Path = Path("data/input/sample.mp4")
    output_path: Path = Path("data/output/")
    resize_width: int | None = Field(None, ge=64)
    fps_process: float | None = Field(None, ge=1.0)


class ExportConfig(BaseModel):
    save_video: bool = True
    save_csv: bool = True
    save_json: bool = True
    show_trajectories: bool = True
    show_class_counts: bool = True


class VisualizationConfig(BaseModel):
    box_thickness: int = Field(2, ge=1)
    text_scale: float = Field(0.5, ge=0.1)
    # Couleurs en BGR (OpenCV)
    line_color: tuple[int, int, int] = (0, 255, 0)
    in_color: tuple[int, int, int] = (255, 0, 0)
    out_color: tuple[int, int, int] = (0, 0, 255)

    @field_validator("line_color", "in_color", "out_color", mode="before")
    @classmethod
    def parse_color(cls, v: object) -> tuple[int, int, int]:
        if isinstance(v, (list, tuple)) and len(v) == 3:
            return (int(v[0]), int(v[1]), int(v[2]))
        raise ValueError(f"Une couleur doit être [B, G, R], reçu : {v}")


class CalibrationConfig(BaseModel):
    pixels_per_meter: float = Field(20.0, gt=0)


class ROIConfig(BaseModel):
    points: list[tuple[float, float]] = Field(default=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])

    @model_validator(mode="after")
    def points_in_range(self) -> "ROIConfig":
        for point in self.points:
            for coord in point:
                if not 0.0 <= coord <= 1.0:
                    raise ValueError(f"La coordonnée {point} doit être dans [0, 1].")
        return self


class Config(BaseModel):
    """Configuration principale du pipeline — source de vérité au runtime."""

    model: ModelConfig = ModelConfig()
    tracker: TrackerConfig = TrackerConfig()
    line: LineConfig = LineConfig()
    calibration: CalibrationConfig = CalibrationConfig()
    roi: ROIConfig = ROIConfig()
    video: VideoConfig = VideoConfig()
    export: ExportConfig = ExportConfig()
    visualization: VisualizationConfig = VisualizationConfig()

    @classmethod
    def from_yaml(cls, path: str | Path) -> "Config":
        """Charge et valide la configuration depuis un fichier YAML."""
        yaml_path = Path(path)
        if not yaml_path.exists():
            raise FileNotFoundError(f"Fichier de configuration introuvable : {yaml_path}")
        with yaml_path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return cls.model_validate(data)

    def to_yaml(self, path: str | Path) -> None:
        """Sauvegarde la configuration courante dans un fichier YAML."""
        yaml_path = Path(path)
        yaml_path.parent.mkdir(parents=True, exist_ok=True)
        # Convertir les tuples en listes pour la compatibilité YAML safe_load
        data = _tuples_to_lists(self.model_dump())
        with yaml_path.open("w", encoding="utf-8") as f:
            yaml.dump(data, f, default_flow_style=False, allow_unicode=True)


def _tuples_to_lists(obj: object) -> object:
    """Convertit récursivement les tuples/Path en types YAML-safe."""
    if isinstance(obj, tuple):
        return [_tuples_to_lists(i) for i in obj]
    if isinstance(obj, dict):
        return {k: _tuples_to_lists(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_tuples_to_lists(i) for i in obj]
    if isinstance(obj, Path):
        return str(obj)
    return obj
