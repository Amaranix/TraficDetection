# Vigie - comptage et analyse du trafic routier

Analyse une vidéo de circulation :
- détecte et suit les véhicules (voitures, motos, bus, camions) ;
- les compte sur une ou plusieurs lignes ;
- estime leur vitesse et la densité du trafic ;
- mesure les files d'attente aux feux et les trajets entre lignes (origine-destination) ;
- signale les excès de vitesse, les contresens et les bouchons, et retrouve chaque événement dans la vidéo.

Plusieurs vidéos peuvent être mises en file : elles sont analysées l'une après l'autre.

Les plaques et les piétons sont floutés dans tout ce qui est affiché ou exporté.

## Lancer

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
cd web && npm install && npm run build && cd ..
uvicorn src.api:app --port 8000
```

Puis ouvrez http://localhost:8000 :
1. Choisissez une vidéo.
2. Placez les lignes de comptage sur l'aperçu.
3. Lancez l'analyse.

Elle tourne en arrière-plan : vous pouvez fermer le navigateur sans l'arrêter.

Avec Docker :

```bash
docker compose -f docker/docker-compose.yml up
```

En ligne de commande :

```bash
python -m src.pipeline --input data/input/ma_video.mp4
```

## Documentation

- [DOCUMENTATION.md](DOCUMENTATION.md) : utilisation, architecture, algorithmes, performances mesurées, limites.
- [PLAN_AMELIORATION.md](PLAN_AMELIORATION.md) : le plan d'amélioration et ce qui a été fait.
- [CONTEXT.md](CONTEXT.md) : le cahier des charges initial.

## Tests

```bash
pip install -r requirements-dev.txt
ruff check src/ tests/ scripts/
pytest tests/unit/ --cov=src
cd web && npm run lint && npm run build
```

## Équipe

Projet réalisé en binôme :
- **Amaranix** ([@Amaranix](https://github.com/Amaranix))
- **Lamzouri Ishak** ([@inazuma2004](https://github.com/inazuma2004)) : fiabilité de l'API et du comptage, tests
