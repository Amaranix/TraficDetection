Documentation Technique Complète : Omniroute (Vehicle Counting & Tracking)

Date : 28 Octobre 2026
Version : 1.0.0
Auteurs : Équipe Développement

---

Table des Matières

1. Introduction
2. Architecture Système
3. Analyse Détaillée des Modules
4. Couche Persistance et Base de Données
5. Calibration et Paramétrage Mathématique
6. Journal Technique : Résolution des Problèmes Critiques
7. Guide de Maintenance et Roadmap

---

<a name="1-introduction"></a>
1. Introduction

Omniroute est une solution de Vision par Ordinateur dédiée à la surveillance du trafic urbain. Contrairement aux compteurs manuels ou aux boucles inductives au sol, le système repose sur l'analyse vidéo en temps réel. Cette documentation technique vise à fournir une compréhension approfondie des mécanismes de traitement, de la logique de comptage et de l'architecture logicielle pour tout développeur rejoignant le projet.

---

<a name="2-architecture-système"></a>
2. Architecture Système

2.1 Diagramme de Flux (Data Flow)

Le flux de données suit un modèle pipeline séquentiel, conçu pour maximiser l'efficacité sur CPU.

[Flux Vidéo] -> [Redimensionnement] -> [Inférence YOLOv8] -> [Tracking (ByteTrack)]
                                                                    |
                                                                    v
[Exporter CSV/JSON] <- [Enregistrement SQLite] <- [LineCounter] <- [Calcul Vitesse]
                                                        |
                                            [Annotation Visuelle (Annotator)]

2.2 Analyse des Composants

- Le Pipeline (app.py) : Orchestrateur central. Il gère la boucle de lecture OpenCV, l'instanciation des objets et la gestion de la base de données SQLite.
- La Détection (YOLODetector) : Enveloppe (wrapper) autour de la bibliothèque Ultralytics. Elle gère le filtrage des classes (COCO IDs 2, 3, 5, 7) et le seuil de confiance.
- Le Traitement (LineCounter) : Moteur de comptage basé sur la géométrie. Il ne détecte pas l'objet, mais sa position relative par rapport à un segment orienté.

---

<a name="3-analyse-détaillée-des-modules"></a>
3. Analyse Détaillée des Modules

3.1 Logique de Comptage par Produit Vectoriel

La méthode utilisée pour détecter le passage d'un véhicule est basée sur le produit vectoriel 2D entre deux vecteurs :
1. Le vecteur de la ligne $L = (P2 - P1)$
2. Le vecteur entre le point de départ de la ligne et le centroïde du véhicule $V = (C - P1)$

Le signe de la composante $z$ du produit vectoriel 2D ($V_x \cdot L_y - V_y \cdot L_x$) indique le côté de la ligne.
- Lorsque le signe change entre la frame $N$ et $N+1$, un franchissement a eu lieu.
- Le système utilise un cooldown_frames pour empêcher un véhicule de déclencher deux comptages s'il "hésite" sur la ligne.

3.2 Calcul de Vitesse (SpeedCalculator)

La vitesse est calculée à partir du déplacement du centroïde du véhicule. Pour éviter le bruit de détection :
- Lissage : Les positions des centroïdes sont stockées dans un deque (queue double) de longueur fixe.
- Moyennage : La vitesse est calculée sur la base de la distance parcourue entre la position initiale et finale dans le buffer.
- Filtrage : Les valeurs en dehors de [5 km/h, 160 km/h] sont rejetées comme erreurs de mesure (aberrations).

---

<a name="4-couche-persistance-et-base-de-données"></a>
4. Couche Persistance et Base de Données

Le système utilise SQLite pour la persistance des données. Cela permet de séparer le traitement lourd (vidéo) de l'analyse statistique.

Schéma de la table crossings

┌────────────┬─────────┬────────────────────────────────────────────────┐
│   Champ    │  Type   │                      Rôle                      │
├────────────┼─────────┼────────────────────────────────────────────────┤
│ id         │ INTEGER │ Clé primaire auto-incrémentée                  │
├────────────┼─────────┼────────────────────────────────────────────────┤
│ session_id │ TEXT    │ Identifiant unique de la session de traitement │
├────────────┼─────────┼────────────────────────────────────────────────┤
│ frame_id   │ INTEGER │ Numéro de frame du franchissement              │
├────────────┼─────────┼────────────────────────────────────────────────┤
│ track_id   │ INTEGER │ ID suivi par ByteTrack                         │
├────────────┼─────────┼────────────────────────────────────────────────┤
│ class_name │ TEXT    │ Type de véhicule                               │
├────────────┼─────────┼────────────────────────────────────────────────┤
│ direction  │ TEXT    │ "IN" ou "OUT"                                  │
├────────────┼─────────┼────────────────────────────────────────────────┤
│ speed_kmh  │ REAL    │ Vitesse mesurée au passage                     │
└────────────┴─────────┴────────────────────────────────────────────────┘

---

<a name="5-calibration-et-paramétrage-mathématique"></a>
5. Calibration et Paramétrage Mathématique

La précision du système dépend crucialement de deux facteurs configurables dans configs/default.yaml :

5.1 Facteur pixels_per_meter

Ce facteur est le lien entre le monde réel et l'image vidéo.
- Calcul : Pixels par mètre = (distance_en_pixels_sur_la_chaussée) / (distance_en_metres_réels).
- Si cette valeur est fausse, la vitesse affichée sera erronée.

5.2 Zone d'Intérêt (ROI)

Le polygone de détection roi.points permet de restreindre l'inférence. Le modèle YOLO ne traite que les régions situées à l'intérieur de ce polygone, ce qui améliore la précision en éliminant les faux positifs hors chaussée.

---

<a name="6-journal-technique"></a>
6. Journal Technique : Résolution des Problèmes Critiques

6.1 Conflits de bibliothèques (Python/Torch/NumPy)

- Problème : Les versions par défaut de torch et numpy lors de l'installation initiale créaient des conflits de versions binaires.
- Solution : Épinglage des versions dans requirements.txt (torch==2.6.0, numpy==2.1.3) après validation de compatibilité.

6.2 Incompatibilité d'export OpenVINO

- Problème : ultralytics utilisait une API OpenVINO obsolète (openvino.runtime), incompatible avec la version 2026.x.
- Solution : Mise en place d'un script d'exportation manuel utilisant ov.convert_model et ov.save_model de l'API moderne, contournant ainsi le pipeline automatique défaillant.

6.3 Instabilité des mesures de vitesse

- Problème : Des valeurs de vitesse dépassant 500 km/h étaient générées à cause du bruit de détection de YOLO.
- Solution : Implémentation d'un algorithme de moyennage mobile sur 15 frames et bornage physique [5-160 km/h].

---

<a name="7-guide-de-maintenance"></a>
7. Guide de Maintenance et Roadmap

Comment ajouter une classe ?

1. Mettre à jour COCO_VEHICLE_CLASSES dans src/detection/yolo_detector.py.
2. Mettre à jour la liste classes dans configs/default.yaml avec l'ID correspondant (ex: 5 pour les bus).

Roadmap pour le collègue

- Améliorations futures : Intégration de modèles plus légers pour du temps réel sans saut de frame (saut de frame = perte de précision).
- Industrialisation : Migration de SQLite vers PostgreSQL si le système doit gérer des centaines de caméras simultanées.

---
[FIN DU CONTENU]