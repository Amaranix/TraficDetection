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
    # yolo : détection par apprentissage profond ; classical : soustraction de fond + contours + suivi
    # par distance (méthode du cahier des charges, sujet 21), sans type de véhicule
    method: Literal["yolo", "classical"] = "yolo"
    path: Path = Path("models/yolov8n.pt")
    confidence_threshold: float = Field(0.3, ge=0.0, le=1.0)
    iou_threshold: float = Field(0.5, ge=0.0, le=1.0)
    device: Literal["cpu", "cuda", "mps"] = "cpu"
    # IDs COCO : 2=car, 3=motorcycle, 5=bus, 7=truck
    classes: list[int] = Field(default=[2, 3, 5, 7])
    # Boîtes plus petites que cette fraction de l'image ignorées (bruit, reflets, objets lointains)
    min_box_area: float = Field(0.0002, ge=0.0, lt=1.0)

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
    minimum_consecutive_frames: int = Field(1, ge=1)


class LineConfig(BaseModel):
    name: str = "Ligne 1"
    # Coordonnées normalisées [0, 1] — multipliées par (width, height) au runtime
    start: tuple[float, float] = (0.1, 0.5)
    end: tuple[float, float] = (0.9, 0.5)
    crossing_cooldown_frames: int = Field(5, ge=0)
    # Sens autorisé : un passage dans l'autre sens déclenche une alerte de contresens
    expected_direction: Literal["IN", "OUT"] | None = None

    @field_validator("start", "end", mode="before")
    @classmethod
    def parse_point(cls, v: object) -> tuple[float, float]:
        """Accepte une liste [x, y] ou un tuple (x, y)."""
        if isinstance(v, list | tuple) and len(v) == 2:
            return (float(v[0]), float(v[1]))
        raise ValueError(f"Un point doit être [x, y], reçu : {v}")

    @model_validator(mode="after")
    def points_in_range(self) -> LineConfig:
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
        if isinstance(v, list | tuple) and len(v) == 3:
            return (int(v[0]), int(v[1]), int(v[2]))
        raise ValueError(f"Une couleur doit être [B, G, R], reçu : {v}")


class CalibrationConfig(BaseModel):
    # Sans rectangle au sol, la vitesse est estimée à partir de la taille connue des véhicules.
    # Rectangle réel au sol : 4 coins normalisés [0, 1] (haut-gauche, haut-droit, bas-droit, bas-gauche)
    ground_points: list[tuple[float, float]] | None = None
    ground_width_m: float | None = Field(None, gt=0)
    ground_length_m: float | None = Field(None, gt=0)

    @model_validator(mode="after")
    def ground_complete(self) -> CalibrationConfig:
        if self.ground_points is None:
            return self
        if len(self.ground_points) != 4:
            raise ValueError("ground_points doit contenir exactement 4 points.")
        if not all(0.0 <= c <= 1.0 for p in self.ground_points for c in p):
            raise ValueError(f"ground_points doit être dans [0, 1], reçu : {self.ground_points}")
        if self.ground_width_m is None or self.ground_length_m is None:
            raise ValueError("ground_points exige ground_width_m et ground_length_m.")
        return self


def _check_polygon(points: list[tuple[float, float]], label: str) -> None:
    if len(points) < 3:
        raise ValueError(f"{label} doit avoir au moins 3 points.")
    for point in points:
        if not all(0.0 <= c <= 1.0 for c in point):
            raise ValueError(f"{label} : la coordonnée {point} doit être dans [0, 1].")


class ROIConfig(BaseModel):
    points: list[tuple[float, float]] = Field(default=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])

    @model_validator(mode="after")
    def points_in_range(self) -> ROIConfig:
        _check_polygon(self.points, "La zone d'intérêt")
        return self


class ZoneConfig(BaseModel):
    """Zone d'attente (ex. avant un feu) : on y mesure la file de véhicules arrêtés."""

    name: str
    points: list[tuple[float, float]]

    @model_validator(mode="after")
    def points_in_range(self) -> ZoneConfig:
        _check_polygon(self.points, f"La zone « {self.name} »")
        return self


class AnalysisConfig(BaseModel):
    # Alerte d'excès de vitesse au-delà de cette valeur ; None = pas d'alerte
    speed_limit_kmh: float | None = Field(50.0, gt=0)


class PrivacyConfig(BaseModel):
    blur_plates: bool = True
    blur_people: bool = True


class Config(BaseModel):
    """Configuration principale du pipeline — source de vérité au runtime."""

    model: ModelConfig = ModelConfig()
    tracker: TrackerConfig = TrackerConfig()
    lines: list[LineConfig] = Field(default_factory=lambda: [LineConfig()], min_length=1)
    calibration: CalibrationConfig = CalibrationConfig()
    roi: ROIConfig = ROIConfig()
    zones: list[ZoneConfig] = Field(default_factory=list)
    analysis: AnalysisConfig = AnalysisConfig()
    privacy: PrivacyConfig = PrivacyConfig()
    video: VideoConfig = VideoConfig()
    export: ExportConfig = ExportConfig()
    visualization: VisualizationConfig = VisualizationConfig()

    @field_validator("lines", "zones")
    @classmethod
    def unique_names(cls, v: list) -> list:
        names = [item.name for item in v]
        if len(set(names)) != len(names):
            raise ValueError(f"Les noms doivent être uniques, reçu : {names}")
        return v

    @classmethod
    def from_yaml(cls, path: str | Path) -> Config:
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
