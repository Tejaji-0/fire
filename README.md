# Wildfire Prediction Using Hyperspectral Imagery

Multimodal wildfire prediction system combining hyperspectral satellite imagery (EMIT, AVIRIS, PRISMA) with environmental, meteorological, and geographical data.

## Overview

This project implements a complete research pipeline for predicting wildfire occurrence using:
- Hyperspectral imagery from NASA EMIT, AVIRIS, and PRISMA
- Harmonized Landsat-Sentinel (HLS) multispectral data
- Weather and fire-danger indices
- Terrain and vegetation data
- Historical wildfire records

## Installation

```bash
# Clone repository
git clone <repository-url>
cd wildfire-prediction

# Create environment
conda create -n wildfire python=3.10
conda activate wildfire

# Install dependencies
pip install -r requirements.txt
pip install -e .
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

## Usage

### Full Pipeline
```bash
python -m wildfire_prediction.scripts.01_download_data
python -m wildfire_prediction.scripts.02_preprocess_data
python -m wildfire_prediction.scripts.04_generate_features
python -m wildfire_prediction.scripts.05_build_dataset
python -m wildfire_prediction.scripts.07_train_models
python -m wildfire_prediction.scripts.10_evaluate
python -m wildfire_prediction.scripts.12_generate_figures
```

### Or use entry points:
```bash
wildfire-download
wildfire-preprocess
wildfire-features
wildfire-train
```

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

## Testing

```bash
pytest tests/ -v
```

## Citation

Wilkins et al. 2024 - "Decadal research risk at wildfire onset reveals question-driven preadaptation as the most promising opportunity from AI"

## License

MIT
