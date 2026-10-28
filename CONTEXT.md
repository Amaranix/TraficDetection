# CONTEXT.md — Vehicle Counting and Tracking
> Source de vérité du projet. Toute personne ou IA qui lit ce fichier doit pouvoir réaliser le projet de A à Z.
> Dernière mise à jour : 2026-10-23

---

## 0. Hypothèses de départ

| Hypothèse | Valeur retenue | Justification |
|-----------|---------------|---------------|
| Environnement cible | CPU (variante GPU documentée) | Reproductibilité maximale sans matériel spécifique |
| Vidéo d'exemple | Libre de droits, à télécharger | Aucune vidéo imposée dans le brief |
| Modèle YOLO | YOLOv8n (nano) | Bon compromis vitesse/précision sur CPU |
| Interface démo | Streamlit | Plus simple qu'une API REST pour un usage pédagogique |
| Tracker | ByteTrack | Voir comparaison section 3 |
| Python | 3.11 | Dernière version stable avec support étendu |

---

## 1. Vue d'ensemble

### Problème traité
Compter automatiquement les véhicules qui franchissent une ligne virtuelle dans une vidéo de trafic, en distinguant la direction (IN / OUT) et la classe du véhicule (car, motorcycle, bus, truck).

### Objectifs
1. Détecter les véhicules image par image (bounding boxes + classes)
2. Suivre chaque véhicule entre les frames et lui attribuer un ID stable
3. Détecter le franchissement d'une ligne virtuelle configurable
4. Afficher les compteurs en overlay et exporter les résultats (vidéo annotée + CSV/JSON)
5. Rendre le tout reproductible en une commande (`docker compose up`)

### Périmètre

**In scope**
- Vidéo enregistrée (fichier MP4/AVI) — pas de flux RTSP live
- Classes COCO : `car`, `motorcycle`, `bus`, `truck`
- Single line crossing (une ligne par run)
- Comptage IN / OUT par classe
- Export vidéo annotée + CSV + JSON
- Interface Streamlit pour la démo

**Out of scope**
- Flux RTSP / caméra IP en temps réel
- Multi-lignes simultanées
- Fine-tuning du modèle de détection
- Estimation de vitesse ou de densité de trafic
- Déploiement cloud / haute disponibilité

