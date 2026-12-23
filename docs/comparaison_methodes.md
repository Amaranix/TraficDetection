# Comparaison des deux méthodes de détection

Vidéo : `132849-754950619_medium.mp4`, 407 images (16.28 s), lignes : Ligne 1.

| Indicateur | Classique (MOG2, cahier des charges) | YOLOv8m + ByteTrack |
|---|---|---|
| Passages IN | 20 | 18 |
| Passages OUT | 15 | 14 |
| Total des passages | 35 | 32 |
| Par type | vehicule 35 | voiture 29, camion 3 |
| Vitesse de traitement | 24.1 images/s | 2.6 images/s |
| Durée de l'analyse | 17 s | 155 s |

Le comptage manuel de référence n'est pas inclus : comparer ces totaux à un comptage fait à la main
sur la même vidéo pour savoir laquelle des deux méthodes se trompe.
