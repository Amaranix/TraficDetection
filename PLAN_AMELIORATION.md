# Plan d'amélioration - Projet Track Véhicule

Ce plan part de l'état réel du code au 12/11/2026. Il est classé par ordre de priorité : on corrige d'abord ce qui fausse les résultats, ensuite on ajoute des fonctions, puis on travaille le design.

Légende effort : **S** = moins d'une demi-journée, **M** = 1 à 2 jours, **L** = 3 jours ou plus.

## État au 13/11/2026 : toutes les phases sont faites

| Phase | État | Écarts par rapport au plan |
|---|---|---|
| 0 | Faite | `use_column_width` gardé (non déprécié en 1.37.1) ; `token-context-bar-temp/` gardé en attendant votre accord |
| 1 | Faite | Vitesse automatique par la taille des véhicules ajoutée (vidéos toujours différentes) ; calibration au sol en option |
| 2 | Faite | OpenVINO testé (FP32 et INT8) : pas de gain sur ce processeur, donc écarté. Mesures dans `DOCUMENTATION.md` |
| 3 | Faite | Rapport Excel seulement (pas de PDF) ; floutage des plaques par zone supposée, sans détecteur de plaques |
| 4 | Faite | Thème Streamlit par défaut : une couleur de thème forcée bloquait le mode sombre |
| 5 | Faite | Image GPU écrite mais non testée (pas de carte NVIDIA ici) |

Le détail de ce qui a été fait est dans `DOCUMENTATION.md`.

## Suite (26/11/2026) : interface web et nouvelles fonctions

À la demande de l'équipe, Streamlit est abandonné au profit d'une interface web dédiée, **Vigie** (React, Vite, TypeScript), servie par une API FastAPI. Le design suit le skill `impeccable` : univers « tableau des départs à palettes » choisi sur la page de décision. Quatre fonctions ajoutées :

- **File d'analyses** : plusieurs vidéos à la suite, une seule analyse à la fois, lancement automatique.
- **Files d'attente aux feux** : zones dessinées sur l'image, véhicules arrêtés et temps d'attente.
- **Matrice origine-destination** : trajets entre lignes de comptage.
- **Recherche d'événements** : filtres sur les passages et les alertes, avec saut dans la vidéo annotée.

Les décisions « uniquement Streamlit » et « pas d'interface séparée » ci-dessous sont donc remplacées.

---

## Vue d'ensemble

| Phase | Thème | Pourquoi maintenant | Effort |
|---|---|---|---|
| 0 | Fiabiliser l'existant | Des bugs faussent les chiffres et la CI | S à M |
| 1 | Précision des mesures | Vitesse et classes encore peu fiables | M |
| 2 | Performance et traitement en arrière-plan | L'interface bloque pendant le traitement | M |
| 3 | Nouvelles fonctions | Valeur ajoutée pour l'utilisateur | M à L |
| 4 | Design de l'interface Streamlit | Rendu pro, lisible | M |
| 5 | Qualité et livraison | Tests, CI, doc unique | M |

---

## Phase 0 - Fiabiliser l'existant (à faire en premier)

Bugs trouvés en relisant le code :

| # | Problème | Où | Conséquence |
|---|---|---|---|
| 0.1 | Le calcul du FPS est faux : `cap.get(cap.get(...) > 0 and cv2.CAP_PROP_FPS or 30)` lit une autre propriété si le FPS vaut 0 | `app.py:70` | Vitesses et durée fausses sur certaines vidéos |
| 0.2 | `tracker.update(roi_detections, frame_idx)` passe le numéro de frame là où la fonction attend `frame_shape` (hauteur, largeur) | `app.py:127`, `src/tracking/byte_tracker.py:68` | Ça marche par chance, à corriger |
| 0.3 | `LineCounter` vide `state.events` à chaque frame, mais l'export compte encore `len(state.events)` | `src/io/exporter.py:131`, `scripts/run_pipeline.py:108` | Le JSON indique un nombre d'événements faux, et le script CLI n'écrit plus le CSV correctement |
| 0.4 | Le timestamp en base est calculé avec 30 FPS en dur | `src/db/database.py:55` | Heures fausses pour les vidéos à 25 ou 60 FPS |
| 0.5 | `SpeedCalculator.cleanup()` n'est jamais appelé | `src/analysis/speed_calculator.py:53` | La mémoire grossit sur les longues vidéos |
| 0.6 | `app.py` n'utilise pas `resize_width` (le `VideoReader` existe déjà et sert dans `run_pipeline.py`) | `app.py:67` | Traitement plus lent que nécessaire |
| 0.7 | `tests/unit/` est vide, donc pytest ne trouve aucun test et la CI échoue | `.github/workflows/ci.yml` | CI toujours rouge |
| 0.8 | Le paquet protobuf 7 est installé alors que Streamlit 1.37 exige une version inférieure à 6 | environnement | Risque de plantage de Streamlit |
| 0.9 | `use_column_width` est déprécié dans Streamlit | `app.py:144` | Avertissements, puis panne à une future mise à jour |
| 0.10 | Fichiers parasites : `=5.24.0` (vide), `cyber_interface.html`, `export_openvino.py` (piste abandonnée), dossier `token-context-bar-temp/` (sans rapport avec le projet), trois documentations qui se recouvrent | racine | Dépôt confus pour le collègue |

