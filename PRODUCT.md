# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

React + Vite + TypeScript (choix de l'utilisateur), servi par une API FastAPI qui réutilise le moteur d'analyse Python existant (`src/`). Graphiques : Recharts.

## Users

Utilisateurs principaux confirmés : le jury et l'encadrant du projet de 5e année (EMSI, 5IIR AI/Data, groupe G3), qui évaluent la qualité technique et l'aboutissement du travail d'Amrani Ismail et Lamzouri Ishak. Ils découvrent l'outil pendant une soutenance (démonstration sur PC portable, souvent projetée) puis le testent eux-mêmes.

L'outil doit aussi tenir debout comme un vrai outil de travail pour des analystes trafic (bureaux d'études, gestionnaires de voirie) qui analysent des vidéos de circulation. Usage confirmé : « les deux », démo et outil réel.

## Product Purpose

Transformer une vidéo de circulation filmée par une caméra fixe en données de trafic exploitables, sans matériel ni mesure sur le terrain : comptage par ligne, par sens et par type de véhicule, vitesse estimée, congestion, files d'attente aux feux, trajets origine-destination, alertes. Succès : un utilisateur importe une vidéo quelconque, place ses lignes sur l'image, lance l'analyse et comprend les résultats sans aide.

## Positioning

Fonctionne sur n'importe quelle vidéo sans calibration (la vitesse est estimée par la taille connue des véhicules), sur un ordinateur portable sans GPU, et protège la vie privée par défaut (plaques et piétons floutés, aucune plaque lue).

## Operating Context

- L'analyse est lente (environ 2 images/s sur processeur) : elle tourne en arrière-plan dans une file, une vidéo à la fois ; l'utilisateur revient voir les résultats plus tard.
- Pendant une soutenance, l'interface est projetée : elle doit rester lisible de loin.
- Vidéos typiques : carrefours ou autoroutes filmés en hauteur, 30 s à quelques minutes, jusqu'à la 4K.

## Capabilities and Constraints

- Import de vidéos (MP4, AVI, MOV, MKV) ; réglage sur la première image : lignes de comptage (sens IN/OUT, sens autorisé), zone analysée, zones d'attente.
- File d'analyses, suivi en direct (image annotée, progression, temps restant), arrêt.
- Résultats : comptages par ligne/sens/type, passages dans le temps, densité et niveau de trafic (fluide, dense, bouché), vitesses estimées (affichées « ≈ »), matrice origine-destination entre lignes, files d'attente et temps d'attente par zone, alertes (vitesse, contresens, bouchon), recherche d'événements avec saut dans la vidéo annotée, carte des zones fréquentées, téléchargements (vidéo, CSV, JSON, Excel), comparaison de deux analyses.
- Types de véhicules : voiture, moto, bus, camion.
- Hors périmètre : caméras en direct, lecture des plaques.
- Interface entièrement en français.

## Brand Commitments

Nom de l'application : **Vigie** (choisi par Claude à la demande de l'utilisateur, qui lui a délégué ce choix). Aucun logo ni charte existants.

## Evidence on Hand

- Vidéo d'exemple : `data/input/sample.mp4` (carrefour de Shibuya, nuit, 4K, 60 images/s).
- Mesures réelles documentées dans `DOCUMENTATION.md` (performances, limites). Aucune mesure de précision du comptage sur vérité terrain : ne jamais afficher de taux de précision.

## Product Principles

1. Les chiffres d'abord : chaque écran répond à « combien, quand, à quelle vitesse, où ça bloque ».
2. Honnêteté des mesures : une estimation se présente comme une estimation.
3. Aucun réglage technique obligatoire : on règle en dessinant sur l'image, pas avec des nombres.
4. L'attente est normale : une analyse longue se laisse en arrière-plan sans inquiéter.

## Accessibility & Inclusion

Lisible projeté sur grand écran ; clair et sombre ; contrastes WCAG AA ; utilisable au clavier.
