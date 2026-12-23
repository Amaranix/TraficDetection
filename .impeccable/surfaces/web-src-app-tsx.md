---
version: 1
slug: "web-src-app-tsx"
primary_target: "web/src/App.tsx"
related_targets: []
---

# Vigie : application web (Operate)

Scope : toute l'application web (web/) : Analyses (file, en cours, historique), Nouvelle analyse (vidéo + éditeur de lignes et zones), Analyse (en direct puis résultats : synthèse, trajets OD, files d'attente, événements avec vidéo, fichiers), Comparer.
Mode : operate. Audience : jury et encadrant en soutenance (projeté), puis analystes trafic. Tâche : régler, lancer, attendre, lire les chiffres.
Constraints : français, clair et sombre, WCAG AA, clavier, contrôles web standard ; analyses lentes (file, une à la fois) ; vitesses présentées comme estimations « ≈ ».

## Direction contract

THESIS : Vigie se lit comme le tableau des départs d'une grande gare : chaque analyse est un départ numéroté, chaque compteur une rangée de palettes. Refuse le tableau de bord SaaS à cartes blanches et chiffres néon.

OWN-WORLD : hall clair en acier (#ECEDEF, cadres #2A2D31) où sont accrochés des tableaux noir mat (#0B0B0D) ; lettres blanches #F2F2F2 en cases fixes, ambre #FFB000 pour en file / en cours / attention, rouge #F04444 pour erreur, vert signal #3DBE6E pour fluide. Oswald condensé capitales pour le tableau, Barlow pour le texte courant. Mode sombre : hall #15171A, tableaux identiques.

STORY : on comprend d'un regard ce qui tourne, ce qui attend et ce qui est fini ; on lance une analyse en dessinant sur l'image ; on lit des chiffres qui basculent, puis des résultats qu'on peut fouiller jusqu'à l'instant précis de la vidéo.

FIRST VIEWPORT : barre du haut (VIGIE, Analyses, Nouvelle analyse, Comparer, bouton ambre « Nouvelle analyse ») sur filet acier ; analyse en cours en grand : image annotée à gauche (60 %), à droite tableau noir des compteurs IN/OUT par ligne en palettes géantes, progression et temps restant ; dessous, le tableau des départs : N°, vidéo, statut, durée, début.

FORM : challenger signals-instruments-split-flap-concourse retenu par l'utilisateur ; seed:b5dffcdc0d6ad832. Signature : chiffres et statuts en cases de palettes qui basculent caractère par caractère quand la valeur change (réduit à un fondu si prefers-reduced-motion).

FINISH : unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
