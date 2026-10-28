# Omniroute - Vehicle Counting and Tracking

Système de vision par ordinateur pour la détection, le suivi et le comptage de véhicules sur flux vidéo.

## Fonctionnalités
- **Détection IA** : Modèle YOLOv8m (Medium) haute précision.
- **Tracking** : ByteTrack pour des IDs stables.
- **Comptage** : Franchissement de ligne virtuelle (IN/OUT par classe).
- **Interface** : Web (Streamlit) pour lancement, aperçu, et export.

## Installation
1. Environnement Python (3.10+) :
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

## Lancement
Pour lancer l'interface de démonstration :
```bash
streamlit run app.py
```

## Configuration
- `configs/default.yaml` : Ajuste ici la ligne de comptage (`start`/`end`), le seuil de confiance, et les classes.
- `models/` : Le modèle `yolov8m.pt` sera téléchargé automatiquement au premier lancement.
- `data/output/` : Retrouve ici tes vidéos annotées et les fichiers d'export (CSV/JSON).

## Docker (Optionnel)
```bash
docker compose up
```
