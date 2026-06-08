# EcoVision

Environmental Analytics Platform for vegetation detection, species identification, and ecological metric estimation.

[![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi)](https://fastapi.tiangolo.com)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.41-FF4B4B?logo=streamlit)](https://streamlit.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 📋 Table of Contents

- [Overview](#-overview)
- [Features](#-features)
- [Architecture](#-architecture)
- [Folder Structure](#-folder-structure)
- [Quick Start](#-quick-start)
- [Docker Setup](#-docker-setup)
- [Environment Variables](#-environment-variables)
- [API Documentation](#-api-documentation)
- [Running Tests](#-running-tests)
- [Screenshots](#-screenshots)
- [Future Improvements](#-future-improvements)

---

## 🌍 Overview

**EcoVision** ingests video files of natural environments and runs a multi-stage AI pipeline to:

1. Extract frames with OpenCV at a configurable sample rate
2. Detect and segment vegetation regions using the **Excess Green Index (ExG)**
3. Identify plant species via the **PlantNet REST API**
4. Estimate hourly **oxygen production** and annual **CO₂ absorption**
5. Generate a composite **environment health score** (0–100)
6. Produce a downloadable **PDF report**

All results are persisted to SQLite and exposed through a versioned REST API, with a live Streamlit dashboard for interactive exploration.

---

## ✨ Features

| Feature | Details |
|---------|---------|
| 🎬 Video ingestion | MP4, MOV, AVI — up to 500 MB |
| 🎞️ Frame extraction | Configurable FPS sampling, hard frame cap |
| 🌱 Vegetation detection | Excess Green Index with morphological clean-up |
| 🔬 Species identification | PlantNet v2 API, top-5 results with confidence |
| 💨 O₂ estimation | Vegetated area × empirical yield rate |
| 🌍 CO₂ estimation | Tree region count × annual absorption model |
| ⭐ Eco score | Weighted composite of 3 environmental signals |
| 📄 PDF reports | fpdf2-rendered reports, downloadable via API |
| 🗄️ Analysis history | Full CRUD — list, get, delete analyses |
| ⚡ Background processing | FastAPI `BackgroundTasks` — non-blocking runs |
| 🐳 Docker | Multi-stage Dockerfile + Docker Compose |
| 🧪 Test suite | pytest with ≥80% coverage target |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Streamlit Dashboard                       │
│  Upload ──► Trigger ──► Poll status ──► View results / charts   │
└────────────────────────────┬────────────────────────────────────┘
                             │  HTTP (REST)
┌────────────────────────────▼────────────────────────────────────┐
│                         FastAPI (port 8000)                      │
│  POST /upload  ──► VideoService.save_video()                    │
│  POST /run     ──► BackgroundTask ──► AnalysisService.pipeline  │
│  GET  /{id}    ──► AnalysisService.get_analysis()               │
└─────┬────────────────────────┬───────────────────────┬──────────┘
      │                        │                       │
 ┌────▼─────┐          ┌───────▼──────┐       ┌───────▼──────┐
 │  SQLite  │          │   Services   │       │   Storage    │
 │ SQLModel │          │              │       │              │
 │          │          │ VideoService │       │  uploads/    │
 │ Analysis │          │ VegetationSvc│       │  reports/    │
 │ Species  │          │ PlantNetSvc  │       │  logs/       │
 └──────────┘          │ OxygenSvc    │       └──────────────┘
                       │ ReportSvc    │
                       └──────┬───────┘
                              │
                    ┌─────────▼──────────┐
                    │  External APIs     │
                    │  PlantNet v2       │
                    └────────────────────┘
```

### Pipeline Stages

```
Video File
    │
    ▼
[1] VideoService.extract_frames()
    │  OpenCV — sample at FRAME_EXTRACT_FPS
    ▼
[2] VegetationService.analyse_frames()
    │  ExG index → threshold → morphological clean → contour detection
    ▼
[3] PlantNetService.identify_species()
    │  Select high-vegetation frames → POST to PlantNet API → parse
    ▼
[4] OxygenService.compute_all()
    │  O₂ = area × rate  |  CO₂ = trees × model  |  Score = composite
    ▼
[5] Persist to SQLite (Analysis + SpeciesDetection rows)
    │
    ▼
[6] ReportService.generate_pdf_report()
    │  fpdf2 PDF → reports/report_{id}.pdf
    ▼
Analysis status → "completed"
```

---

## 📁 Folder Structure

```
EcoVision/
│
├── app/
│   ├── main.py                  # FastAPI app factory, lifespan, exception handlers
│   │
│   ├── core/
│   │   ├── config.py            # Pydantic-settings — all env vars
│   │   ├── constants.py         # Static constants (ExG threshold, API limits …)
│   │   ├── exceptions.py        # Custom exception hierarchy
│   │   └── logger.py            # Structured JSON + colour console logging
│   │
│   ├── db/
│   │   ├── database.py          # Engine, session factory, FastAPI dependency
│   │   └── models.py            # SQLModel ORM — Analysis, SpeciesDetection
│   │
│   ├── schemas/
│   │   ├── analysis.py          # Request / response Pydantic models
│   │   ├── vegetation.py        # Vegetation DTOs
│   │   └── report.py            # Report assembly schemas
│   │
│   ├── api/v1/
│   │   ├── analysis.py          # All analysis endpoints (upload/run/get/list/delete)
│   │   └── health.py            # Liveness + readiness probes
│   │
│   ├── services/
│   │   ├── video_service.py     # save_video(), extract_frames(), validate_video()
│   │   ├── vegetation_service.py# ExG, detect, segment, estimate_tree_regions
│   │   ├── plantnet_service.py  # identify_species(), parse_response()
│   │   ├── oxygen_service.py    # estimate_oxygen/co2, environment_score
│   │   ├── report_service.py    # generate_summary(), generate_pdf_report()
│   │   └── analysis_service.py  # Pipeline orchestrator + CRUD helpers
│   │
│   ├── utils/
│   │   ├── image_utils.py       # OpenCV helpers (ExG, threshold, contours …)
│   │   ├── file_utils.py        # ensure_dir, unique_filename, safe_delete
│   │   └── validators.py        # Video file validation
│   │
│   └── tasks/
│       └── analysis_tasks.py    # BackgroundTask wrapper
│
├── streamlit_app/
│   └── app.py                   # Full Streamlit dashboard (5 pages)
│
├── tests/
│   ├── conftest.py              # Fixtures (in-memory DB, TestClient, frames)
│   ├── test_api.py              # API integration tests
│   ├── test_vegetation_service.py
│   ├── test_oxygen_service.py
│   └── test_plantnet_service.py # PlantNet tests (HTTP mocked)
│
├── uploads/                     # Video storage (git-ignored)
├── reports/                     # Generated reports (git-ignored)
├── Dockerfile                   # FastAPI multi-stage image
├── Dockerfile.streamlit         # Streamlit image
├── docker-compose.yml           # Full stack orchestration
├── requirements.txt
├── pyproject.toml               # pytest + coverage config
├── .env.example                 # Template — copy to .env
└── README.md
```

---

## 🚀 Quick Start

### Prerequisites

- Python 3.12+
- (Optional) PlantNet API key — free at [my.plantnet.org](https://my.plantnet.org)

### 1. Clone & set up environment

```bash
git clone https://github.com/Aadi2104/eco-vision.git
cd EcoVision

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env and set PLANTNET_API_KEY (optional but recommended)
```

### 3. Start the API

```bash
python -m app.main
# or
uvicorn app.main:app --reload --port 8000
```

API docs available at **http://localhost:8000/docs**

### 4. Start the Streamlit dashboard (separate terminal)

```bash
API_BASE_URL=http://localhost:8000/api/v1 streamlit run streamlit_app/app.py
```

Dashboard at **http://localhost:8501**

---

## 🐳 Docker Setup

Run the complete stack with a single command:

```bash
# 1. Copy and configure environment
cp .env.example .env
# Edit .env — set PLANTNET_API_KEY at minimum

# 2. Build and start
docker compose up --build

# 3. Access
#   API:       http://localhost:8000
#   API docs:  http://localhost:8000/docs
#   Dashboard: http://localhost:8501
```

To run in detached mode:
```bash
docker compose up --build -d
docker compose logs -f api        # stream API logs
docker compose down               # stop all services
```

---

## ⚙️ Environment Variables

Copy `.env.example` to `.env` and configure:

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_ENV` | `development` | `development` \| `production` \| `test` |
| `DEBUG` | `true` | Enable debug logging and SQL echo |
| `SECRET_KEY` | *(change me)* | Secret for future auth features |
| `HOST` | `0.0.0.0` | Uvicorn bind address |
| `PORT` | `8000` | Uvicorn port |
| `DATABASE_URL` | `sqlite:///./oxy_carbon.db` | SQLAlchemy DB URL |
| `UPLOAD_DIR` | `uploads` | Directory to store uploaded videos |
| `REPORTS_DIR` | `reports` | Directory to store generated reports |
| `MAX_UPLOAD_SIZE_MB` | `500` | Maximum video file size |
| `FRAME_EXTRACT_FPS` | `1.0` | Frames per second to sample |
| `MAX_FRAMES` | `100` | Hard cap on frames extracted per video |
| `PLANTNET_API_KEY` | *(empty)* | PlantNet API key — species ID is skipped if missing |
| `PLANTNET_API_URL` | *(PlantNet v2)* | PlantNet API base URL |
| `LOG_LEVEL` | `INFO` | `DEBUG` \| `INFO` \| `WARNING` \| `ERROR` |
| `LOG_FILE` | `logs/app.log` | Rotating log file path (disabled in DEBUG mode) |

---

## 📡 API Documentation

Interactive Swagger UI: **http://localhost:8000/docs**

### Endpoints

#### `POST /api/v1/analysis/upload`
Upload a video file (MP4/MOV/AVI).

```bash
curl -X POST http://localhost:8000/api/v1/analysis/upload \
  -F "file=@/path/to/forest.mp4"
```

**Response `201`:**
```json
{
  "analysis_id": "3f2e1a4b-...",
  "video_name": "forest.mp4",
  "message": "Video uploaded successfully. Use /run to start analysis."
}
```

---

#### `POST /api/v1/analysis/{id}/run`
Trigger analysis pipeline (background, non-blocking).

```bash
curl -X POST http://localhost:8000/api/v1/analysis/3f2e1a4b-.../run
```

**Response `202`:**
```json
{
  "analysis_id": "3f2e1a4b-...",
  "status": "pending",
  "message": "Analysis queued. Poll GET /analysis/{id} for updates."
}
```

---

#### `GET /api/v1/analysis/{id}`
Poll for results.

```bash
curl http://localhost:8000/api/v1/analysis/3f2e1a4b-...
```

**Response `200`:**
```json
{
  "id": "3f2e1a4b-...",
  "video_name": "forest.mp4",
  "status": "completed",
  "vegetation_percentage": 63.4,
  "estimated_tree_regions": 7,
  "oxygen_estimate_g_per_hour": 317.0,
  "co2_estimate_kg_per_year": 147.0,
  "environment_score": 74.5,
  "frames_processed": 45,
  "species_detections": [
    {
      "species_name": "Quercus robur",
      "common_name": "English Oak",
      "confidence_score": 0.82,
      "family": "Fagaceae"
    }
  ]
}
```

---

#### `GET /api/v1/analysis`
Paginated list of all analyses.

```bash
curl "http://localhost:8000/api/v1/analysis?page=1&page_size=10"
```

---

#### `GET /api/v1/analysis/{id}/report`
Download the generated PDF report.

```bash
curl -o report.pdf http://localhost:8000/api/v1/analysis/3f2e1a4b-.../report
```

---

#### `DELETE /api/v1/analysis/{id}`
Delete an analysis record and its species detections.

```bash
curl -X DELETE http://localhost:8000/api/v1/analysis/3f2e1a4b-...
# 204 No Content
```

---

#### `GET /api/v1/health`
Liveness probe.

#### `GET /api/v1/health/ready`
Readiness probe — verifies DB connectivity.

---

## 🧪 Running Tests

```bash
# Install test dependencies (already in requirements.txt)
pip install -r requirements.txt

# Run all tests with coverage
pytest

# Run a specific test file
pytest tests/test_vegetation_service.py -v

# Run only API tests
pytest tests/test_api.py -v

# Coverage report in browser
open htmlcov/index.html
```

Expected output:
```
tests/test_api.py                    ✓ 12 passed
tests/test_vegetation_service.py     ✓  9 passed
tests/test_oxygen_service.py         ✓  9 passed
tests/test_plantnet_service.py       ✓ 12 passed

Coverage: app/ — 83%
```

---

## 📸 Screenshots

### Streamlit Dashboard — Upload & Analyse
*Upload a video, trigger the pipeline, and watch live progress polling.*

### Streamlit Dashboard — Results Dashboard
*Key metrics, bar charts, species table, and one-click PDF download.*

### Streamlit Dashboard — History
*Paginated list of all analyses with inline delete and view actions.*

### FastAPI Swagger UI
*Interactive API docs at `/docs` — try every endpoint in-browser.*

> Add screenshots to a `docs/screenshots/` folder and update the links above.

---

## 🔮 Future Improvements

| Area | Improvement |
|------|-------------|
| **Database** | Migrate to PostgreSQL for production deployments |
| **Queue** | Replace `BackgroundTasks` with Celery + Redis for distributed workers |
| **Auth** | Add JWT-based authentication and per-user analysis isolation |
| **Maps** | Integrate Leaflet.js / Folium for GPS-tagged video geolocation |
| **ML models** | Fine-tune a YOLOv8 model for faster local tree detection |
| **Streaming** | Server-Sent Events (SSE) for real-time pipeline progress |
| **Storage** | S3 / GCS backend for video and report files |
| **Monitoring** | Prometheus metrics endpoint + Grafana dashboard |
| **CI/CD** | GitHub Actions pipeline — lint, test, build Docker, push to registry |
| **Multi-language** | i18n support for the Streamlit dashboard |

---

## 📄 License

MIT © 2026 Aaditya Gupta

---

> ⚠️ **Disclaimer:** Environmental estimates are based on simplified empirical constants and are intended for educational and demonstration purposes only. They do not represent certified scientific measurements.
