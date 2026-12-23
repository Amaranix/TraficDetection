"""
Analyse d'une vidéo en ligne de commande : identique à `python -m src.pipeline`.
Usage : python scripts/run_pipeline.py [--input VIDEO] [--config configs/default.yaml] [--output data/output/]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.pipeline import main  # noqa: E402

if __name__ == "__main__":
    main()
