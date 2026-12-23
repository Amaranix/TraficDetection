"""
Fixtures partagées pour tous les tests pytest.
"""

from pathlib import Path

import numpy as np
import pytest

from src.config import Config


@pytest.fixture
def default_config() -> Config:
    """Config chargée depuis configs/default.yaml."""
    return Config.from_yaml("configs/default.yaml")


@pytest.fixture
def blank_frame() -> np.ndarray:
    """Frame noire 720p pour les tests ne nécessitant pas de vraie vidéo."""
    return np.zeros((720, 1280, 3), dtype=np.uint8)


@pytest.fixture
def sample_video_path() -> Path:
    """Chemin vers la vidéo d'exemple (skippé si absent)."""
    p = Path("data/input/sample.mp4")
    if not p.exists():
        pytest.skip("Vidéo d'exemple absente — lancez scripts/download_sample.sh")
    return p
