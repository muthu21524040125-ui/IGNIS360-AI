# IGNIS 360 AI

**Predict Fire. Discover Nature. Protect Life.**

A unified AI platform for wildfire prediction, wildlife recognition, and ecosystem intelligence.

**Powered by WILDTRACE AI**

---

## Overview

IGNIS 360 AI brings wildfire research workflows, species recognition, and habitat intelligence into one workspace. The repository includes a FastAPI backend, React frontend, SQLite persistence, and local dataset/model workflows.

No Fireline CAL01, BLIND01, or BLIND02 source dataset or trained model weights are bundled. The Fireline integration reports absent or incomplete source data instead of creating substitutes.

---

## Quick start (Windows)

### 1. Prerequisites

- Python 3.10 or newer
- Node.js 18 or newer (frontend already uses Vite)

### 2. Python environment

```bat
setup_venv.bat
```

Or in PowerShell:

```powershell
.\setup_venv.ps1
```

This creates `venv/` and installs packages from `requirements.txt`.

### 3. Frontend dependencies

```bat
cd frontend
npm install
cd ..
```

### 4. Environment file

```bat
copy .env.example .env
```

### 5. Run the stack

```bat
start.bat
```

This activates the virtual environment, starts the API on port **8000**, starts Vite on port **5173**, and opens the browser at [http://localhost:5173](http://localhost:5173).

Health check: [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health)

### Optional synthetic demo data

The API creates all application tables on startup. To populate an empty local
database with sample WILDTRACE records for exploring the interface, run this
once from the project root:

```bat
venv\Scripts\python -m backend.database.seed_demo
```

This adds 40 synthetic wildlife observations and 12 unclassified synthetic
acoustic-event records. It is safe to rerun: existing demo records are not
duplicated. Every generated record is marked `is_synthetic=true` and
`source=synthetic_demo`; these records are not field evidence. The command does
not fabricate Fireline datasets, trained models, or validated wildlife calls.

### Manual start (optional)

```bat
venv\Scripts\activate
set PYTHONPATH=%CD%
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

In another terminal:

```bat
cd frontend
npm run dev
```

---

## Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | React, Vite, Tailwind CSS, Lucide React, Recharts, Leaflet |
| Backend | Python, FastAPI, Uvicorn |
| Database | SQLite (SQLAlchemy) |
| ML / AI | Scikit-learn, XGBoost, NumPy, SciPy |
| Computer vision | OpenCV, Pillow |
| Audio | Librosa |
| Real-time | WebSockets |

---

## Project layout

```text
IGNIS360-AI/
├── frontend/          # React + Vite UI
├── backend/
│   ├── main.py        # FastAPI app, CORS, health, logging
│   ├── config.py      # Env-driven settings and paths
│   ├── ignis/         # Wildfire prediction (later)
│   ├── wildtrace/     # Wildlife recognition (later)
│   ├── fusion/        # Ecosystem intelligence (later)
│   ├── agents/        # Real-time agents (later)
│   ├── database/      # SQLite setup and schema
│   ├── data_pipeline/ # Fireline loading, validation, preprocessing, features
│   └── api/           # HTTP routers
├── datasets/          # Local user and research data
├── models/            # Trained artifacts (later)
├── storage/           # Uploads and generated files
├── tests/
├── requirements.txt
├── setup_venv.bat
├── setup_venv.ps1
├── start.bat
└── README.md
```

---

## Fireline datasets

The Dataset Centre includes Fireline dataset discovery, upload, validation, preprocessing, coverage and conflict reports, checkpoint access, and export. The legacy local model-training workspace remains available alongside it.

By default the integration looks under `datasets/Fireline-Dataset/`, with `CAL01/`, `BLIND01/`, and `BLIND02/` subdirectories. Override this with `FIRELINE_DATASET_DIR`. Each dataset must contain a `metadata.json` object (maximum 2 MB) and may organize CSV, JSON/JSONL, or Parquet files under `terrain/`, `weather/`, `fire_grid/`, `observations/`, `agents/`, and `ground_truth/`. Parquet and streaming JSON support use `pyarrow` and `ijson`, installed from `requirements.txt`.

Blind datasets can expose checkpoint folders such as `checkpoint_0/`, with checkpoint numbers mapped to simulation steps through a `checkpoints` list, a `checkpoint_steps` object, or `checkpoint_interval_steps` plus a checkpoint count in metadata. Time-varying input records require event-step and availability-step fields for causal checkpoint use. A record is exposed only when both steps are nonnegative and no later than the selected checkpoint. Records without those timestamps are excluded from checkpoint reads.

Useful endpoints include:

- `GET /api/datasets` and `GET /api/datasets/{dataset_id}/metadata`
- `GET /api/datasets/{dataset_id}/quality` and `/coverage`
- `GET /api/datasets/{dataset_id}/checkpoints`
- `POST /api/datasets/{dataset_id}/checkpoint/{checkpoint_num}/load`
- `GET /api/datasets/{dataset_id}/checkpoint/{checkpoint_num}/observations`
- `POST /api/datasets/{dataset_id}/validate` and `/preprocess`
- `POST /api/datasets/{dataset_id}/export?resource=observations&format=csv`

Quality scores are transparent data-check summaries, not model confidence or scientific validity. Ground truth is stored separately from observations and is withheld from blind-set API reads, preprocessing, and export. This is a research-data integration, not an operational forecasting system.

**Security limitation:** this project does not currently implement API authentication or authorization. The Fireline routes follow the existing local API pattern; keep the backend bound to a trusted local interface and do not expose it to untrusted networks.

## Project phases

The foundation, wildfire simulation, WILDTRACE, discovery, agent, model-workflow, and local backup modules are present. This Fireline integration prepares structured, causal dataset access for subsequent uncertainty-modeling work; it does not itself implement or validate a Bayesian predictor.

---

## Configuration

See `.env.example`:

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./ignis360.db` | SQLAlchemy SQLite URL |
| `API_PORT` | `8000` | Uvicorn port |
| `FRONTEND_URL` | `http://localhost:5173` | CORS origin |
| `LOG_LEVEL` | `INFO` | Logging verbosity |
| `FIRELINE_DATASET_DIR` | `datasets/Fireline-Dataset` | Root directory for local Fireline data |

---

## License

Proprietary — IGNIS 360 AI / WILDTRACE AI.
