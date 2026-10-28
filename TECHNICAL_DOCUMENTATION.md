# Documentation Technique - Omniroute (Vehicle Counting & Tracking)

Cette documentation est destinée aux développeurs et collaborateurs rejoignant le projet. Elle récapitule l'architecture, les choix technologiques, les fonctionnalités implémentées (à travers les 5 phases de développement) et les problèmes techniques rencontrés avec leurs solutions.

---

## 1. Vue d'ensemble du Projet

**Omniroute** est un système de vision par ordinateur conçu pour l'analyse de trafic routier en temps réel à partir de flux vidéo. 
Ses fonctionnalités principales sont :
- **Détection IA** : Identification et classification des véhicules (voitures, motos, bus, camions).
- **Suivi (Tracking)** : Attribution d'identifiants uniques et stables aux véhicules d'une frame à l'autre.
- **Comptage par ligne virtuelle** : Comptage des franchissements selon deux directions (`IN` / `OUT`) avec gestion de cooldown.
- **Analyse de vitesse** : Estimation de la vitesse instantanée et lissée des véhicules (en km/h) basée sur un étalonnage pixels/mètres.
- **Persistence des données** : Enregistrement de tous les événements de trafic dans une base de données SQLite locale.
- **Dashboard analytique** : Interface Web interactive (Streamlit) avec visualisations graphiques (Plotly) et export de rapports (CSV, JSON, Vidéo annotée).
- **Zone d'Intérêt (ROI)** : Filtrage spatial par polygone pour ignorer le bruit hors de la chaussée.

---

## 2. Stack Technologique

| Composant | Technologie / Bibliothèque | Rôle |
| :--- | :--- | :--- |
| **Langage** | Python 3.13 | Langage principal du projet. |
| **Détection d'objets** | Ultralytics YOLOv8 (`yolov8m.pt`) | Modèle de Deep Learning pré-entraîné sur COCO (classes véhicules). |
| **Multi-Object Tracking** | Supervision (`ByteTrack`) | Algorithme de suivi d'objets robustes avec réassociation. |
| **Traitement Vidéo & Image** | OpenCV (`cv2`) | Lecture, écriture, manipulation et annotation des frames vidéo. |
| **Interface Web** | Streamlit | Dashboard interactif pour le paramétrage, le traitement et la BI. |
| **Base de Données** | SQLite3 | Stockage persistant des événements de trafic et métriques. |
| **Visualisation de données** | Plotly / Pandas | Génération de graphiques dynamiques pour l'analyse statistique. |
| **Validation & Config** | Pydantic v2 & PyYAML | Validation stricte des configurations et sérialisation des paramètres. |

---

## 3. Architecture du Code Source (`src/`)

```text
Omniroute/
├── configs/
│   └── default.yaml          # Fichier de configuration global (modèle, ligne, ROI, calibration)
├── data/
│   ├── input/                # Vidéos sources
│   ├── output/               # Vidéos annotées, CSV et JSON exportés
│   └── omniroute.db          # Base de données SQLite des événements
├── src/
│   ├── analysis/
│   │   └── speed_calculator.py # Calcul et lissage des vitesses en km/h
│   ├── counting/
│   │   └── line_counter.py   # Logique de franchissement (produit vectoriel 2D)
│   ├── db/
│   │   └── database.py       # Gestionnaire SQLite (insertion et requêtes)
│   ├── detection/
│   │   └── yolo_detector.py  # Wrapper YOLOv8 pour la détection filtrée
│   ├── io/
│   │   └── exporter.py       # Export vidéo (VideoWriter), CSV et JSON
│   ├── tracking/
│   │   └── byte_tracker.py   # Wrapper Supervision ByteTrack
│   └── visualization/
│       └── annotator.py      # Dessin des boîtes, labels, vitesses, trajectoires et HUD
├── app.py                    # Interface Streamlit principale (2 onglets : Traitement & Stats)
├── ROADMAP_IMPROVEMENTS.md   # Planification des phases d'évolution
└── requirements.txt          # Dépendances figées du projet
```

---

## 4. Résumé des Phases Réalisées

1. **Phase 1 : Performance & Optimisation**
   - Choix du modèle `yolov8m.pt` (meilleure distinction voitures/bus/motos comparé au modèle `n`).
   - Optimisation de la résolution d'entrée (`resize_width: 960`) pour garantir un bon compromis FPS/précision sur processeur (CPU).
2. **Phase 2 : Analyse Avancée du Trafic (Vitesse)**
   - Intégration d'un module d'étalonnage (`pixels_per_meter`).
   - Calcul de la vitesse basé sur la distance parcourue par le centroïde du véhicule rapportée au temps et aux FPS.
   - Lissage par moyenne mobile sur un historique de frames et filtrage par bornes réalistes (5 - 160 km/h) pour éliminer les aberrations dues au bruit de détection.
3. **Phase 3 : Architecture Robuste (SQLite)**
   - Création de la base `data/omniroute.db`.
   - Enregistrement immédiat de chaque franchissement avec son `session_id`, `track_id`, `classe`, `direction` et `vitesse`.
4. **Phase 4 : Data Visualization & Reporting**
   - Refonte de l'interface Streamlit en onglets.
   - Intégration de graphiques interactifs Plotly (histogramme par classe et boîte à moustaches des vitesses).
5. **Phase 5 : Zones d'Intérêt (ROI)**
   - Implémentation du filtrage par polygone via `supervision.PolygonZone` pour restreindre la détection à la route et ignorer le reste de la scène.

---

## 5. Problèmes Rencontrés et Solutions Apportées (Troubleshooting)

Durant le développement, plusieurs difficultés techniques ont été surmontées :

1. **Incompatibilités de versions Python 3.13 / Torch / NumPy** :
   - *Problème* : Erreurs de compilation lors de l'installation de `torch==2.3.1` et `numpy==1.26.4`.
   - *Solution* : Mise à jour des dépendances vers `torch==2.6.0` et `numpy==2.1.3` dans `requirements.txt`.
2. **Sérialisation PyYAML des types complexes** :
   - *Problème* : `PyYAML` levait des erreurs (`ConstructorError`) lors de la sauvegarde de types `Path` ou de `tuples` (coordonnées de la ligne).
   - *Solution* : Ajout d'une fonction récursive `_tuples_to_lists` dans `src/config.py` pour convertir proprement les objets avant écriture YAML.
3. **Évolution des APIs tierces (`supervision` et `ultralytics`)** :
   - *Problème* : Changements de noms de paramètres dans `ByteTrack` (`track_high_thresh` renommé en `track_activation_threshold`) et modification de l'export OpenVINO.
   - *Solution* : Adaptation des constructeurs aux nouvelles signatures des bibliothèques et repli stable sur le runtime PyTorch standard pour garantir la fiabilité sur CPU.
4. **Instabilité des vitesses calculées** :
   - *Problème* : Le bruit de détection induisait des vitesses aberrantes (ex: 7 km/h ou 530 km/h).
   - *Solution* : Implémentation d'un historique lissé sur plusieurs frames (`history_len`) et d'un filtre strict rejetant les valeurs en dehors de l'intervalle [5, 160] km/h.
