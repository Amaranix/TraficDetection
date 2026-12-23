# Vigie : documentation

Vigie analyse une vidéo de circulation. Il détecte les véhicules (voitures, motos, bus, camions), les suit d'une image à l'autre, compte ceux qui franchissent une ou plusieurs lignes, estime leur vitesse, la densité du trafic, les files d'attente aux feux et les trajets entre lignes, puis présente le tout dans une interface web.

`CONTEXT.md` reste le cahier des charges initial. Il décrit le projet tel qu'il était prévu, pas tel qu'il est aujourd'hui.

---

## 1. Démarrer

### En local (Windows, Python 3.13, Node 22)

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
cd web && npm install && npm run build && cd ..
uvicorn src.api:app --port 8000
```

L'interface s'ouvre sur http://localhost:8000. Au premier lancement, Ultralytics télécharge le modèle `models/yolov8m.pt` s'il est absent.

Pour développer l'interface avec rechargement automatique : laisser `uvicorn` tourner, puis `cd web && npm run dev` et ouvrir http://localhost:5173 (les appels `/api` sont relayés vers le port 8000).

### Avec Docker

```bash
docker compose -f docker/docker-compose.yml up                              # CPU, http://localhost:8000
docker compose -f docker/docker-compose.yml --profile gpu up omniroute-gpu  # GPU NVIDIA
docker compose -f docker/docker-compose.yml --profile batch run batch --input data/input/ma_video.mp4
```

L'image compile l'interface React puis sert l'API. Le dossier `data/` (vidéos, résultats, base) et le dossier `models/` sont montés depuis le projet : rien n'est perdu à l'arrêt du conteneur.

### En ligne de commande

```bash
python -m src.pipeline --input data/input/ma_video.mp4 [--config configs/default.yaml]
```

`scripts/run_pipeline.py` fait la même chose. Les résultats arrivent dans `data/output/<session>/`.

---

## 2. Utiliser l'interface

1. **Tableau des analyses** (accueil) : l'analyse en cours en grand (image annotée en direct, compteurs à palettes par ligne, progression, temps restant), puis le tableau des départs : toutes les analyses numérotées, avec leur statut. Une analyse terminée pendant votre absence reste marquée « Nouveau » jusqu'à ce que vous l'ouvriez.
2. **Nouvelle analyse** : déposez une vidéo (jusqu'à 4 Go) ou choisissez-en une déjà envoyée, puis dessinez directement sur sa première image :
   - **Ligne de comptage** : cliquer-glisser. La flèche indique le sens compté comme entrée (IN). Une ligne par voie ou par branche de carrefour ; le bouton à double flèche inverse le sens ; un « sens autorisé » déclenche une alerte de contresens.
   - **Zone d'attente** : cliquer les coins (par exemple juste avant un feu), puis cliquer le premier point ou appuyer sur Entrée. On y mesure la file et le temps d'attente.
   - **Zone analysée** : polygone hors duquel les véhicules sont ignorés.
   - La grille aimantée aide à placer les points ; un clic sélectionne un élément, ses poignées le déforment, Suppr le retire, Échap annule.
   - Réglages : seuil de détection, vitesse d'alerte, floutage des plaques et des piétons.
3. **File d'analyses** : une seule analyse tourne à la fois (le processeur est saturé par la détection) ; les suivantes attendent et démarrent seules. Fermer le navigateur n'arrête rien. « Arrêter l'analyse » interrompt proprement en gardant les résultats ; « Retirer de la file » annule une analyse pas encore lancée.
4. **Résultats d'une analyse**, en cinq onglets :
   - **Synthèse** : entrées, sorties, vitesse au passage, alertes ; détail par ligne et par type ; passages dans le temps ; véhicules dans la zone seconde par seconde, colorés selon le niveau (fluide, dense, bouché) ; répartition des vitesses.
   - **Trajets** : matrice origine-destination entre lignes, filtrable par type de véhicule.
   - **Files d'attente** : par zone, file maximale, nombre de véhicules arrêtés, attente moyenne et maximale, et courbe des véhicules arrêtés.
   - **Événements** : passages (filtrables par type, sens, ligne, vitesse) et alertes ; un clic positionne la vidéo annotée juste avant l'instant choisi.
   - **Fichiers** : rapport Excel, vidéo annotée, CSV, JSON, carte des zones fréquentées.
5. **Comparer** : deux analyses côte à côte, débits ramenés à la minute, et courbe des passages par minute.

Thème clair ou sombre : bouton en haut à droite (le réglage du système est suivi par défaut).

---

## 3. Architecture

```
web/ (React, Vite, TypeScript)          src/pipeline.py (un processus par analyse)
  │  requêtes /api                        VideoReader ─> YOLODetector ─> filtre taille + zone
  ▼                                            │                                 │
