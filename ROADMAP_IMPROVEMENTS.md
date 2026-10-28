# Roadmap des Améliorations - Omniroute

Ce document répertorie la planification par phases pour faire évoluer le projet d'un prototype fonctionnel vers un système de niveau industriel.

---

## Phase 1 : Performance et Optimisation CPU (OpenVINO & Skip-Frames)
*   **Objectif** : Multiplier le nombre de FPS par 2 à 4 sur processeur standard (CPU).
*   **Tâches** :
    1. Exporter le modèle YOLOv8m au format **OpenVINO** (optimisation spécifique aux processeurs Intel/x86).
    2. Implémenter le **Frame Skipping intelligent** (traiter 1 frame sur 2 ou 3 pour la détection lourde, interpolation par ByteTrack pour les frames intermédiaires).
    3. Benchmarker et valider le gain de FPS dans `configs/default.yaml`.
*   **Livrable** : Pipeline optimisé tournant à >15 FPS sur CPU.

---

## Phase 2 : Analyse Avancée du Trafic (Vitesse & Congestion)
*   **Objectif** : Extraire des métriques de trafic à forte valeur ajoutée.
*   **Tâches** :
    1. Calibrer la distance en pixels par rapport au monde réel (étalonnage de la ligne).
    2. Développer l'algorithme d'**estimation de vitesse instantanée** (en km/h) basé sur le déplacement du centroïde par rapport au temps/FPS.
    3. Calculer l'**indice de congestion** (taux d'occupation de la route en temps réel).
    4. Mettre à jour l'export CSV/JSON pour inclure la vitesse moyenne par véhicule et par classe.
*   **Livrable** : Module de calcul de vitesse et de densité intégré aux événements de franchissement.

---

## Phase 3 : Architecture Robuste & Stockage (Worker & Base de Données)
*   **Objectif** : Séparer le traitement lourd de l'interface utilisateur pour éviter les pertes de données.
*   **Tâches** :
    1. Mettre en place une base de données locale **SQLite** pour stocker l'historique des franchissements et des métriques.
    2. Découpler le script de traitement en un **Worker de fond** (indépendant de Streamlit).
    3. Refondre `app.py` pour qu'il agisse comme un simple **Dashboard de lecture** (requêtant la base de données en direct).
*   **Livrable** : Système résilient où le comptage continue même si le navigateur est fermé.

---

## Phase 4 : Data Visualization & Reporting Professionnel
*   **Objectif** : Offrir une interface d'analyse décisionnelle (BI).
*   **Tâches** :
    1. Intégrer des graphiques dynamiques dans Streamlit (via Plotly ou Altair) :
       - Histogramme du trafic par heure/minute.
       - Répartition par type de véhicule (camions, bus, voitures, motos).
       - Courbe d'évolution des vitesses.
    2. Développer un module de génération de **Rapport PDF** de synthèse de fin de session.
*   **Livrable** : Dashboard analytique complet et export de rapports professionnels.

---

## Phase 5 : Zones d'Intérêt (ROI) & Filtration Avancée
*   **Objectif** : Améliorer la précision en ignorant le bruit visuel.
*   **Tâches** :
    1. Implémenter la définition de **zones polygonales (ROI)** dans la configuration pour restreindre la détection uniquement à la chaussée.
    2. Filtrer les faux positifs basés sur des critères de taille géométrique (ex: éliminer les objets trop petits ou immobiles).
*   **Livrable** : Réduction drastique des faux positifs et comptage ultra-précis.