**Livrable :** les chiffres affichés, la base de données, le CSV et le JSON sont cohérents entre eux, et la CI passe au vert.

**Statut (13/11/2026) : fait**, sauf trois points.
- **0.9 annulé** : `use_column_width` n'est pas déprécié dans Streamlit 1.37.1, la version fixée. Il ne faudra le changer qu'en cas de mise à jour de Streamlit.
- **`token-context-bar-temp/` gardé** : il est sans rapport avec le projet, mais il ne vient pas de nous. À supprimer seulement si vous êtes d'accord.
- **Fusion des documentations** : laissée à la Phase 5.

Corrigé en plus : `scripts/run_pipeline.py` plantait déjà au démarrage, car `LineCounter.line_pixels` n'existait plus.

---

## Phase 1 - Précision des mesures

1. **Classe stable par véhicule (S)** : garder pour chaque `track_id` la classe la plus souvent détectée (vote majoritaire). Cela évite qu'un bus devienne une voiture pendant quelques images, problème déjà constaté.
2. **Calibration en perspective (M)** : remplacer le simple `pixels_per_meter` par une homographie. On définit 4 points au sol de la vidéo et leurs dimensions réelles, puis on calcule la transformation avec OpenCV, déjà installé (`ViewTransformer` n'existe que dans les exemples de supervision, pas dans la bibliothèque). C'est le plus gros gain pour la précision des vitesses, car une voiture loin de la caméra parcourt moins de pixels pour la même distance.
3. **Vitesse au moment du passage (S)** : aujourd'hui la vitesse vaut 0 en base si le véhicule a moins de 5 frames d'historique. Il faut enregistrer la dernière vitesse valide du véhicule.
4. **Filtrer les objets parasites (S)** : ignorer les boîtes trop petites ou les véhicules immobiles. C'est la tâche restante de l'ancienne roadmap.
5. **Plusieurs lignes et zones (M)** : compter voie par voie, une ligne par voie dans `configs/default.yaml`.

**Livrable :** des vitesses crédibles, au maximum 10 % d'écart avec une mesure de référence, et une classe stable par véhicule.

**Statut (13/11/2026) : points 1 à 3 faits.**
- **Point 1, classe stable** : un vote majoritaire simple aggravait les erreurs. Sur `sample.mp4`, un bus avait récupéré l'identifiant d'une voiture suivie depuis longtemps et restait classé « voiture ». Le vote retenu est pondéré par surface × confiance et ne porte que sur les 30 dernières images.
- **Point 2, perspective** : prêt dans le code et dans `configs/default.yaml` (`ground_points`, `ground_width_m`, `ground_length_m`), mais pas encore activé. Il faut mesurer un rectangle réel au sol sur votre vidéo, puis vérifier son placement avec `python scripts/find_line.py`.
- **Point 3, vitesse au passage** : le pipeline garde la dernière vitesse valide du véhicule. Si aucune vitesse fiable n'a été mesurée, la base enregistre NULL et le CSV une case vide, au lieu de 0 qui faussait les moyennes.

---

## Phase 2 - Performance et traitement en arrière-plan

1. **Traitement en arrière-plan (M)** : lancer le pipeline dans un processus séparé qui écrit dans SQLite. Streamlit ne fait que lire et rafraîchir. Aujourd'hui, toucher un bouton pendant le traitement relance le script et coupe tout. C'est la tâche non faite de l'ancienne roadmap.
2. **OpenVINO, deuxième essai (M)** : l'échec venait d'Ultralytics 8.3.44, qui appelle `openvino.runtime`, retiré dans les versions récentes. Il faut monter Ultralytics sur une branche à part, refaire l'export, puis mesurer.
3. **Mesurer avant d'optimiser (S)** : le saut de frames avait rendu l'application plus lente, et on ne l'a vu qu'à l'usage. Chaque optimisation doit être comparée avec `scripts/run_pipeline.py`, qui affiche le FPS moyen, avant et après.

**Livrable :** une interface qui ne bloque plus, et un gain de FPS mesuré et noté dans le README.

---

## Phase 3 - Nouvelles fonctions

Classées de la plus utile à la plus optionnelle :

1. **Graphiques dans le temps (S)** : véhicules par minute, IN contre OUT, vitesse moyenne par classe. Les données sont déjà en base.
2. **Historique des sessions (S)** : choisir une ancienne session dans l'onglet Statistiques et comparer deux sessions.
3. **Indice de congestion (M)** : nombre de véhicules dans la zone d'intérêt et vitesse moyenne, pour obtenir un état fluide, dense ou bouché. C'est la tâche non faite de l'ancienne Phase 2.
4. **Carte de chaleur des trajectoires (S)** : `HeatMapAnnotator` existe déjà dans supervision.
5. **Alertes (M)** : excès de vitesse au-delà d'un seuil, véhicule à contresens, congestion.
6. **Floutage des plaques (M)** : voir la partie « Plaques d'immatriculation » ci-dessous.
7. **Rapport Excel ou PDF (M)** : l'Excel est simple avec pandas, mais il faut ajouter `openpyxl`. Le PDF est plus lourd. C'est la tâche non faite de l'ancienne Phase 4.

Hors périmètre : les caméras en direct. On ne traite que des fichiers vidéo.

### Plaques d'immatriculation

Recommandation : **on ne lit jamais les plaques et on les floute dans tout ce qui est affiché ou exporté**. Le comptage n'en a pas besoin, et ne pas collecter une donnée personnelle reste la solution la plus simple pour le RGPD.

- **Ce qui est déjà conforme** : la base de données et les fichiers CSV et JSON ne contiennent aucune image, donc aucune plaque.
- **À flouter** : l'aperçu dans l'interface et la vidéo exportée.
- **Méthode recommandée** : un petit modèle YOLO de détection de plaques, puis un flou sur chaque plaque détectée (`BlurAnnotator` de supervision). Avant d'utiliser le modèle, vérifier sa licence.
- **Solution de secours, en attendant le modèle** : flouter le tiers bas de chaque boîte de véhicule. Moins précis, mais rien à installer.
- **Piétons** : leurs visages sont aussi des données personnelles. Le modèle actuel détecte déjà les personnes (classe COCO 0), donc on peut les flouter avec la même méthode, sans les compter.

**Livrable :** un dashboard qui répond à « combien, quand, à quelle vitesse, où ça bloque ».

---

## Phase 4 - Design de l'interface

Leçon du premier essai : le CSS ajouté à la main dans Streamlit avait rendu du texte blanc illisible. On évite donc les hacks CSS.

**Choix retenu : étape A.** L'équipe code en Python, l'application Streamlit existe déjà, et il n'y aura qu'une application à maintenir. Les choix visuels (palette, typographie, hiérarchie des informations) suivront les principes du skill `frontend-design`, appliqués au thème natif.

**Étape A - Streamlit propre (M)**
- Thème natif via `.streamlit/config.toml` : couleurs, police, mode sombre. Pas de CSS injecté.
- Corriger les libellés « IN → » et « ← OUT » dessinés sur la vidéo : OpenCV ne sait pas tracer les flèches, qui s'affichent en « ??? ».
- Mise en page : une rangée de tuiles d'indicateurs (IN, OUT, vitesse moyenne, congestion), la vidéo au centre, les graphiques en dessous.
- Réglage de la ligne et de la zone d'intérêt depuis l'interface, sur la première image de la vidéo, au lieu d'éditer le YAML à la main.
- Vérifier la lisibilité en mode clair et en mode sombre.

Hors périmètre : une interface séparée de Streamlit. On reste uniquement sur Streamlit.

**Livrable :** une interface claire, lisible dans les deux thèmes, et utilisable sans toucher au YAML.

---

## Phase 5 - Qualité et livraison

1. **Tests unitaires (M)** sur la logique pure, sans le modèle : `LineCounter` (franchissement, sens, délai entre deux comptages), `SpeedCalculator`, `Config` et `DatabaseManager`.
2. **CI au vert** : ruff, pytest et la même version de Python en local et en CI (aujourd'hui 3.13 en local et 3.11 en CI).
3. **Une seule documentation** : fusionner `TECHNICAL_DOCUMENTATION.md`, `DOCUMENTATION_COMPLETE.md` et `CONTEXT.md`, puis mettre le README à jour.
4. **Docker vérifié (S)** : l'image se construit et l'application démarre.

---

## Décisions prises

- **Design** : uniquement Streamlit, avec son thème natif. Pas d'interface séparée.
- **Source vidéo** : fichiers uniquement. Les caméras en direct sont hors périmètre.
- **Plaques** : jamais lues, floutées dans l'affichage et dans la vidéo exportée. Les piétons sont floutés aussi.
- **Ancienne roadmap** : `ROADMAP_IMPROVEMENTS.md` est remplacé par ce plan, et supprimé.
- **Vitesse** : estimée automatiquement par la taille des véhicules, car les vidéos changent à chaque fois. La calibration au sol reste possible pour une vidéo précise.

## Ordre conseillé

1. Phase 0 : corriger les bugs.
2. Phase 1, points 1 à 3 : classe stable, perspective, vitesse au passage.
3. Phase 4, étape A : design.
4. Phase 2, point 1 : traitement en arrière-plan.
5. Phase 3, points 1 à 4 : graphiques, historique, congestion, carte de chaleur.
6. Floutage des plaques, en commençant par la solution de secours.
7. Phase 5 : qualité et livraison.

Le reste selon le temps.