### Cas d'usage
- Comptage de trafic routier (études d'urbanisme)
- Surveillance de péages et d'intersections
- Analyse de flux piétons/véhicules en zone urbaine

### Critères de succès mesurables

| Critère | Seuil d'acceptation |
|---------|-------------------|
| Erreur de comptage vs manuel | ≤ 5 % sur vidéo de validation |
| FPS processing (CPU, YOLOv8n) | ≥ 8 FPS sur 720p |
| ID switches / 100 véhicules | ≤ 10 |
| Pipeline reproductible | `docker compose up` sans intervention manuelle |
| Tests unitaires | Coverage ≥ 70 % sur les modules critiques |

---

## 2. Architecture & Pipeline

### Flux de données

```
┌──────────────┐
│  Vidéo MP4   │
│  (fichier)   │
└──────┬───────┘
       │ frames OpenCV
       ▼
┌──────────────────┐
│   DÉTECTION      │  YOLOv8n → bounding boxes (x,y,w,h) + classe + confiance
│   (yolo_detect)  │  Filtre : classes COCO véhicules, conf ≥ seuil configurable
└──────┬───────────┘
       │ Detections[]
       ▼
┌──────────────────┐
│   TRACKING       │  ByteTrack → attribue un track_id stable à chaque détection
│   (byte_track)   │  Entrée : bbox + score  |  Sortie : bbox + track_id + classe
└──────┬───────────┘
       │ Tracks[]
       ▼
┌──────────────────┐
│  LINE CROSSING   │  Vérifie si le centroïde a franchi la ligne virtuelle
│  (line_counter)  │  Gère le set des IDs déjà comptés (no double-count)
└──────┬───────────┘
       │ counts {IN, OUT} × {car, motorcycle, bus, truck}
       ▼
┌──────────────────┐
│  VISUALISATION   │  Dessine boxes, labels, trajectoires, ligne, compteurs
│  (annotator)     │  → frame annotée
└──────┬───────────┘
       │ frame annotée
       ▼
┌──────────────────┐
│     EXPORT       │  VideoWriter → MP4 annoté
│  (exporter)      │  CSVWriter  → events.csv
│                  │  JSONWriter → summary.json
└──────────────────┘
```

### Rôle de chaque module

| Module | Fichier | Responsabilité | Interface |
|--------|---------|----------------|-----------|
| `VideoReader` | `src/io/video_reader.py` | Ouvre la vidéo, itère sur les frames | `__iter__` → `(frame_idx, frame_bgr)` |
| `YOLODetector` | `src/detection/yolo_detector.py` | Inférence YOLOv8, filtre classes/conf | `detect(frame)` → `List[Detection]` |
| `ByteTracker` | `src/tracking/byte_tracker.py` | Wraps ByteTrack, attribue track_ids | `update(detections)` → `List[Track]` |
| `LineCounter` | `src/counting/line_counter.py` | Logique de franchissement | `update(tracks)` → `CounterState` |
| `Annotator` | `src/visualization/annotator.py` | Dessin sur frame (supervision) | `annotate(frame, tracks, state)` → `frame` |
| `Exporter` | `src/io/exporter.py` | CSV, JSON, VideoWriter | `write_frame(frame)`, `finalize()` |
| `Config` | `src/config.py` | Dataclass Pydantic validée depuis YAML | `Config.from_yaml(path)` |
| `Pipeline` | `src/pipeline.py` | Orchestre tous les modules | `run(config)` |

### Logique de franchissement de ligne (Line Crossing)

La ligne virtuelle est définie par deux points `P1 = (x1, y1)` et `P2 = (x2, y2)` dans l'espace image.

**Algorithme (produit vectoriel 2D)**

Pour chaque track :
1. Calculer le centroïde courant `C_curr = (cx, cy)` (centre bas de la bbox)
2. Récupérer le centroïde précédent `C_prev` (frame t-1)
3. Former le vecteur de déplacement `D = C_curr - C_prev`
4. Former le vecteur de ligne `L = P2 - P1`
5. Calculer le signe du produit vectoriel (z-composante) :
   - `sign_prev = sign((C_prev - P1) × L)`
   - `sign_curr = sign((C_curr - P1) × L)`
6. Si `sign_prev ≠ sign_curr` → franchissement détecté
7. Déterminer la direction :
   - Produit scalaire `D · L_perp > 0` → **IN**
   - Produit scalaire `D · L_perp < 0` → **OUT**
   - (où `L_perp = (-Ly, Lx)` est la normale à la ligne)
8. Vérifier que `track_id` n'est pas dans `counted_ids` → incrémenter le compteur, ajouter à `counted_ids`

**Gestion des cas limites**
- `C_prev = None` (première apparition) → skip, pas de franchissement possible
- Véhicule stationnaire qui oscille autour de la ligne → cooldown de N frames par track_id
- Track perdu puis réapparu avec même ID → géré par ByteTrack (re-identification)

---

## 3. Stack Technologique

### Comparaison des trackers

| Tracker | Précision (MOTA) | Vitesse CPU | Dépendances | Choix |
|---------|-----------------|-------------|-------------|-------|
| **ByteTrack** | ★★★★☆ | ★★★★★ | Légères (numpy, scipy) | ✅ **Retenu** |
| BoT-SORT | ★★★★★ | ★★★☆☆ | ReID model (lourd) | ❌ Trop lent CPU |
| DeepSORT | ★★★☆☆ | ★★★☆☆ | TorchReID (lourd) | ❌ Dépendances lourdes |

**Justification ByteTrack** : Meilleure vitesse sur CPU sans modèle ReID externe, MOTA compétitif, intégration native dans `supervision`.

### Comparaison des détecteurs

| Modèle | mAP50 COCO | FPS CPU (640px) | Taille | Choix |
|--------|-----------|-----------------|--------|-------|
| **YOLOv8n** | 37.3 | ~15 | 6.3MB | ✅ **Retenu (démo)** |
| YOLOv8s | 44.9 | ~10 | 22.5MB | Backup si précision insuffisante |
| RT-DETR-l | 53.0 | ~3 | 134MB | Trop lent CPU |
| SSD MobileNetV2 | 23.2 | ~20 | 16MB | Précision insuffisante |

### Stack finale

```
Python          3.11
ultralytics     8.3.x       # YOLOv8 + ByteTrack intégré
supervision     0.25.x      # LineZone, BoxAnnotator, TraceAnnotator
opencv-python   4.10.x      # lecture/écriture vidéo, dessin
torch           2.3.x       # CPU (+ torchvision)
torchvision     0.18.x
numpy           1.26.x
pydantic        2.x         # validation config
pyyaml          6.x         # lecture config YAML
streamlit       1.37.x      # interface démo
pytest          8.x         # tests
ruff            0.5.x       # lint + format
pre-commit      3.x         # hooks qualité
```

> ⚠️ **Versions non encore figées** — à vérifier au moment de l'installation et à fixer dans `requirements.txt` avec `pip freeze`.

---

## 4. Docker & Environnement

### Structure Docker

```
docker/
├── Dockerfile.cpu          # Build CPU (défaut)
├── Dockerfile.gpu          # Build GPU (NVIDIA CUDA 12.1)
└── docker-compose.yml
```

### `Dockerfile.cpu` (commenté)

```dockerfile
FROM python:3.11-slim-bookworm

# Dépendances système pour OpenCV
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 libsm6 libxext6 libxrender-dev libgomp1 \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copier et installer les dépendances Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copier le code source
COPY src/ ./src/
COPY configs/ ./configs/
COPY scripts/ ./scripts/

# Télécharger le modèle YOLO au build (évite le download au runtime)
RUN python -c "from ultralytics import YOLO; YOLO('yolov8n.pt')"

EXPOSE 8501

CMD ["streamlit", "run", "src/app.py", "--server.address=0.0.0.0"]
```

### `Dockerfile.gpu`

```dockerfile
FROM nvidia/cuda:12.1.0-cudnn8-runtime-ubuntu22.04

RUN apt-get update && apt-get install -y python3.11 python3.11-pip \
    libglib2.0-0 libsm6 libxext6 ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements-gpu.txt .
RUN pip3 install --no-cache-dir -r requirements-gpu.txt

COPY src/ ./src/
COPY configs/ ./configs/

RUN python3 -c "from ultralytics import YOLO; YOLO('yolov8n.pt')"

EXPOSE 8501
CMD ["streamlit", "run", "src/app.py", "--server.address=0.0.0.0"]
```

### `docker-compose.yml`

```yaml
version: "3.9"

services:
  vehicle-counter:
    build:
      context: .
      dockerfile: docker/Dockerfile.cpu
    image: vehicle-counter:latest
    ports:
      - "8501:8501"
    volumes:
      - ./data/input:/app/data/input:ro      # vidéos en entrée (read-only)
      - ./data/output:/app/data/output       # vidéos annotées + exports
      - ./models:/app/models                 # poids YOLO (cache)
    environment:
      - PYTHONUNBUFFERED=1
      - MODEL_PATH=/app/models/yolov8n.pt
      - CONF_THRESHOLD=0.3
      - DEVICE=cpu

  # Service batch (sans UI, traitement en ligne de commande)
  vehicle-counter-batch:
    build:
      context: .
      dockerfile: docker/Dockerfile.cpu
    image: vehicle-counter:latest
    volumes:
      - ./data/input:/app/data/input:ro
      - ./data/output:/app/data/output
      - ./models:/app/models
    environment:
      - MODEL_PATH=/app/models/yolov8n.pt
      - CONF_THRESHOLD=0.3
      - DEVICE=cpu
    command: >
      python scripts/run_pipeline.py
        --input /app/data/input/sample.mp4
        --config /app/configs/default.yaml
        --output /app/data/output/
    profiles:
      - batch
```

### Commandes Docker

```bash
# Build
docker compose build

# Démo Streamlit (ouvre http://localhost:8501)
docker compose up vehicle-counter

# Batch (traitement ligne de commande)
docker compose run --rm vehicle-counter-batch

# Arrêt
docker compose down

# Rebuild complet
docker compose build --no-cache
```

### `.dockerignore`

```
__pycache__/
*.pyc
*.egg-info/
.git/
.pytest_cache/
.ruff_cache/
notebooks/
*.ipynb
data/output/
tests/
docs/
```

---

## 5. Données

### Vidéos d'exemple libres de droits

| Source | Licence | URL | Résolution | Durée | Notes |
|--------|---------|-----|-----------|-------|-------|
| Pexels — "Traffic Highway" | CC0 | https://www.pexels.com/video/8234627 | 1920×1080 | ~30s | Vue de dessus, dense |
| Pexels — "City Traffic" | CC0 | https://www.pexels.com/video/3015481 | 1280×720 | ~20s | Vue latérale, carrefour |
| VIRAT Dataset (sample) | Public research | https://viratdata.org | 1920×1080 | ~60s | Parking, référence académique |

> Script de téléchargement fourni dans `scripts/download_sample.sh`. Les URLs Pexels nécessitent un compte gratuit pour l'API.

### Modèle pré-entraîné

- **YOLOv8n.pt** entraîné sur COCO80
- Classes utilisées (IDs COCO) :
  - 2 → `car`
  - 3 → `motorcycle`
  - 5 → `bus`
  - 7 → `truck`
- **Fine-tuning** : non requis pour la démo. Justification : COCO couvre bien les véhicules courants en conditions normales. Un fine-tuning serait pertinent pour des vues aériennes ou des conditions nocturnes.

### Organisation des dossiers

```
data/
├── input/          # Vidéos source (montées en volume Docker)
│   └── sample.mp4
├── output/         # Générés automatiquement
│   ├── sample_annotated.mp4
│   ├── events.csv
│   └── summary.json
└── validation/     # Vidéos de test avec ground truth
    └── val_01.mp4

models/
└── yolov8n.pt      # Téléchargé au build Docker ou par script
```

---

## 6. Structure du Dépôt

```
vehicle-counting/
│
├── src/                            # Code source principal
│   ├── __init__.py
│   ├── config.py                   # Dataclass Pydantic + chargement YAML
│   ├── pipeline.py                 # Orchestrateur principal
│   ├── app.py                      # Interface Streamlit
│   ├── detection/
│   │   ├── __init__.py
│   │   └── yolo_detector.py        # Wrapper YOLOv8
│   ├── tracking/
│   │   ├── __init__.py
│   │   └── byte_tracker.py         # Wrapper ByteTrack (via supervision/ultralytics)
│   ├── counting/
│   │   ├── __init__.py
│   │   └── line_counter.py         # Logique franchissement de ligne
│   ├── visualization/
│   │   ├── __init__.py
│   │   └── annotator.py            # Dessin sur frames (supervision annotators)
│   └── io/
│       ├── __init__.py
│       ├── video_reader.py         # Itérateur OpenCV sur vidéo
│       └── exporter.py             # VideoWriter + CSV + JSON
│
├── configs/
│   └── default.yaml                # Configuration par défaut (voir section)
│
├── scripts/
│   ├── run_pipeline.py             # Point d'entrée batch (CLI)
│   └── download_sample.sh          # Téléchargement vidéo d'exemple
│
├── tests/
│   ├── conftest.py                 # Fixtures pytest
│   ├── unit/
│   │   ├── test_line_counter.py    # Tests unitaires logique franchissement
│   │   ├── test_config.py          # Tests validation config
│   │   └── test_annotator.py
│   └── integration/
│       └── test_pipeline.py        # Test bout en bout sur vidéo courte
│
├── notebooks/
│   └── exploration.ipynb           # Exploration et debug (non requis pour la démo)
│
├── docker/
│   ├── Dockerfile.cpu
│   ├── Dockerfile.gpu
│   └── docker-compose.yml
│
├── docs/
│   ├── architecture.md
│   └── presentation.md             # Plan des slides
│
├── data/                           # Vidéos (gitignorées)
│   ├── input/
│   ├── output/
│   └── validation/
│
├── models/                         # Poids YOLO (gitignorés)
│
├── .github/
│   └── workflows/
│       └── ci.yml                  # Tests automatiques
│
├── .pre-commit-config.yaml
├── .gitignore
├── .dockerignore
├── pyproject.toml                  # Config ruff, pytest, mypy
├── requirements.txt                # CPU
├── requirements-gpu.txt            # GPU (+ torch CUDA)
├── requirements-dev.txt            # Tests + outils qualité
├── CONTEXT.md                      # Ce fichier
└── README.md                       # Quick start
```

### Fichier de configuration YAML (`configs/default.yaml`)

```yaml
# configs/default.yaml

model:
  path: models/yolov8n.pt           # chemin relatif ou absolu
  confidence_threshold: 0.3         # seuil de confiance minimum
  iou_threshold: 0.5                # NMS IoU threshold
  device: cpu                       # "cpu" | "cuda" | "mps"
  classes: [2, 3, 5, 7]             # car, motorcycle, bus, truck (IDs COCO)

tracker:
  type: bytetrack                   # "bytetrack" | "botsort"
  track_high_thresh: 0.5
  track_low_thresh: 0.1
  new_track_thresh: 0.6
  track_buffer: 30                  # frames de mémoire track perdu
  match_thresh: 0.8

line:
  # Coordonnées normalisées [0, 1] → multiplier par (width, height)
  start: [0.1, 0.5]                 # point gauche de la ligne
  end: [0.9, 0.5]                   # point droit de la ligne
  crossing_cooldown_frames: 5       # anti-double-comptage

video:
  input_path: data/input/sample.mp4
  output_path: data/output/
  resize_width: 1280                # null pour garder la résolution originale
  fps_process: null                 # null = FPS natif de la vidéo

export:
  save_video: true
  save_csv: true
  save_json: true
  show_trajectories: true
  show_class_counts: true

visualization:
  box_thickness: 2
  text_scale: 0.5
  line_color: [0, 255, 0]           # BGR
  in_color: [255, 0, 0]             # BGR — véhicules entrants
  out_color: [0, 0, 255]            # BGR — véhicules sortants
```

---

## 7. Plan d'Exécution par Phases

### Phase 0 — Cadrage et Setup *(~2h)*

**Objectif** : Repo fonctionnel, environnement reproductible, Docker buildable.

**Tâches**
1. Créer la structure de dossiers complète
2. Initialiser `pyproject.toml`, `.gitignore`, `.pre-commit-config.yaml`
3. Écrire `requirements.txt` avec versions vérifiées (pip install + pip freeze)
4. Écrire `src/config.py` (Pydantic dataclass + chargement YAML)
5. Écrire `configs/default.yaml`
6. Écrire `Dockerfile.cpu` et `docker-compose.yml`
7. Vérifier que le build Docker réussit
8. Télécharger la vidéo d'exemple

**Commandes**
```bash
# Environnement local dev
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt

# Test build Docker
docker compose build
```

**Critères d'acceptation**
- [ ] `docker compose build` sans erreur
- [ ] `from src.config import Config; Config.from_yaml("configs/default.yaml")` sans exception
- [ ] Vidéo d'exemple présente dans `data/input/`

---

### Phase 1 — Détection *(~3h)*

**Objectif** : YOLOv8 détecte les véhicules sur images et sur vidéo.

**Tâches**
1. Écrire `src/detection/yolo_detector.py`
2. Écrire `src/io/video_reader.py`
3. Script de test rapide : affichage des bounding boxes sur quelques frames
4. Vérifier les classes détectées (IDs 2, 3, 5, 7)

**Commandes**
```bash
python -c "
from src.detection.yolo_detector import YOLODetector
from src.io.video_reader import VideoReader
d = YOLODetector('models/yolov8n.pt', conf=0.3, classes=[2,3,5,7])
for idx, frame in VideoReader('data/input/sample.mp4'):
    dets = d.detect(frame)
    print(f'Frame {idx}: {len(dets)} detections')
    if idx > 5: break
"
```

**Critères d'acceptation**
- [ ] Détections > 0 sur les frames avec véhicules visibles
- [ ] Classes correctement filtrées (pas de piétons, etc.)
- [ ] FPS inférence mesuré et > 8

---

### Phase 2 — Tracking *(~3h)*

**Objectif** : Chaque véhicule reçoit un `track_id` stable entre les frames.

**Tâches**
1. Écrire `src/tracking/byte_tracker.py` (wrapper `sv.ByteTrack`)
2. Intégrer tracking dans une mini-pipeline frames → tracks
3. Visualiser les IDs sur une séquence vidéo de test
4. Mesurer les ID switches sur ~100 véhicules (comptage manuel ou semi-auto)

**Commandes**
```bash
python scripts/run_pipeline.py --input data/input/sample.mp4 --mode track_only
```

**Critères d'acceptation**
- [ ] IDs stables sur au moins 10 frames consécutives pour véhicules visibles
- [ ] Pas de crash si aucun véhicule dans une frame
- [ ] ID switches ≤ 10 / 100 véhicules (estimation visuelle)

---

### Phase 3 — Line Crossing & Comptage *(~4h)*

**Objectif** : Compter les franchissements IN/OUT par classe.

**Tâches**
1. Écrire `src/counting/line_counter.py` avec la logique produit vectoriel
2. Gérer le set `counted_ids` et le cooldown anti-double-comptage
3. Écrire les tests unitaires `tests/unit/test_line_counter.py`
4. Valider manuellement sur vidéo courte (comptage main ↔ comptage auto)

**Tests unitaires minimaux**
- Franchissement du bas vers le haut → IN
- Franchissement du haut vers le bas → OUT
- Track qui oscille autour de la ligne → pas de double-comptage
- Track qui disparaît avant de franchir → pas compté

**Critères d'acceptation**
- [ ] `pytest tests/unit/test_line_counter.py` → 100% pass
- [ ] Erreur comptage ≤ 5% vs manuel sur vidéo de validation

---

### Phase 4 — Visualisation & Export *(~3h)*

**Objectif** : Vidéo annotée propre + fichiers de sortie CSV/JSON.

**Tâches**
1. Écrire `src/visualization/annotator.py` (BoxAnnotator, LabelAnnotator, TraceAnnotator de supervision)
2. Dessiner la ligne de comptage (couleur configurable)
3. Overlay des compteurs IN/OUT par classe (coin de l'image)
4. Écrire `src/io/exporter.py` (VideoWriter OpenCV, CSV event par franchissement, JSON summary)
5. Vérifier lisibilité de la vidéo de sortie

**Format CSV (events.csv)**
```
frame_id,timestamp_s,track_id,class,direction,x,y
```

**Format JSON (summary.json)**
```json
{
  "video": "sample.mp4",
  "duration_s": 30.2,
  "total_in": {"car": 12, "truck": 3, ...},
  "total_out": {"car": 11, ...},
  "fps_processing": 10.4
}
```

**Critères d'acceptation**
- [ ] Vidéo MP4 annotée lisible dans VLC
- [ ] CSV contient un événement par franchissement
- [ ] JSON contient les totaux cohérents avec CSV

---

### Phase 5 — Démo Reproductible *(~3h)*

**Objectif** : La démo tourne en une commande.

**Tâches**
1. Écrire `src/pipeline.py` (orchestrateur complet)
2. Écrire `scripts/run_pipeline.py` (CLI argparse)
3. Écrire `src/app.py` (interface Streamlit : upload vidéo, paramètres ligne, visualisation résultats)
4. Tester `docker compose up` bout en bout

**Commande finale démo**
```bash
# Démo interactive
docker compose up vehicle-counter
# → http://localhost:8501

# Démo batch
docker compose run --rm vehicle-counter-batch
```

**Critères d'acceptation**
- [ ] `docker compose up` fonctionne sur machine fraîche (après `git clone`)
- [ ] Streamlit affiche la vidéo annotée + compteurs
- [ ] Temps total < 5 minutes sur machine standard

---

### Phase 6 — Évaluation & Tests *(~4h)*

**Objectif** : Valider les performances et la robustesse.

**Tâches**
1. Compléter les tests unitaires (coverage ≥ 70%)
2. Écrire `tests/integration/test_pipeline.py` (vidéo courte 10s, vérification outputs)
3. Mesurer FPS, MOTA, ID switches sur vidéo de validation
4. Profiler les bottlenecks (cProfile ou py-spy)
5. Optimiser si FPS < 8 (réduire résolution, skip frames)

**Commandes**
```bash
pytest tests/ --cov=src --cov-report=term-missing
python -m cProfile -o profile.out scripts/run_pipeline.py --input data/validation/val_01.mp4
```

**Critères d'acceptation**
- [ ] `pytest` 100% pass
- [ ] Coverage ≥ 70%
- [ ] FPS ≥ 8 sur 720p CPU
- [ ] Erreur comptage ≤ 5%

---

### Phase 7 — Documentation & Présentation *(~3h)*

**Objectif** : Projet présentable et clés en main.

**Tâches**
1. Compléter `README.md` (badges, quick start, description pipeline, résultats)
2. Écrire `docs/presentation.md` (voir section 10)
3. Mettre à jour `CONTEXT.md` (journal de bord)
4. Vérifier que `docker compose up` fonctionne sur machine propre (test final)

**Critères d'acceptation**
- [ ] README lisible par quelqu'un qui n'a pas participé au projet
- [ ] Slides de présentation complètes
- [ ] Definition of Done cochée intégralement (section 11)

---

## 8. Évaluation

### Métriques de détection
- **Precision** = TP / (TP + FP) — mesurée par classe
- **Recall** = TP / (TP + FN)
- **mAP@50** — disponible via `ultralytics` benchmark (non prioritaire, modèle pré-entraîné)

### Métriques de tracking
- **MOTA** (Multiple Object Tracking Accuracy) = 1 - (FP + FN + IDSW) / GT
- **IDF1** — identité préservée au fil du temps
- **ID Switches** — nombre de changements d'ID sur des tracks continus

> Pour la démo, l'évaluation sera semi-manuelle (comptage visuel sur vidéo courte de 30s).

### Métriques de comptage
- **Erreur absolue** = |comptage_auto - comptage_manuel|
- **Erreur relative** = erreur_absolue / comptage_manuel × 100

### Métriques de performance
- **FPS** mesuré avec `time.perf_counter` sur 100 frames
- **Latence par frame** = 1 / FPS
- **RAM** : mesurée via `psutil`
- **GPU VRAM** : `nvidia-smi` (variante GPU uniquement)

### Protocole de test

1. Vidéo de validation : `data/validation/val_01.mp4` (~30s, comptage manuel préalable)
2. Lancer le pipeline et récupérer `summary.json`
3. Comparer totaux IN/OUT auto vs manuel
4. Calculer erreur relative par classe

---

## 9. Risques & Solutions

| Risque | Impact | Probabilité | Mitigation |
|--------|--------|-------------|-----------|
| Occultations entre véhicules | ID switches, double-comptage | Haute | ByteTrack gère mieux que DeepSORT ; `track_buffer` élevé |
| Véhicule oscille autour de la ligne | Double-comptage | Moyenne | Cooldown de 5 frames par `track_id` après franchissement |
| Faible luminosité / nuit | Détections manquées | Moyenne | Augmenter seuil de confiance bas, fine-tuning optionnel |
| Pluie / reflets | Faux positifs | Faible | Filtre NMS IOU + seuil de confiance min. 0.3 |
| Véhicules petits / lointains | Détections manquées | Moyenne | Réduire `conf_threshold` à 0.25, utiliser YOLOv8s |
| Mauvais angle caméra (oblique) | Franchissement non détecté | Moyenne | Ajuster coordonnées de ligne dans config YAML |
| CPU trop lent (> 10s/frame) | Pipeline inutilisable | Faible | Skip frames (`process_every_n=2`), réduire résolution à 640px |
| Réapparition d'un track perdu | Double-comptage | Faible | Vérification du set `counted_ids` (immuable par track_id) |

---

## 10. Plan de la Présentation / Démo

### Structure des slides (10–15 min)

1. **Contexte & Problème** (2 min) — Pourquoi compter les véhicules ? Limites du comptage manuel.
2. **Pipeline technique** (3 min) — Schéma flux, rôle de chaque module, choix technologiques clés (YOLO, ByteTrack, produit vectoriel).
3. **Démo live** (5 min) — Streamlit : charger vidéo → configurer ligne → lancer → afficher vidéo annotée + compteurs.
4. **Résultats chiffrés** (2 min) — Erreur de comptage, FPS, ID switches mesurés.
5. **Limites & Perspectives** (2 min) — Cas difficiles, fine-tuning possible, extension RTSP.

### Scénario de démo

```
1. docker compose up vehicle-counter
2. Ouvrir http://localhost:8501
3. Uploader data/input/sample.mp4
4. Placer la ligne virtuelle sur l'interface
5. Cliquer "Run"
6. Montrer la vidéo annotée + les compteurs temps réel
7. Télécharger summary.json et events.csv
```

### Exemple de résultats attendus (à valider)

| Classe | IN (manuel) | IN (auto) | OUT (manuel) | OUT (auto) |
|--------|-------------|-----------|-------------|-----------|
| car | 15 | 14 | 13 | 13 |
| truck | 3 | 3 | 2 | 2 |
| bus | 1 | 1 | 1 | 1 |
| **Erreur** | — | **3.4%** | — | **0%** |

---

## 11. Definition of Done

### Checklist finale

**Code**
- [ ] `src/pipeline.py` fonctionne bout en bout sur `sample.mp4`
- [ ] Tous les modules sont typés (type hints) et commentés
- [ ] Aucun chemin codé en dur (tout via Config)
- [ ] `ruff check src/` → 0 erreurs

**Docker**
- [ ] `docker compose build` sans erreur sur machine propre
- [ ] `docker compose up vehicle-counter` ouvre Streamlit sur :8501
- [ ] Vidéo annotée générée dans `data/output/`

**Tests**
- [ ] `pytest tests/` → 100% pass
- [ ] Coverage ≥ 70% sur `src/`

**Documentation**
- [ ] `README.md` contient : description, quick start Docker, exemple de commande batch
- [ ] `CONTEXT.md` à jour avec résultats finaux

**Démo**
- [ ] Vidéo annotée de 30s avec compteurs visibles et corrects
- [ ] `summary.json` et `events.csv` générés et cohérents
- [ ] Slides de présentation complètes (10 slides max)

**Résultats**
- [ ] Erreur comptage ≤ 5% sur vidéo de validation
- [ ] FPS ≥ 8 sur 720p CPU
- [ ] ID switches ≤ 10/100 véhicules

---

## 12. Journal de Bord

### Décisions prises

| Date | Décision | Justification |
|------|----------|---------------|
| 2026-10-23 | ByteTrack retenu sur DeepSORT/BoT-SORT | Vitesse CPU, dépendances légères |
| 2026-10-23 | YOLOv8n comme modèle de départ | FPS suffisant sur CPU, upgrade vers YOLOv8s si précision insuffisante |
| 2026-10-23 | Streamlit pour l'interface démo | Rapidité de développement, pas de JS requis |
| 2026-10-23 | Coordonnées de ligne normalisées [0,1] | Indépendant de la résolution vidéo |

### État d'avancement

- ☐ Phase 0 — Cadrage et Setup
- ☐ Phase 1 — Détection
- ☐ Phase 2 — Tracking
- ☐ Phase 3 — Line Crossing & Comptage
- ☐ Phase 4 — Visualisation & Export
- ☐ Phase 5 — Démo reproductible
- ☐ Phase 6 — Évaluation & Tests
- ☐ Phase 7 — Documentation & Présentation

### Problèmes rencontrés

*(à remplir au fil du développement)*