src/api.py (FastAPI)                           ▼                                 ▼
  file d'analyses ─ lance ───────────>  floutage <── personnes          ByteTracker (+ vote de classe)
  résultats  <── SQLite (WAL) <──────┐         │                                 │
  fichiers   <── data/output/<id>/   │         ▼                                 ▼
                                     └── Exporter / DB <── Annotator <── LineCounter x N, SpeedCalculator,
                                                                          congestion, files d'attente,
                                                                          alertes, carte de chaleur
```

| Module | Rôle |
|---|---|
| `web/` | Interface : tableau des analyses, éditeur de lignes et de zones, suivi en direct, résultats, comparaison |
| `src/api.py` | API : vidéos, file d'analyses (une à la fois, lancement automatique), résultats, fichiers ; sert aussi l'interface compilée |
| `src/pipeline.py` | Boucle d'analyse complète, utilisée par l'interface et la ligne de commande |
| `src/config.py` | Configuration validée (Pydantic) depuis `configs/default.yaml` |
| `src/io/video_reader.py` | Lecture vidéo, redimensionnement à 960 px de large |
| `src/detection/yolo_detector.py` | Détection YOLOv8, classes COCO 2, 3, 5, 7 (et 0 = personne pour le floutage) |
| `src/tracking/byte_tracker.py` | Suivi ByteTrack, identifiants stables et classe stabilisée par vote |
| `src/detection/classical_detector.py` | Méthode classique : soustraction de fond MOG2, morphologie, contours |
| `src/tracking/centroid_tracker.py` | Méthode classique : suivi par distance des centroïdes |
| `src/counting/line_counter.py` | Franchissement d'une ligne, sens IN/OUT |
| `src/analysis/speed_calculator.py` | Vitesse : estimation par la taille des véhicules, ou calibration au sol |
| `src/analysis/traffic.py` | Congestion, files d'attente (`QueueMonitor`), matrice origine-destination, carte de chaleur |
| `src/visualization/annotator.py` | Dessin des boîtes, trajectoires, lignes, zone et compteurs |
| `src/visualization/privacy.py` | Pixellisation des plaques et des têtes de piétons |
| `src/io/exporter.py` | Vidéo annotée (MP4), CSV des passages, résumé JSON |
| `src/io/report.py` | Rapport Excel |
| `src/db/database.py` | Base SQLite : sessions (numérotées), passages, échantillons, alertes, files d'attente |

---

## 4. Fonctionnement détaillé

### Deux méthodes de détection

Le cahier des charges du sujet 21 impose une chaîne classique, sans apprentissage profond. Vigie propose les deux, au choix dans les réglages d'une nouvelle analyse (`model.method` : `classical` ou `yolo`) :

| Étape du cahier des charges | Méthode classique (`classical`) | Méthode YOLO (`yolo`) |
|---|---|---|
| 1. Prétraitement | Flou gaussien, soustraction de fond MOG2, ombres retirées | Redimensionnement à 960 px |
| 2. Extraction de caractéristiques | Ouverture et fermeture morphologiques, contours externes, filtre d'aire, boîte et centroïde | Boîtes et classes données par YOLOv8m |
| 3. Apprentissage / association | Ligne virtuelle ; suivi par distance des centroïdes (appariement glouton du plus proche) | Ligne virtuelle ; ByteTrack et vote de classe |
| 4. Reconnaissance | Trajectoires et comptage au franchissement | Idem, avec le type de véhicule |

La méthode classique ne connaît pas le type des véhicules (tout est « véhicule ») et ne voit pas un véhicule à l'arrêt : il se fond dans le fond appris par MOG2. Elle confond aussi deux véhicules collés en un seul contour. `python scripts/compare_methods.py --input <vidéo>` fait tourner les deux méthodes sur la même vidéo et écrit le tableau dans `docs/comparaison_methodes.md`.

### Détection

- **Modèle** : YOLOv8m (« medium »), pré-entraîné sur COCO.
- **Pourquoi pas le modèle léger** : mesuré sur `sample.mp4` (4K redimensionné à 960 px), `yolov8n` tourne 4 fois plus vite (10,7 contre 2,5 images/s) mais ne trouve qu'un tiers des véhicules (4,4 détections par image contre 12,9). Il confondait aussi souvent bus et voitures.
- **Filtres** : les boîtes plus petites que `min_box_area` (0,02 % de l'image) sont ignorées, ainsi que les véhicules hors de la zone analysée.

### Suivi et classe stable

ByteTrack (bibliothèque supervision) attribue un identifiant à chaque véhicule. Il est retenu pour sa vitesse sur CPU, sans modèle de ré-identification. BoT-SORT et DeepSORT en demandent un et sont trop lents sur CPU.

La classe affichée vient d'un vote sur les 30 dernières images, pondéré par surface × confiance :
- **Pourquoi pondérer** : un bus vu de loin ou en partie caché est souvent détecté comme une voiture. Ses vues proches et nettes doivent compter davantage.
- **Pourquoi seulement 30 images** : un vote sur toute la vie du suivi gardait une mauvaise classe quand un bus récupérait l'identifiant d'une voiture. C'est arrivé sur `sample.mp4`.

### Comptage

- **Principe** : le côté de la ligne où se trouve le véhicule est donné par le signe du produit vectoriel `(centre - P1) × (P2 - P1)`. Le centre utilisé est le bas de la boîte, c'est-à-dire le contact avec le sol. Un changement de signe signifie un franchissement.
- **Segment, pas droite infinie** : le passage n'est compté que s'il a lieu entre les deux extrémités de la ligne. Sans cela, plusieurs lignes, une par voie, compteraient les mêmes véhicules.
- **Centre pile sur la ligne** : le côté précédent est conservé, et le passage est compté à l'image suivante. Avant correction, ces passages étaient perdus.
- **Délai anti-double comptage** : `crossing_cooldown_frames`. Un véhicule qui oscille sur la ligne n'est compté qu'une fois.

### Vitesse

Deux modes :

| Mode | Réglage | Précision |
|---|---|---|
| Automatique (par défaut) | aucun | estimation, environ 20 à 30 % d'erreur |
| Calibré | 4 coins d'un rectangle réel au sol et ses dimensions, dans `configs/default.yaml` | dépend de la mesure |

**Mode automatique.** La taille moyenne réelle de chaque type de véhicule sert de règle : voiture 4,5 × 1,8 m, moto 2,1 × 0,8 m, bus 12 × 2,5 m, camion 8 × 2,5 m.
- **Calcul** : si un véhicule avance de N fois sa propre longueur à l'image, il a parcouru N fois sa longueur réelle.
- **Perspective** : elle est gérée d'elle-même, car un véhicule lointain est plus petit à l'image. Il n'y a rien à mesurer, ce qui convient à des vidéos toujours différentes.
- **Mouvement en diagonale** : la largeur du véhicule est ajoutée en proportion.

**Lissage.** La vitesse est calculée sur 15 images :
- en dessous de 5 km/h, le véhicule est considéré à l'arrêt (0) ;
- au-dessus de 160 km/h, la mesure est jugée aberrante et ignorée ;
- tant qu'aucune mesure fiable n'existe, la vitesse est absente : NULL en base, vide dans le CSV, et non 0, qui faussait les moyennes.

Dans l'interface et sur la vidéo, une vitesse estimée est précédée de « ≈ » ou de « ~ ».

**Limite.** La précision réelle n'a pas été mesurée sur une vérité terrain. Sur `sample.mp4`, les voitures sortent entre 40 et 65 km/h au carrefour de Shibuya, ce qui est plausible, mais n'a pas été vérifié.

### Congestion et alertes

**Niveau de trafic.** Il est calculé une fois par seconde de vidéo, à partir de trois mesures : le nombre de véhicules dans la zone, leur taux d'occupation (surface des véhicules / surface de la zone) et leur vitesse moyenne.

| Niveau | Condition |
|---|---|
| Bouché | occupation ≥ 30 %, ou au moins 3 véhicules à moins de 10 km/h en moyenne |
| Dense | occupation ≥ 15 %, ou moins de 25 km/h en moyenne |
| Fluide | sinon |

Ces seuils sont empiriques (`src/analysis/traffic.py`).

**Alertes :**
- vitesse au passage au-dessus de la limite réglée ;
- passage dans le sens interdit d'une ligne ;
- trafic bouché pendant 10 s d'affilée.

### Confidentialité

Aucune plaque n'est lue. La base, le CSV et le JSON ne contiennent aucune image.

L'aperçu et la vidéo exportée pixellisent :
- la zone bas-centre de chaque véhicule, où se trouve la plaque ;
- le haut de chaque piéton détecté.

Le floutage des plaques est un raccourci : la zone de plaque est supposée, pas détectée. Si des plaques restent lisibles sur certaines vidéos, il faudra ajouter un modèle de détection de plaques, en vérifiant sa licence.

---

## 5. Données produites

Chaque analyse crée un dossier `data/output/<session>/` :

| Fichier | Contenu |
|---|---|
| `result_annotated.mp4` | Vidéo annotée, floutée (codec mp4v : lisible dans VLC, pas toujours dans un navigateur) |
| `result_events.csv` | Un passage par ligne : instant, ligne, véhicule, type, sens, vitesse |
| `result_summary.json` | Totaux par type, par ligne, FPS de traitement, statut |
| `heatmap.jpg` | Zones les plus fréquentées |
| `preview.jpg` | Dernière image annotée (suivi en direct) |
| `config.yaml` | Réglages exacts utilisés |
| `log.txt` | Journal du processus d'analyse |

La base `data/omniroute.db` (SQLite, hors Git) contient quatre tables :
- `sessions` : statut, progression, réglages ;
- `crossings` : passages ;
- `samples` : congestion, une ligne par seconde ;
- `alerts`.

Les bases créées avec une version plus ancienne sont migrées automatiquement : la colonne `line_name` est ajoutée.

---

## 6. Configuration (`configs/default.yaml`)

| Section | Clés principales |
|---|---|
| `model` | `path` (yolov8m.pt), `confidence_threshold`, `iou_threshold`, `device` (cpu/cuda), `classes`, `min_box_area` |
| `tracker` | paramètres ByteTrack. La cadence suit automatiquement celle de la vidéo. |
| `lines` | liste de lignes : `name`, `start`, `end` (normalisés de 0 à 1), `crossing_cooldown_frames`, `expected_direction` |
| `calibration` | `ground_points` (4 coins), `ground_width_m`, `ground_length_m` ; vide = vitesse automatique |
| `roi` | polygone de la zone analysée (au moins 3 points) |
| `analysis` | `speed_limit_kmh` (null = pas d'alerte) |
| `privacy` | `blur_plates`, `blur_people` |
| `video` | `resize_width` (960), `output_path` |

L'interface reprend ce fichier puis applique ses propres réglages. `python scripts/find_line.py` dessine les lignes et le rectangle de calibration sur la première image de `video.input_path`, dans `data/output/debug_line.jpg`.

---

## 7. Performances mesurées

Mesures sur un Intel Core i5-8265U (4 cœurs, 1,6 GHz), avec la vidéo 4K redimensionnée à 960 px :

| Configuration | Images/s | Détections par image |
|---|---|---|
| YOLOv8m, PyTorch (retenu) | 2,2 à 3,1 | 12,9 |
| YOLOv8m, OpenVINO FP32 | 2,0 | 13,0 |
| YOLOv8m, OpenVINO INT8 | 2,6 | 12,9 |
| YOLOv8n, PyTorch | 10,7 | 4,4 |

**OpenVINO** n'apporte pas de gain notable sur ce processeur. Il a été écarté pour ne pas ajouter de complexité. Pour le réessayer, il faut `openvino==2025.4.1`, la dernière version compatible avec l'exportateur d'Ultralytics 8.3.44. Le détecteur accepte déjà un modèle exporté.

**Saut d'images** : il a été essayé puis abandonné. Il ralentissait l'interface sans améliorer le résultat.

**Débit réel** : avec le suivi, le comptage et l'export, le pipeline complet traite environ 2 images/s. Une minute de vidéo à 60 images/s demande donc environ 30 minutes. Le traitement en arrière-plan permet de laisser tourner.

---

## 8. Tests et qualité

```bash
pip install -r requirements-dev.txt
ruff check src/ tests/ scripts/
pytest tests/unit/ --cov=src
cd web && npm run lint && npm run build
```

- **Couverture** : 46 tests, environ 91 % du code de `src/` (minimum exigé : 70 %), dont l'API (envoi de vidéo, file d'analyses, résultats, fichiers, lecture partielle de la vidéo).
- **Ce que testent les tests** : comptage (sens, délai, segment, centre sur la ligne, plusieurs lignes), vitesse (estimation, arrêt, perspective, valeurs aberrantes), vote de classe, congestion, floutage, carte de chaleur, base de données et migration, export, rapport Excel.
- **Test du pipeline complet** : il utilise un détecteur simulé, donc il ne demande ni le modèle YOLO ni de GPU. Il vérifie le pipeline de bout en bout, l'arrêt sur demande et les fichiers produits.
- **CI GitHub Actions** : Python 3.13, PyTorch CPU, ruff puis pytest.
- **Évaluation contre un comptage manuel** : `python scripts/evaluate.py --truth docs/verite_terrain_autoroute.json --input <autoroute.mp4>` lance les deux méthodes et apparie chaque passage détecté à un passage réel (même sens, ± 0,6 s, ± 90 px). Résultat dans `docs/evaluation.json` : 35/35 sans erreur pour YOLOv8m, 39 comptés (4 doubles comptages) pour la méthode classique.

---

## 9. Limites connues

- **Vitesses** : estimées par la taille des véhicules, sans vérification sur une vérité terrain. Comptez environ 25 % d'erreur, plus pour les camions, dont la longueur varie beaucoup.
- **Précision du comptage** : le critère du cahier des charges (≤ 5 % d'écart avec un comptage manuel) n'a pas encore été mesuré. Il faut compter à la main sur une vidéo de validation.
- **Congestion** : seuils empiriques, à ajuster selon les scènes. Un objet immobile détecté comme véhicule (kiosque, voiture garée) compte dans la densité : excluez-le avec la zone analysée.
- **Floutage des plaques** : zone supposée, pas détectée (voir section 4).
- **Éditeur** : les lignes et les zones se dessinent à la souris (ou au doigt) ; au clavier, on peut les renommer, inverser, supprimer, mais pas les tracer.
- **Trajets origine-destination** : un véhicule qui change d'identifiant entre deux lignes (masqué par un bus, par exemple) n'a pas de trajet connu ; la matrice sous-estime donc les trajets.
- **Vidéo annotée** : codec mp4v, pas toujours lisible directement dans un navigateur.
- **Image GPU** : `requirements-gpu.txt` et le service `omniroute-gpu` n'ont pas été testés sur une machine équipée d'une carte NVIDIA.

---

## 10. Problèmes rencontrés et solutions

| Problème | Solution |
|---|---|
| `torch==2.3.1` et `numpy==1.26.4` ne s'installent pas sous Python 3.13 | `torch==2.6.0`, `numpy==2.1.3` (CUDA 12.4 pour la variante GPU) |
| PyYAML n'enregistre pas les tuples et chemins | conversion en listes et chaînes avant l'écriture (`_tuples_to_lists`) |
| supervision 0.25 a renommé les paramètres de ByteTrack | `track_activation_threshold`, `lost_track_buffer`, etc. |
| Export OpenVINO impossible (`openvino.runtime` retiré en 2026) | `openvino==2025.4.1`, mais sans gain mesuré : abandonné |
| Vitesses aberrantes (7 ou 530 km/h) | lissage sur 15 images, bornes 5 à 160 km/h |
| Bus classés « voiture » | modèle `m` au lieu de `n`, puis vote de classe pondéré sur 30 images |
| FPS mal lu, `tracker.update` mal appelé, heures en base à 30 FPS fixes | corrigés (Phase 0 du plan) |
| Un passage pile sur la ligne n'était jamais compté | côté précédent conservé |
| Flèches « → » affichées « ??? » sur la vidéo | OpenCV ne dessine que l'ASCII : flèche dessinée et textes sans accents |
| Interface Streamlit limitée (pas de dessin sur l'image, rechargement complet à chaque clic) | interface React dédiée, servie par une API FastAPI |
| Vidéo annotée illisible dans le navigateur (codec mp4v d'OpenCV) | réencodage H.264 avec le ffmpeg fourni par `imageio-ffmpeg` |

Le détail des évolutions est dans `PLAN_AMELIORATION.md`.
