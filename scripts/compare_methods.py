"""
Compare la méthode classique (cahier des charges : MOG2 + contours + suivi par distance)
et la méthode YOLOv8 + ByteTrack sur la même vidéo, avec les mêmes lignes de comptage.

Usage :
    python scripts/compare_methods.py --input data/input/video.mp4 [--config configs/default.yaml]
Résultat : un tableau dans la console et docs/comparaison_methodes.md
"""

import argparse
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.config import Config  # noqa: E402
from src.db.database import DatabaseManager  # noqa: E402
from src.detection.yolo_detector import CLASS_LABELS_FR  # noqa: E402
from src.pipeline import run  # noqa: E402

LABELS = {"classical": "Classique (MOG2, cahier des charges)", "yolo": "YOLOv8m + ByteTrack"}


def analyse(video: Path, cfg: Config, method: str, work: Path) -> dict:
    cfg = cfg.model_copy(deep=True)
    cfg.model.method = method
    cfg.export.save_video = False  # on compare les chiffres, pas les vidéos
    db = DatabaseManager(work / f"{method}.db")
    db.create_session(method, video.name, str(work / method), "")
    start = time.perf_counter()
    summary = run(video, cfg, db, method, work / method)
    summary["elapsed_s"] = time.perf_counter() - start
    summary["vehicles_tracked"] = len({e["track_id"] for e in db.get_events(method)})
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--config", default=str(ROOT / "configs" / "default.yaml"))
    args = parser.parse_args()
    video, cfg = Path(args.input), Config.from_yaml(args.config)

    with tempfile.TemporaryDirectory() as tmp:
        results = {m: analyse(video, cfg, m, Path(tmp)) for m in ("classical", "yolo")}

    def types(s: dict) -> str:
        classes = sorted(set(s["total_in"]) | set(s["total_out"]))
        return ", ".join(f"{CLASS_LABELS_FR.get(c, c)} {s['total_in'].get(c, 0) + s['total_out'].get(c, 0)}"
                         for c in classes) or "aucun"

    rows = [
        ("Passages IN", lambda s: s["grand_total_in"]),
        ("Passages OUT", lambda s: s["grand_total_out"]),
        ("Total des passages", lambda s: s["grand_total_in"] + s["grand_total_out"]),
        ("Par type", types),
        ("Vitesse de traitement", lambda s: f"{s['frames_processed'] / s['elapsed_s']:.1f} images/s"),
        ("Durée de l'analyse", lambda s: f"{s['elapsed_s']:.0f} s"),
    ]
    table = [f"| Indicateur | {LABELS['classical']} | {LABELS['yolo']} |", "|---|---|---|"]
    table += [f"| {name} | {fn(results['classical'])} | {fn(results['yolo'])} |" for name, fn in rows]

    report = "\n".join([
        "# Comparaison des deux méthodes de détection",
        "",
        f"Vidéo : `{video.name}`, {results['yolo']['frames_processed']} images ({results['yolo']['duration_s']} s), "
        f"lignes : {', '.join(line.name for line in cfg.lines)}.",
        "",
        *table,
        "",
        "Le comptage manuel de référence n'est pas inclus : comparer ces totaux à un comptage fait à la main",
        "sur la même vidéo pour savoir laquelle des deux méthodes se trompe.",
        "",
    ])
    out = ROOT / "docs" / "comparaison_methodes.md"
    out.write_text(report, encoding="utf-8")
    print(report)
    print(f"Enregistré dans {out}")


if __name__ == "__main__":
    main()
