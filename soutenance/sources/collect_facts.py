"""Rassemble tous les chiffres des livrables dans facts.json (source unique) : évaluation + analyses de démonstration."""
import json
import statistics
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = Path(r"C:\Users\user\Desktop\Omniroute\Projet-Track_Vehicule")
DEMO = Path(r"C:\Users\user\AppData\Local\Temp\claude\s\737634109411\scratchpad\demo2")
API = "http://127.0.0.1:8095/api"
FR = {"car": "voitures", "truck": "camions", "bus": "bus", "motorcycle": "motos"}
FR1 = {"car": "voiture", "truck": "camion", "bus": "bus", "motorcycle": "moto"}


def get(path):
    return json.load(urllib.request.urlopen(API + path))


def num(v, d=1):
    return f"{v:.{d}f}".replace(".", ",")


def types(s):
    pc = {k: v["IN"] + v["OUT"] for k, v in s["per_class"].items()}
    if not pc or list(pc) == ["vehicle"]:
        return "aucun"
    return ", ".join(f"{n} {FR1[k] if n == 1 else FR[k]}" for k, n in sorted(pc.items(), key=lambda kv: -kv[1]))


sessions = {s["number"]: s for s in get("/sessions")}
assert all(sessions[n]["status"] == "done" for n in range(1, 9)), "analyses non terminées"
detail = {n: get(f"/sessions/{sessions[n]['id']}") for n in range(1, 9)}
samples = {n: get(f"/sessions/{sessions[n]['id']}/samples") for n in range(1, 9)}
summary = {n: json.loads((DEMO / "output" / sessions[n]["id"] / "result_summary.json").read_text(encoding="utf-8")) for n in range(1, 9)}


def tot(n):
    return detail[n]["stats"]["total_in"] + detail[n]["stats"]["total_out"]


def mean_vehicles(n):
    return num(statistics.mean(s["vehicles"] for s in samples[n]) if samples[n] else 0)


# constat visuel : relevé sur les images côte à côte (img/scene_*.png), pas calculé
scene_def = [
    ("Carrefour de nuit", "Shibuya, 6 s, lumières et foule", 3, 4,
     ["la plupart des véhicules ignorés", "voitures et bus détectés"]),
    ("Carrefour de jour", "Shibuya, 10 s accélérées, bus et foule", 5, 6,
     ["foule et façades prises pour des véhicules", "seuls les véhicules sont suivis"]),
    ("Pont embouteillé", "drone en mouvement, 9,3 s, trafic dense", 7, 8,
     ["immeubles et arbres détectés", "voitures et camions du pont détectés"]),
]
images = {"Carrefour de nuit": "scene_nuit.png", "Carrefour de jour": "scene_jour.png", "Pont embouteillé": "scene_pont.png"}
scenes = []
for name, desc, c, y, seen in scene_def:
    rows = [
        ["Ce que montre l'image", *seen],
        ["Passages comptés", str(tot(c)), str(tot(y))],
        ["Objets suivis par seconde (moyenne)", mean_vehicles(c), mean_vehicles(y)],
        ["Types reconnus", types(detail[c]), types(detail[y])],
    ]
    scenes.append({"name": name, "desc": desc, "image": images[name], "rows": rows})

ev = json.loads((PROJ / "docs" / "evaluation.json").read_text(encoding="utf-8"))["resultats"]
fps_c, fps_y = summary[1]["fps_processing"], summary[2]["fps_processing"]
def dur(n):
    sec = round(summary[n]["frames_processed"] / summary[n]["fps_processing"])
    return f"{sec // 60} min {sec % 60:02d} s" if sec >= 60 else f"{sec} s"
facts = {
    "values": {"fps_c": num(fps_c), "fps_y": num(fps_y), "dur_c": dur(1), "dur_y": dur(2)},
    "eval": ev,
    "scenes": scenes,
    "sessions": {n: sessions[n]["id"] for n in range(1, 9)},
    "check_autoroute_ui": {"classical": tot(1), "yolo": tot(2)},
}
(HERE / "facts.json").write_text(json.dumps(facts, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(facts, ensure_ascii=False, indent=2))
