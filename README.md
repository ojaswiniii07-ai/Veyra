# Veyra — Orthopaedic X-Ray Analysis Platform

Veyra is an AI-powered orthopaedic X-ray research and clinical-workflow platform combining a **FastAPI** backend, a **PostgreSQL + SQLAlchemy 2.0 + Alembic** database layer, a **PyTorch / timm** fracture-detection ML pipeline, and an optional **Gemma 4 (OpenRouter)** plain-language explanation module.

> **Research & Decision-Support Disclaimer:** Veyra is a research decision-support prototype, **not** a clinical diagnostic tool. Negative classifier predictions use `no_fracture_detected`, localization heatmaps are rough estimates, and every AI output requires qualified clinician review.

---

## Table of Contents

- [System Architecture](#system-architecture)
- [Project Structure](#project-structure)
- [Frontend & UI Integration](#frontend--ui-integration)
- [Backend Platform (FastAPI)](#backend-platform-fastapi)
- [Database Architecture (PostgreSQL & Alembic)](#database-architecture-postgresql--alembic)
- [ML Pipeline & Model Architecture](#ml-pipeline--model-architecture)
- [Gemma 4 Plain-Language Explanation & API Key Setup](#gemma-4-plain-language-explanation--api-key-setup)
- [Environment Configuration (`.env`)](#environment-configuration-env)
- [Installation, Running & Testing](#installation-running--testing)
- [ML Research Protocol & Notebook Reference](#ml-research-protocol--notebook-reference)
- [License](#license)

---

## System Architecture

```mermaid
flowchart LR
    UI["React (/clinical) or lightweight workspace (/ui/)"] -->|same-origin HTTP| API["FastAPI Backend (app/main.py)"]
    API --> DB["PostgreSQL / SQLite (SQLAlchemy 2.0 + Alembic)"]
    API --> ST["Object / Local Storage (storage_data/ or S3/GCS/MinIO)"]
    API --> ML["ML Inference (ml/scripts/pipeline.py)"]
    ML --> FR["Frozen TorchScript Bundle (weights/frozen/bundle.json)"]
    ML -->|Sanitized allowlist JSON| LLM["Explanation Service (ml/scripts/llm_report.py)"]
    LLM -->|OPENROUTER_API_KEY| OR["OpenRouter: google/gemma-4-31b-it:free"]
    LLM -->|Fallback on missing key / timeout / validation| TPL["Deterministic Template Fallback"]
```

---

## Project Structure

```text
Veyra/
├── frontend/                     # Same-origin research upload, result and history UI
├── bin/veyra-local               # Private loopback launcher + SQLite migration
├── app/                          # FastAPI backend application
│   ├── main.py                   # App entrypoint, CORS, /health, router registration
│   ├── config.py                 # Centralized settings loaded from .env
│   ├── database.py               # SQLAlchemy 2.0 engine, pooling, transactional helpers
│   ├── models/                   # 14 ORM modules + PostgreSQL enum definitions
│   ├── schemas/                  # Pydantic v2 request/response schemas
│   ├── crud/                     # Data access layer
│   ├── services/                 # Auth, RBAC, audit, storage, pseudonymization, retention
│   └── routers/                  # 8 router modules exposing 10 API groups (/api/v1)
├── alembic/                      # Alembic migration environment & initial schema revision
├── alembic.ini                   # Alembic configuration
├── database/migrations/          # 16 ordered SQL schema, index & security migration scripts
├── ml/
│   ├── notebooks/                # Source Jupyter notebooks (00_common .. 12_llm_report)
│   └── scripts/                  # Generated Python modules (config.py, prep.py, pipeline.py, llm_report.py)
├── notebooks -> ml/notebooks     # Compatibility symlink for notebook commands
├── scripts -> ml/scripts         # Compatibility symlink (`from scripts.pipeline import analyze`)
├── tests/                        # Pytest suite (SQLite in-memory; async supported)
├── verify_*.py / test_veyra_api.py # End-to-end backend & security verification scripts
├── reports/                      # Research reports, bakeoff CSV, LLM integration spec & HTML reports
├── data/                         # Local datasets & split manifests (gitignored)
├── runs/                         # Local training runs & Papermill outputs (gitignored)
├── weights/                      # Local model checkpoints & frozen bundle (gitignored)
├── requirements.txt              # API, DB, image inference and explanation dependencies
├── .env.example                  # Local ML environment template
├── PROJECT_STATE.md              # Current ML release state & training freeze notes
└── AGENTS.md                     # Repository conventions & guardrails
```

---

## Frontend & UI Integration

**Start the connected research workspace:** from this checkout install Python requirements, run `npm --prefix frontend ci` once for React, then `./bin/veyra-local`. Open [http://127.0.0.1:8000/clinical](http://127.0.0.1:8000/clinical). The launcher builds React and serves it with FastAPI. `/ui/` remains a no-Node fallback. No cloud account is required. This launcher creates/migrates only its private local SQLite database; PostgreSQL is supported by the same FastAPI app and ORM.

The browser checks model, database and storage readiness when you select **Analyze and save**. If ready, it submits the authorized de-identified PNG/JPEG to `POST /api/v1/analyze`. The server runs the frozen predictor, produces a bounded explanation, and commits a linked image and report to the database. A saved or reopened report shows the model data first, then the attributed Gemma 4 explanation or a clearly labelled local template, with the review disclaimer. If the approved bundle is absent the image stays local: no upload, save or sample prediction. `/docs`, `/redoc`, and `/openapi.json` remain available.

**Try a saved run with actual trained weights:** open [`/ui/checkpoint-example/`](http://127.0.0.1:8765/ui/checkpoint-example/) on the local server (use your launch port). It shows the historical EfficientNet-B0’s raw outputs on a public-domain 1896 teaching radiograph and two generated patterns; you can download the exact JSON. It is a fixed engineering example from a leakage-affected development split, not a result for your upload. It does not add a second prediction endpoint or change release approval. [Provenance and reproducible notebook command](ml/examples/README.md).

See **[workspace setup, auth, PostgreSQL, live opt-in and end-to-end test commands](docs/workspace.md)**. The same-origin workspace intentionally does not enable wildcard CORS.

## Backend Platform (FastAPI)

The backend is implemented in `app/` using **FastAPI**, **Pydantic v2**, and **SQLAlchemy 2.0**.

### Root & Health Endpoints

- `GET /` — HTML browsers get the connected React landing page (or `/ui/` if no connected build is installed); JSON clients receive service metadata and API links.
- `GET /health` — Service and database connectivity probe (`SELECT 1`), storage provider, and signed URL TTL.

### API Groups (`/api/v1`)

| Prefix | Router File | Capabilities |
|---|---|---|
| `/api/v1/patients` | `app/routers/patients.py` | Patient registration, de-identified demographics, consent management |
| `/api/v1/xrays` | `app/routers/xrays.py` | X-ray upload, metadata updates, verification, signed-URL media streaming |
| `/api/v1/research` | `app/routers/research.py` | Research submissions (`/submissions`), reference benchmark datasets (`/datasets`), annotation corrections, leakage audit trails |
| `/api/v1/academy` | `app/routers/case_study.py` | AI-generated educational case studies (`/cases`), revisions, peer-reviewed literature references (`/references`) |
| `/api/v1/analyze` | `app/routers/workspace.py` | Run server-side inference, store, and reopen authenticated research reports |
| `/api/v1/analyses` | `app/routers/analyses.py` | AI radiographic analysis runs, probabilities, and localization bounding boxes |
| `/api/v1/clinical/reviews` | `app/routers/clinical.py` | Specialist confirmations, corrections, and clinical review feedback |
| `/api/v1/models` | `app/routers/models.py` | ML model registry, versioning, and deployment lifecycle (`staging`, `active`, `deprecated`, `archived`) |
| `/api/v1/admin/audit-logs` | `app/routers/admin.py` | Append-only audit log search for compliance and PHI access |

### Authentication, RBAC & Backend Services

- **Roles (`app/models/enums.py` → `UserRole`):** `patient`, `researcher`, `medical_student`, `doctor`, `radiologist`, `admin`.
- **Request user context:** Authenticated endpoints fail closed. The loopback launcher uses a fixed non-admin local operator. A shared deployment requires an authenticated gateway and explicit trusted-proxy configuration; browser-supplied role headers are not credentials. See [auth and deployment](docs/workspace.md).
- **Security & Compliance Services (`app/services/`):**
  - `password.py` — Password hashing utilities.
  - `permissions.py` — Role-based and ownership permission checks.
  - `audit.py` — Append-only audit trail recording.
  - `pseudonym.py` — De-identification and pseudonymization for research workflows.
  - `retention.py` — Data retention and consent-withdrawal lifecycle handling.
  - `storage.py` — Local filesystem (`storage_data/`) and cloud object storage (`s3`, `gcs`, `minio`) abstraction with timed presigned URLs (`SIGNED_URL_EXPIRATION_SECONDS=900`).

---

## Database Architecture (PostgreSQL & Alembic)

- **Engine & Pooling (`app/database.py`):** SQLAlchemy 2.0 (`future=True`) configured for PostgreSQL (`DB_POOL_SIZE=10`, `DB_MAX_OVERFLOW=20`, `DB_POOL_PRE_PING=true`, `DB_POOL_RECYCLE=3600`), with automatic SQLite support for isolated testing.
- **Schema Management:**
  - **Alembic:** `alembic upgrade head` runs `alembic/versions/59716348d8f4_initial_schema.py`, which creates all ORM tables registered on `Base.metadata`.
  - **SQL Migrations (`database/migrations/`):** 16 ordered PostgreSQL scripts (`001_extensions.sql` through `016_security_and_privacy.sql`) defining extensions, ENUM types, tables, indexes, constraints, and privacy/security policies.

### Core Database Tables (18 Tables)

| Domain | Tables |
|---|---|
| **Identity & Consent** | `users`, `patients`, `consent_records` |
| **Imaging** | `xrays` |
| **Research & Benchmarks** | `reference_datasets`, `reference_images`, `dataset_modification_history`, `research_submissions`, `annotation_corrections` |
| **AI & Clinical Review** | `ml_models`, `ai_analyses`, `expert_reviews` |
| **Veyra Academy** | `ai_case_studies`, `case_study_xrays`, `research_papers`, `case_study_papers`, `case_study_revisions` |
| **Compliance** | `audit_logs` |

---

## ML Pipeline & Model Architecture

All ML source code lives in `ml/notebooks/` and exports strictly to `ml/scripts/` (with root `notebooks/` and `scripts/` symlinks for compatibility).

### Inference Pipeline (`ml/scripts/pipeline.py`)

Exported from `ml/notebooks/08_pipeline.ipynb`:

- **Entrypoint:** `from ml.scripts.pipeline import analyze` (or `from scripts.pipeline import analyze`)
- **Fail-Closed Frozen Bundle Gate (`frozen_bundle()`):**
  - Looks for `weights/frozen/bundle.json` (`schema == "veyra-frozen-v1"`, `frozen == True`, `smoke == False`, `threshold_source == "kaggle_validation"`).
  - Verifies the TorchScript adapter file's SHA-256 checksum (`adapter_sha256`) and preprocessing version (`PREP_VERSION`).
  - If no frozen bundle is provisioned, `analyze()` **fails closed** with:
    `{"status": "not_ready", "reason": "frozen_bundle_missing", "research_only": True}`.
- **Inference Flow:**
  1. Loads grayscale image via `backend_prep.load_gray(source)` (EXIF-upright, high-depth normalization, alpha compositing on black).
  2. Applies deterministic evaluation preprocessing (`preprocess_eval` + `to_tensor`).
  3. Runs TorchScript adapter on `DEVICE` (`cuda`, `mps`, or `cpu`).
  4. Applies temperature scaling (`logit / temperature`), OOD distance threshold (`ood_limit`), and uncertainty band (`[uncertain_low, uncertain_high]`).
  5. Maps decision to `out_of_distribution`, `uncertain`, `fracture_detected`, or `no_fracture_detected`.
  6. Attaches `quality_report` and, for `fracture_detected`, optional `weak_saliency` (`heatmap` + `relative_native_xyxy` bounding box).
  7. If `with_explanation=True`, passes the result to `llm_report.explain(result)`.

### Candidate Model Families & Bakeoff Status

From `reports/backbone_bakeoff.csv` and `PROJECT_STATE.md`:

| Candidate | Family | Parameters | License | Status |
|---|---|---|---|---|
| `efficientnet_b0` | CNN (`timm`) | 4,008,829 | Apache-2.0 | `blocked_step4` (awaiting approved `runs/chosen_preset.json` & training approval) |
| `convnext_tiny` | CNN (`timm`) | 27,820,897 | Apache-2.0 | `blocked_step4` |
| `rad_resnet50` | CNN | 23,510,081 | MIT | `blocked_step4` |
| `rad_densenet121` | CNN | 6,954,881 | MIT | `blocked_step4` |
| `dinov2_vits14` | ViT | 21,629,185 | Apache-2.0 | `blocked_step4` |

> **Training Freeze Notice:** Per `PROJECT_STATE.md`, v2 classifier training (`04_train_cls.ipynb`, `05_backbone_bakeoff.ipynb`, `05c_debias_experiments.ipynb`) is frozen until explicit approval; `09_evaluate.ipynb` remains locked behind `I_AM_DONE_TUNING=True`.

---

## Gemma 4 Plain-Language Explanation & API Key Setup

Implemented in `ml/notebooks/12_llm_report.ipynb` and exported to `ml/scripts/llm_report.py`.

### Model & Provider

- **Provider:** OpenRouter (`https://openrouter.ai/api/v1`) via the `openai` Python SDK.
- **Model Route:** Locked strictly to `google/gemma-4-31b-it:free` (`DEFAULT_MODEL`). Passing an unsuffixed `google/gemma-4-31b-it` maps to `:free`; requesting any other model or paid route returns `fallback_reason="free_model_required"` and uses the local deterministic template instead.

### Configuring the Gemma 4 (`OPENROUTER_API_KEY`) Key

1. Obtain an API key from [OpenRouter](https://openrouter.ai/).
2. Add it to your **local, untracked** `.env` file at the repository root (never commit `.env` or put real keys in example files):

```dotenv
OPENROUTER_API_KEY="sk-or-v1-<your-openrouter-api-key>"
LLM_MODEL="google/gemma-4-31b-it:free"

# Optional cost tracking metadata (USD per 1M tokens)
# LLM_PRICE_IN=0
# LLM_PRICE_OUT=0
```

> **Security Reminder:** Never commit real API keys into `.env`, `env.example`, or notebooks. All `.env*` files and `env.example` are excluded in `.gitignore`.

### Safety, Privacy & Fallback Guardrails

- **Strict Allowlist (`sanitize()`):** Only sends `{decision, probability, uncertain, ood_flag, supported_range, quality_ok, findings (up to 3), model_version}` to OpenRouter. Image bytes, heatmaps, file paths, and patient/user identifiers are **never** transmitted.
- **Response Validation (`validate()`):** Every Gemma 4 JSON response is checked against:
  - Exact 4-key schema: `summary` (≤60 words), `confidence_note` (≤45 words), `limitations` (2–4 strings), `suggested_next_steps` (0–3 strings).
  - Banned terms filter (blocks diagnostic claims like `"normal"`, `"ruled out"`, treatment/medication/surgery terms, invented anatomical or fracture-type terms, raw URLs/paths/tokens, and unmatched numbers).
  - Mandatory inclusion of clinician-review and miss-fracture caveats, plus OOD/uncertainty/quality/heatmap-box caveats whenever applicable.
- **Bounded Execution & Deterministic Fallback:**
  - `explain(result, deadline_s=10)` enforces a shared 10-second monotonic deadline across up to 3 attempts and caps concurrency to 8 in-flight calls.
  - Missing keys (`no_key`), OOD/invalid decisions (`rejected_ood`, `rejected_invalid`), timeouts, rate limits, or validation failures automatically fall back to `template_fallback()` (`source="template"`).
  - Offline / no-network demo helper: `template_only(result)`.

### Usage Examples

**Python (Synchronous Pipeline):**

```python
from ml.scripts.pipeline import analyze
from ml.scripts.llm_report import explain, template_only

# 1. Image inference + Gemma 4 explanation
result = analyze("path/to/xray.png", with_explanation=True)
print(result["explanation"]["source"])      # "llm" or "template"
print(result["explanation"]["text"])        # Plain-text 4-section report
print(result["explanation"]["disclaimer"])  # Mandatory clinician review notice

# 2. Offline deterministic explanation without network or API key
offline = template_only(result)
```

**FastAPI Async Pattern (from [`reports/llm_integration.md`](reports/llm_integration.md)):**

```python
import asyncio
from fastapi import FastAPI, File, UploadFile
from ml.scripts.pipeline import analyze
from ml.scripts.llm_report import explain, template_only

@app.post("/api/v1/analyze")
async def analyze_image(image: UploadFile = File(...)):
    try:
        result = await asyncio.to_thread(analyze, image.file, with_explanation=False)
    finally:
        await image.close()
    try:
        result["explanation"] = await asyncio.wait_for(
            asyncio.to_thread(explain, result, deadline_s=10), timeout=12
        )
    except Exception:
        result["explanation"] = template_only(result)
    return result
```

---

## Environment Configuration (`.env`)

Preserve any existing local `.env` and never display or commit its contents. Configure only the server-side variables relevant to the services you run:

| Variable | Default / Example | Component | Purpose |
|---|---|---|---|
| `APP_NAME` | `Veyra Orthopaedic Intelligence Platform` | Backend | FastAPI title |
| `APP_ENV` | `development` | Backend | Environment label |
| `API_V1_PREFIX` | `/api/v1` | Backend | API route prefix |
| `SECRET_KEY` | `<random-32+-byte-secret>` | Backend | Application secret (replace default in production) |
| `DATABASE_URL` | `postgresql://postgres:postgres@localhost:5432/veyra` | Database | Full DB URL (overrides `DB_*` parts if set) |
| `DB_HOST` / `DB_PORT` / `DB_USER` / `DB_PASSWORD` / `DB_NAME` | `localhost` / `5432` / `postgres` / `postgres` / `veyra` | Database | PostgreSQL connection parameters |
| `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` | `10` / `20` | Database | SQLAlchemy pool sizing |
| `STORAGE_PROVIDER` | `local` (`s3`, `gcs`, `minio`, `local`) | Storage | Media storage backend |
| `LOCAL_STORAGE_DIR` | `./storage_data` | Storage | Local storage root when `STORAGE_PROVIDER=local` |
| `SIGNED_URL_EXPIRATION_SECONDS` | `900` | Storage | Presigned media URL TTL |
| `VEYRA` | `/absolute/path/to/Veyra` | ML | Absolute checkout root (not `ml/`) |
| `VEYRA_SPLITS_VERSION` | `v2` | ML | Active split release (`v2`; `v1` for historical replay only) |
| `PYTORCH_ENABLE_MPS_FALLBACK` | `1` | ML | Apple Silicon MPS fallback |
| `OPENROUTER_API_KEY` | `sk-or-v1-<your-key>` | Gemma 4 | OpenRouter API key for `llm_report.py` |
| `LLM_MODEL` | `google/gemma-4-31b-it:free` | Gemma 4 | Free Gemma 4 model route |

---

## Installation, Running & Testing

### 1. Environment setup

Use the existing Python 3.11+ ML virtual environment (or create `.venv` first). Install the declared dependencies:

```sh
.venv/bin/python -m pip install -r requirements.txt
# For the automated test suite:
.venv/bin/python -m pip install -r requirements-test.txt
```

### 2. Local database, API and frontend

```sh
./bin/veyra-local
```

Open `http://127.0.0.1:8000/clinical` (or `/ui/` without React). The private local database persists between launches. For a separately managed PostgreSQL environment use the [deployment instructions](docs/workspace.md); the local launcher never migrates a remote database. A real prediction requires the approved frozen bundle, not a smoke checkpoint.

### 3. Running Tests & Verification Scripts

```bash
# Run pytest suite (uses isolated SQLite in-memory — no PostgreSQL required)
python -m pytest tests/ -v

# Individual verification scripts
python verify_all.py
python verify_security.py
python verify_research.py
python verify_academy.py
python verify_backend_integration.py
```

---

## ML Research Protocol & Notebook Reference

### Frozen Evaluation & Split Protocol (`v2`)

- **Current release: `data/splits_v2.csv`.** Kaggle train/validation are split by whole transform-invariant 16×16 pHash ≤28 **or** frozen ConvNeXt-Tiny cosine >.980 components, not patient IDs. Entire development components with any direct sealed-test link are quarantined. Prior `data/splits_v1.csv`, `data/splits.csv`, `data/geometry.csv`, and legacy 5-fold assignments are immutable.
- `00_common.SPLITS_VERSION` defaults to `v2` (override `VEYRA_SPLITS_VERSION=v1` **for explicit historical reproduction only**). Current notebooks read `development_v2.csv` (4,641 train / 820 validation images across 193 validation groups) and `external_v2.csv`.
- **Sealed Test & External Data Rules:** Only guarded `09_evaluate.ipynb` (behind `I_AM_DONE_TUNING=True`) may read joint manifests or the sealed Kaggle test cohort (506 images). Only Kaggle train is used for fitting; validation recall at ≥90% specificity selects checkpoints. Mendeley `Orginal` is report-only; `Augmented` is excluded everywhere.
- **`09_evaluate.ipynb`:** Bootstraps by `group_id` (1,000 replicates with replacement), never by image.
- **`00_common.ipynb` & `10_export.ipynb`:** `00_common.ipynb` is the source of truth for pixel decoding (`load_gray`, `preprocess_eval`, `preprocess_train`, `to_tensor`), quality flags, presets `A0`–`F`, and config serialization; `10_export.ipynb` exports `ml/scripts/config.py` and `ml/scripts/prep.py`.

### Running Notebooks with Papermill

From the project root, load `.env` and set `--cwd "$VEYRA/ml/notebooks"` when running notebooks that `%run ./00_common.ipynb`:

```sh
source .venv/bin/activate
set -a; . ./.env; set +a
mkdir -p runs/out

papermill ml/notebooks/00_common.ipynb          runs/out/00.ipynb -k veyra
papermill ml/notebooks/01_build_index.ipynb     runs/out/01.ipynb -k veyra
papermill ml/notebooks/02_make_splits.ipynb     runs/out/02.ipynb -k veyra -p FOLDS 5
papermill ml/notebooks/03_shortcut_checks.ipynb runs/out/03.ipynb -k veyra
papermill ml/notebooks/03b_border_inspect.ipynb runs/out/03b-train.ipynb -k veyra -p SMOKE False -p SEED 42
papermill ml/notebooks/04_train_cls.ipynb       runs/out/04.ipynb -k veyra -p BACKBONE efficientnet_b0 -p SMOKE True
papermill ml/notebooks/05_compare_variants.ipynb runs/out/05.ipynb -k veyra -p SMOKE True
papermill ml/notebooks/10_export.ipynb          runs/out/10.ipynb -k veyra
papermill ml/notebooks/08_pipeline.ipynb        runs/out/08.ipynb -k veyra
papermill ml/notebooks/12_llm_report.ipynb      runs/out/12.ipynb -k veyra
papermill ml/notebooks/09_evaluate.ipynb        runs/out/09-locked.ipynb -k veyra
```

> `09_evaluate.ipynb` should fail with `PermissionError` by default before reading the sealed roster. Do not set `I_AM_DONE_TUNING=True` until tuning is frozen and a non-smoke validation-selected bundle exists.

### Preprocessing Presets (`A0`–`F`)

- `A0`: Grayscale resize (letterbox) without CLAHE.
- `A`: Native CLAHE (clip 2.0, grid 8×8) + letterbox.
- `B`: Removes 10% from each edge before CLAHE (train and eval).
- `C`: Evaluation matches `A`; training drops 10% border (`p=0.5`) and takes a random resized crop (60–100% area).
- `D`: Removes qualifying native dark strips, stretches to 224×224, applies CLAHE; training adds blur/aspect jitter/one-sided bar.
- `F`: Geometry/artefact mitigation — crops outer contiguous low-variance (`std < 6`) strips when `≥8%` deep, stretches, applies circle mask to every image, and uses deterministic CLAHE evaluation with label-independent train augmentation.

### Cluster-Aware Shortcut Reporting & Debiasing (`03d`, `03e`, `05c`)

- `03d_class_structure.ipynb` / `03e_within_cluster_check.ipynb` assign validation/test images to frozen `k=16` train centroids without cohort labels and report overall AUROC, cluster-prior AUROC, within-cluster adjusted AUROC (clusters with ≥10 per label), mixed-wrist adjusted AUROC (`07/12/03/04/06`), and gain over cluster prior (`"beyond cluster prior"` requires adjusted lower 95% CI `> 0.60`).
- `05c_debias_experiments.ipynb` is configured (not run; awaiting explicit approval) for `M0` (Preset A), `M1` (Preset F), `M2` (Preset F + cluster-balanced weights capped at 5× median), and `M3` (Preset F on mixed clusters only) with EfficientNet-B0 (`2/3/3` stage epochs, 25-minute invocation cap, `SEED=42`).

---

## License

Private — All rights reserved.
