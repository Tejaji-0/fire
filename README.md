# Wildfire Prediction Using Hyperspectral Imagery

Multimodal wildfire prediction system combining hyperspectral satellite imagery (EMIT, AVIRIS, PRISMA) with environmental, meteorological, and geographical data.

## Overview

This project implements a complete research pipeline for predicting wildfire occurrence using:
- Hyperspectral imagery from NASA EMIT, AVIRIS, and PRISMA
- Harmonized Landsat-Sentinel (HLS) multispectral data
- Weather and fire-danger indices
- Terrain and vegetation data
- Historical wildfire records

## Running the project

The demo has two parts: a **FastAPI model server** (`api/`) and a **React + Vite web app** (`web/`). The trained models (`artifacts/multimodal_demo_v1/`) and the processed data (`data/processed/`) are already in the repo, so you can run the demo without downloading or training anything.

### Prerequisites

- Python 3.10+ (developed on 3.13)
- Node.js 18+ and npm
- An internet connection for the live global forecast (it fetches FIRMS fire detections and weather data)

### 1. Install the Python dependencies

From the repo root:

```bash
python -m venv .venv
# Windows:      .venv\Scriptsctivate
# macOS/Linux:  source .venv/bin/activate

pip install -r requirements.txt
pip install fastapi "uvicorn[standard]"
```

> Use the same scikit-learn major/minor version that saved the `.joblib` models (1.9). Other versions may warn or fail to load the models.

### 2. Start the API server (port 8000)

From the repo root:

```bash
python src/run.py
# or, with auto-reload:
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

To check that it is running, open http://127.0.0.1:8000/api/health. The interactive API docs are at http://127.0.0.1:8000/docs.

Main endpoints:

| Endpoint | Description |
|---|---|
| `GET /api/health` | Model status and headline metrics |
| `GET /api/model/info` | Feature list and model metadata |
| `POST /api/predict` | Score an arbitrary feature dict |
| `POST /api/whatif` | Re-score a 2023 replay cell with weather/fuel deltas |
| `GET /api/live/status`, `GET /api/live/data`, `POST /api/live/refresh` | Global live forecast (built in the background on startup) |
| `GET /api/live/weather?lat=..&lon=..` | Current conditions at a point |

### 3. Start the web app (port 3000)

In a second terminal:

```bash
cd web
npm install
npm run dev
```

The app opens at http://localhost:3000. Vite forwards `/api/*` requests to the API server on port 8000, so keep the server running. The 2023 US replay works without the API; the what-if panel and the global live view need it.

Production build:

```bash
cd web
npm run build      # outputs to web/dist
npm run preview    # serves the build on port 3000, still proxying /api
```

### 4. (Optional) Retrain the model

```bash
python src/train.py
```

This runs 4-fold temporal cross-validation over 2018–2023 on `data/processed/` and writes the models and metrics to `artifacts/multimodal_demo_v1/` (expected pooled out-of-fold AP ≈ 0.623, P@85%R ≈ 73.3%).

### 5. Run the tests

```bash
pytest tests/ -v
```

## Configuration

1. Copy `.env.example` to `.env` and fill in credentials:
```bash
cp .env.example .env
```

2. Required credentials:
- **NASA Earthdata**: For EMIT, MODIS, FIRMS (https://urs.earthdata.nasa.gov/)
- **Google Earth Engine**: For HLS (https://earthengine.google.com/)
- **OpenTopography**: For SRTM terrain (https://portal.opentopography.org/)

## Data Requirements

This pipeline uses existing processed data in `/data`:
- Weather: NASA POWER
- Fire danger: gridMET
- Terrain: SRTM
- Roads: TIGER
- Fires: FPA-FOD
- Vegetation: MODIS
- Hyperspectral: EMIT, HLS (where available)

Do not modify `/data` or `/paper` during pipeline execution.

## Project Structure

```
wildfire-prediction/
├── configs/          # Configuration files
├── data/
│   ├── raw/         # Downloaded data (immutable)
│   ├── intermediate/ # Temporary processing
│   └── processed/   # Analysis-ready datasets
├── src/
│   └── wildfire_prediction/
│       ├── acquisition/    # Data downloaders
│       ├── preprocessing/ # Data cleaning
│       ├── hyperspectral/ # Spectral processing
│       ├── features/      # Feature engineering
│       ├── dataset/       # Dataset construction
│       ├── models/        # ML models
│       ├── evaluation/    # Metrics
│       ├── visualization/ # Plotting
│       └── utils/         # Utilities
├── scripts/         # Pipeline scripts 01-13
├── tests/          # Unit tests
├── outputs/        # Results
└── logs/          # Execution logs
```

## Citation

Wilkins et al. 2024 - "Decadal research risk at wildfire onset reveals question-driven preadaptation as the most promising opportunity from AI"

## License

MIT
