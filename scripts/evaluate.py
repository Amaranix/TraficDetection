"""
Évalue les deux méthodes contre un comptage manuel (vérité terrain).

Chaque passage détecté est apparié à au plus un passage réel : même sens, instant à ± tolérance,
position le long de la ligne à ± tolérance. On en déduit :
  vrais positifs (VP), faux positifs (FP : passages inventés ou comptés deux fois),
  faux négatifs (FN : véhicules oubliés), précision, rappel et F1.

    python scripts/evaluate.py --truth docs/verite_terrain_autoroute.json --input data/input/<vidéo>
Résultat : docs/evaluation.json et un tableau dans la console.
"""

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.config import Config, LineConfig  # noqa: E402
from src.db.database import DatabaseManager  # noqa: E402
from src.pipeline import run  # noqa: E402


def match(events: list[dict], truth: list[dict], tol_t: float, tol_x: float) -> dict:
    """Appariement glouton du plus proche dans le temps ; retourne VP, FP, FN et les scores."""
    free = list(range(len(truth)))
    tp = 0
    for e in sorted(events, key=lambda e: e["timestamp_s"]):
        candidates = [i for i in free if truth[i]["sens"] == e["direction"]
                      and abs(truth[i]["t"] - e["timestamp_s"]) <= tol_t and abs(truth[i]["x"] - e["x"]) <= tol_x]
        if candidates:
            free.remove(min(candidates, key=lambda i: abs(truth[i]["t"] - e["timestamp_s"])))
            tp += 1
    fp, fn = len(events) - tp, len(free)
    precision = tp / (tp + fp) if events else 0.0
    recall = tp / len(truth) if truth else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"detectes": len(events), "vp": tp, "fp": fp, "fn": fn,
            "precision": round(precision, 3), "rappel": round(recall, 3), "f1": round(f1, 3),
            "ecart_total_pct": round(100 * (len(events) - len(truth)) / len(truth), 1)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--truth", required=True)
    parser.add_argument("--input", required=True)
    parser.add_argument("--config", default=str(ROOT / "configs" / "default.yaml"))
    args = parser.parse_args()
    gt = json.loads(Path(args.truth).read_text(encoding="utf-8"))
    truth, tol = gt["passages"], gt["tolerance"]

    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        for method in ("classical", "yolo"):
            cfg = Config.from_yaml(args.config)
            cfg.model.method = method
            cfg.lines = [LineConfig(name="Ligne", start=tuple(gt["ligne"]["start"]), end=tuple(gt["ligne"]["end"]))]
            cfg.export.save_video = False
            db = DatabaseManager(Path(tmp) / f"{method}.db")
            db.create_session(method, Path(args.input).name, str(Path(tmp) / method), "")
            start = time.perf_counter()
            summary = run(args.input, cfg, db, method, Path(tmp) / method)
            elapsed = time.perf_counter() - start
            events = db.get_events(method)
            results[method] = match(events, truth, tol["temps_s"], tol["position_px"]) | {
                "in": summary["grand_total_in"], "out": summary["grand_total_out"],
                "par_type": {k: summary["total_in"].get(k, 0) + summary["total_out"].get(k, 0)
                             for k in set(summary["total_in"]) | set(summary["total_out"])},
                "images_par_s": round(summary["frames_processed"] / elapsed, 1),
                "duree_s": round(elapsed, 1),
            }

    report = {"video": gt["video"], "verite": {"total": len(truth),
              "in": sum(p["sens"] == "IN" for p in truth), "out": sum(p["sens"] == "OUT" for p in truth)},
              "resultats": results}
    out = ROOT / "docs" / "evaluation.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
