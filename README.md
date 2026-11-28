# Veyra — Orthopaedic X-Ray Analysis Platform

X-ray fracture decision-support research prototype and FastAPI backend platform; not a clinical diagnostic tool.

---

## Backend Platform (FastAPI / PostgreSQL / SQLAlchemy / Alembic)

### Features

- **Patient Management** — Secure registration, metadata storage, and consent tracking
- **X-Ray Analysis** — Upload, classify, and AI-analyse orthopaedic X-rays
- **Research Module** — Submission workflows, reference datasets, and de-identified data access
- **Academy** — AI-generated educational case studies with expert review
- **Clinical Reviews** — Radiologist and orthopaedic expert review workflows
- **RBAC & Security** — Role-based access control, password hashing, audit logging, and consent management
- **ML Model Registry** — Track and version AI/ML models used for analysis

### Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12+, FastAPI |
| Database | PostgreSQL, SQLAlchemy 2.0, Alembic |
| Auth | JWT (HS256), bcrypt password hashing |
| Validation | Pydantic v2 |
| Testing | pytest |

### Quick Start

```bash
# 1. Clone
git clone https://github.com/ojaswiniii07-ai/Veyra.git
cd Veyra

# 2. Create virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/macOS

# 3. Install dependencies
pip install fastapi uvicorn sqlalchemy[asyncio] psycopg2-binary alembic pydantic python-jose[cryptography] passlib[bcrypt] python-multipart python-dotenv

# 4. Configure environment
cp .env.example .env
# Edit .env with your PostgreSQL credentials

# 5. Run migrations
alembic upgrade head

# 6. Start the server
uvicorn app.main:app --reload --port 8000
```

### API Groups

| Endpoint | Description |
|----------|-------------|
| `/api/v1/patients` | Patient registration and metadata |
| `/api/v1/xrays` | X-ray upload and management |
| `/api/v1/research/submissions` | Research submission workflows |
| `/api/v1/research/datasets` | Reference dataset management |
| `/api/v1/analyses` | AI analysis records |
| `/api/v1/academy/cases` | Educational case studies |
| `/api/v1/academy/references` | Academy reference materials |
| `/api/v1/clinical/reviews` | Clinical expert reviews |
| `/api/v1/models` | ML model registry |
| `/api/v1/admin/audit-logs` | Audit log access (admin only) |

### Testing

```bash
# Run all tests (uses SQLite in-memory — no PostgreSQL required)
python -m pytest tests/ -v
```

### Backend Project Structure

```
veyra/
├── app/
│   ├── main.py              # FastAPI application entry point
│   ├── database.py          # Database engine and session config
│   ├── models/              # SQLAlchemy ORM models
│   ├── schemas/             # Pydantic request/response schemas
│   ├── crud/                # Data access layer (CRUD operations)
│   ├── services/            # Business logic layer
│   └── routers/             # API route handlers
├── alembic/                 # Database migration scripts
├── database/                # SQL schema files
├── tests/                   # pytest test suite
├── alembic.ini              # Alembic configuration
└── .env                     # Environment variables (not committed)
```

### Security

- Role-based access control (RBAC) with six roles: `patient`, `researcher`, `medical_student`, `doctor`, `radiologist`, `administrator`
- bcrypt password hashing
- JWT token authentication
- Append-only audit logging
- Consent tracking with withdrawal handling
- De-identification for research data
- Parameterised database queries (SQLAlchemy ORM)

---

## ML Research & Inference Pipeline

### ML layout and local settings

- `ml/notebooks/` holds the source notebooks; `ml/scripts/` holds their generated Python exports. Edit the notebooks rather than the exports. The old `notebooks/` and `scripts/` paths are relative symlinks, so existing commands, exports and `from scripts.pipeline import analyze` still work without a second copy.
- Keep `data/`, `meta/private/`, `runs/`, `reports/`, `weights/` and `.venv/` at the checkout root. `.gitignore` excludes local settings, raw data, checkpoints, caches and private or generated reports; the aggregate bakeoff table and the Kaggle handoff guide are exceptions.
- On a new checkout, copy `env.example` (or `.env.example`) to `.env` and set `VEYRA` to the **absolute checkout root**, not `ml/`. All `.env*` names are ignored, including local examples. The file holds settings, not datasets or model files. Leave `VEYRA_REMAINING_MINUTES` unset unless you know the actual budget. The explanation module loads private settings through `python-dotenv`; never display them.

### Frozen evaluation and split protocol

- **Current release: `data/splits_v2.csv`.** Kaggle train/validation are split by whole transform-invariant 16×16 pHash ≤28 **or** frozen ConvNeXt-Tiny cosine >.980 components, not patient IDs. Quarantine entire development components with any direct sealed-test link. Never remove test cases. Prior `data/splits_v1.csv`, `data/splits.csv` (identical archive alias), `data/geometry.csv` and legacy 5-fold assignments are immutable; v1 results are not v2 holdout results.
- `00_common.SPLITS_VERSION` defaults to `v2` (fresh-kernel override `VEYRA_SPLITS_VERSION=v1` **for explicit historical reproduction only**). Current notebooks use verified `development_v2.csv` and `external_v2.csv` projections. They never need sealed labels. Only guarded `09_evaluate` may read joint manifests or test pixels. The separate 02b protection pass makes hashes/frozen embeddings only; manifest publication preserves original sealed columns byte-for-byte. Neither authorizes scoring. Only Kaggle train is for fitting; validation recall at ≥90% specificity selects checkpoints. No selection/fitting on Mendeley `Orginal`; `Augmented` is excluded.
- [Current tables and approval status](PROJECT_STATE.md) · [Progress report](reports/progress_report.md) · [V2 evidence](reports/regroup_v2/results.json). **Await approval before training.** Regenerate the release with `.venv/bin/papermill ml/notebooks/02b_regroup_splits.ipynb runs/out/02b-regroup-replay.ipynb -k veyra`; cached replay does not reopen test pixels. For a no-training data check run `04_train_cls` or `05_compare_variants` with `-p SPLIT_CHECK_ONLY True`. V2 run names are isolated from archived checkpoints. Older tables and example runs elsewhere in this README are historical unless explicitly marked split v2.
- **`09_evaluate.ipynb`: bootstrap by `group_id`, never by image.** Resample whole groups with replacement, include every member with draw multiplicity, and freeze the model and thresholds before evaluation. Log seed, replicate count, group and image denominators, decode failures and percentile intervals. Apply the same cluster rule to Mendeley subtype recall. The tuning-complete guard defaults to false. Real evaluation additionally requires a frozen validation-selected, non-smoke bundle and an exclusive once-only claim.
- `ml/notebooks/00_common.ipynb` is the source of truth for model pixels (`load_gray`, `preprocess_eval`, `preprocess_train`, `to_tensor`), quality flags, named presets and `save_cfg`/`load_cfg`. Model pixels are EXIF-upright, high-depth luminance is rescaled, transparency is composited on black, and ambiguous polarity stays unchanged. Only the historical pHash/probe reader `decode_gray` retains native release-v1 pixels; both use the same JPEG-only tolerance and restore Pillow’s setting. No reindexing, resplitting or sealed access is needed. `10_export.ipynb` generates backend copies.

### Running the notebooks

From the Veyra root: activate the project venv, load the local settings, and make the output directory. Each command starts a fresh kernel. Ordinary Jupyter **Restart Kernel and Run All Cells** is equivalent. Input notebooks retain compact outputs; executed Papermill copies and their parameter provenance go under `runs/out/`. The project kernel is named `veyra`; on a *new* machine, register its environment with `python -m ipykernel install --user --name veyra --display-name 'Veyra (.venv)'`. When launching a notebook that uses `%run ./00_common.ipynb`, pass `--cwd "$VEYRA/ml/notebooks"` to set the kernel working directory explicitly.

```sh
source .venv/bin/activate
set -a; . ./.env; set +a
mkdir -p runs/out
papermill ml/notebooks/00_common.ipynb         runs/out/00.ipynb
papermill ml/notebooks/01_build_index.ipynb    runs/out/01.ipynb
papermill ml/notebooks/02_make_splits.ipynb    runs/out/02.ipynb -p FOLDS 5
papermill ml/notebooks/03_shortcut_checks.ipynb runs/out/03.ipynb
papermill ml/notebooks/03b_border_inspect.ipynb runs/out/03b-train.ipynb -k veyra -p SMOKE False -p SEED 42
papermill ml/notebooks/04_train_cls.ipynb      runs/out/04.ipynb -p BACKBONE efficientnet_b0 -p SMOKE True
papermill ml/notebooks/05_compare_variants.ipynb runs/out/05.ipynb -p SMOKE True
papermill ml/notebooks/10_export.ipynb         runs/out/10.ipynb
papermill ml/notebooks/08_pipeline.ipynb       runs/out/08.ipynb
papermill ml/notebooks/09_evaluate.ipynb       runs/out/09-locked.ipynb
```

**The last command should fail with `PermissionError`, before reading the sealed roster.** Do not unlock it just to get a green run. A separate, empty-data fixture was used to exercise all evaluation cells; its executed copy is `runs/out/09-fixture.ipynb`. It is not a test-set result.

Historical replay and training command reference (not authorization to run; smoke remains the default):

```sh
papermill ml/notebooks/01_build_index.ipynb runs/out/01-release.ipynb -p SMOKE False
papermill ml/notebooks/02_make_splits.ipynb runs/out/02-release.ipynb -p SMOKE False -p FOLDS 5
papermill ml/notebooks/03_shortcut_checks.ipynb runs/out/03-release.ipynb -p SMOKE False
papermill ml/notebooks/04_train_cls.ipynb runs/out/04-staged-full.ipynb -p BACKBONE efficientnet_b0 -p SMOKE False -p NAME eff_b0_A_full
# Explicit full run only; the preset names resolve in common:
papermill ml/notebooks/05_compare_variants.ipynb runs/out/05-full.ipynb -p SMOKE False -p EPOCHS 6 -p MAX_MINUTES 25 -p VARIANTS_CONFIRMED True
# Final evaluation only, after the owner freezes tuning and provisions weights/frozen/bundle.json:
papermill ml/notebooks/09_evaluate.ipynb runs/out/09-final.ipynb -p SMOKE False -p I_AM_DONE_TUNING True
```

All notebooks default to **`SEED = 42`**. `03b_border_inspect.ipynb` is the decision-facing, **assigned-train-only** framing audit. It writes the [full illustrated report](reports/border_inspect/report.md), class means, signed difference, four side profiles, 16 examples per label, every native file size and aspect ratio, and per-image heuristic flags. The older `03_border_inspect.ipynb` is a historical train/val contact sheet, not an input to this analysis.

For a no-training parity replay, run `02_make_splits.ipynb` and `03_shortcut_checks.ipynb` with `-p SMOKE False -p SEED 42 -p PARITY_ONLY True`. These modes never rewrite the manifests or prior experiment outputs. `02` reassigns from development metadata in memory; `03` uses only cached features and the already selected checkpoints. [Parity and restart report](reports/notebook_parity_seed42/report.md) · [Split proof](reports/notebook_parity_seed42/split.json) · [probe proof](reports/notebook_parity_seed42/probes.json) · [pause/resume hashes](reports/notebook_parity_seed42/pause_resume.json).

To exercise a short pause: run `03b` in smoke mode with a new `RUN_ID`, `-p BLOCK_SIZE 32 -p PAUSE_AFTER_BLOCKS 1`. Rerun the same cohort and `RUN_ID` with `-p PAUSE_AFTER_BLOCKS 0`; completed blocks are validated and reused. An independent `RUN_ID` verifies an uninterrupted control. Partial runs publish no final figures or class rates.

`02` in full mode writes development-only and external-only projections. Its default `FOLDS=0` leaves the five-fold alternative untouched. Seed **42** preserves the published split. `01` refuses changed inputs instead of redoing the sealed leakage screen; this is a reproduction of the pinned data release, not an indexer for a new dataset.

`04` now uses **timm** and the staged EMA protocol below. The following torchvision timing/checkpoint details describe legacy `05` and historical `04` artifacts only. Per-epoch seconds include image preprocessing, training, validation and device synchronization, not checkpoint serialization, bootstrap or external reporting. `last.pt` records the batch cursor and optimizer on a clean time limit; `epoch-NNN.pt` and `best.pt` refer only to completed epochs. Rerun with `RESUME=True` (default). A completed run is not silently retrained. Use a new `RUN_NAME` if you change its cohort, seed or preprocessing. GPU warm-up can make one-epoch timings incomparable. In `05`, each invocation uses at most `MAX_MINUTES` per variant, and a persistent per-variant ledger imposes a **25-minute total ceiling across resumes**, including reporting. A safe stop may take one in-flight batch and an atomic checkpoint write. A reserved interval interrupted by a dead kernel is charged conservatively; restarting does not grant a fresh budget.

`05` uses the same Kaggle cohort, initial weights, seed, order and optimizer for A/B/C. It commits validation-only checkpoint/threshold selection before requesting external data; smoke never selects a winner. The confirmed A/B/C presets live only in `00_common`; v2 uses new run names. Previous `runs/compare-variants-smoke` timings and checkpoints belong to obsolete provisional transforms, not these recipes. `PREP_ONLY=True` in `04` or `05` verifies both transform routes without training or evaluating external images. External intervals are positive-case recall only, overall and by subtype, with whole-group resampling. No specificity or AUROC is estimated from Mendeley.

`08_pipeline.ipynb` is the source of truth for `ml/scripts/pipeline.py`; `10_export.ipynb` exports `ml/scripts/config.py` and `ml/scripts/prep.py` from tagged cells in `00_common.ipynb` using nbconvert. All new Python workflows belong in `ml/notebooks/`; these three generated backend modules are the only exceptions. `from ml.scripts.pipeline import analyze` fails closed with `status='not_ready'` without a real frozen bundle. The synthetic API fixture is not a trained or validated deployment model. No annotated detector or frozen ensemble is supplied by this stage.

### Preprocessing presets and visual check

`get_preset("A0" | "A" | "B" | "C" | "D")` returns an immutable `PrepConfig`. A0 uses grayscale without CLAHE; A enables native CLAHE (clip 2.0, grid 8×8). B removes 10% from **each** native edge before CLAHE during both training and evaluation. C shares A’s exact evaluation bytes; training additionally drops the outer 10% with probability 0.5 and takes a random resized crop of 60–100% of native area, preserving aspect ratio. All training presets use the same bounded light augmentation; there is no vertical flip. `to_tensor` applies ImageNet channel scaling after the 224×224 RGB pixel transform. Pass a local seed or `random.Random` via `rng=` to reproduce a training draw.

A conservative display heuristic inverts only if at least 75% of the outer 5% rim is at least 190/255 and its median is at least 35 brighter than the central-half median. `quality_report` records brightness, contrast, Laplacian variance and `low_quality` reasons; it does not diagnose or automatically exclude images. See the notebook for the fixed thresholds. `save_cfg(cfg, directory)` and `load_cfg(directory)` use `prep_config.json`; version-matched backend inference always uses the evaluation path.

From the project root, run the gallery and all decoder, deterministic-evaluation, and config round-trip checks:

```sh
PYTORCH_ENABLE_MPS_FALLBACK=1 .venv/bin/papermill ml/notebooks/00_common.ipynb runs/out/00-preprocessing.ipynb -k veyra -p SMOKE True -p SEED 42
```

[Before/after gallery](reports/preprocessing_presets.png) · [Verification, configs and sample provenance](runs/preprocessing-v2/seed-42/). The Mendeley C-train tile is a visual demonstration only, not a training input. Loading common from another notebook never opens this gallery’s data.

#### Native geometry and preset D

[`data/geometry.csv`](data/geometry.csv) contains exactly one metadata row in the original released joint-manifest order. Nothing in the index or original images is reordered or changed. `clean_stratum = is_native_224 AND NOT has_black_padding`. `03b` and D use the same rule: consecutive edge scanlines, each ≥95% pixels ≤12/255, covering ≥ceil(10% of that dimension), and ≥25% of the central half >32/255. See the [clean image and distinct-group counts](reports/geometry_clean_counts.csv) and [coverage / cache receipt](runs/geometry-v1/receipt.json). Group support counts a group once if it has any clean image. These are descriptive fields, not selection evidence.

A0/A/B/C explicitly record `resize_mode: letterbox` and preserve their previous pixels. D removes only qualifying native dark strips, directly stretches to 224×224, then applies CLAHE. During training only, both classes receive A's light augmentation, random down/up blur (p=.30, linear scale .50–1), centered aspect jitter (.85–1.15) and an independent one-sided bar (p=.20, depth 5–15%). D removes *added letterbox* cues but cannot remove every acquisition cue. [Seven before/after pairs](reports/geometry_d/before_after.png) · [Samples, seeds, crop boxes and individual PNGs](reports/geometry_d/samples.json) · [All preset self-tests](runs/preprocessing-v2/seed-42/verification.json).

```sh
# Only if a geometry cache needs to be prepared for this authorized frozen release.
# A completed cache is verified without opening the joint manifest or any source image.
PYTORCH_ENABLE_MPS_FALLBACK=1 .venv/bin/papermill ml/notebooks/09_evaluate.ipynb runs/out/09-geometry-only.ipynb -k veyra -p SMOKE False -p SEED 42 -p GEOMETRY_METADATA_ONLY True
# Normal full self-test, counts and galleries. Does NOT open test pixels.
PYTORCH_ENABLE_MPS_FALLBACK=1 .venv/bin/papermill ml/notebooks/00_common.ipynb runs/out/00-geometry-D.ipynb -k veyra -p SMOKE False -p SEED 42
```

The metadata-only branch forbids `I_AM_DONE_TUNING=True`; it cannot run inference or create the once-only model evaluation claim. Mendeley `Augmented` is never a geometry or gallery input. The single Mendeley `Orginal` D example is eval-view illustration only.

#### Staged single-classifier training (`04`)

`04_train_cls.ipynb` supersedes the old single-classifier workflow; there is no hand-maintained `train_cls.py`. Its source of split assignments is the hash-verified `data/development.csv` projection of `data/splits.csv`, joined to cached geometry only for those paths. No test or Mendeley pixels are read. A single spawn-based DataLoader uses two CPU workers by default and the model transforms generated by `10_export.ipynb` from `00_common.ipynb`.

* Default smoke: EfficientNet-B0, preset A, `SEED=42`, **160 train + 40 validation**, one epoch training just the head. On a fresh checkout the default name is `eff_b0_A`; if that name contains the historical v1 checkpoint, the notebook prints the v2 destination (`runs/ema_v2_eff_smoke/`) and leaves v1 intact. Use a **new NAME** for a different schedule. `STAGES` is a count; zero epoch counts skip stages. Stage 2 opens the final two residual blocks plus projection/head, stage 3 the entire backbone. Importing `00_common` does not fit a model.
* Fix stage-1 head LR 1e-3; stage-2 head LR `BASE_LR=2e-4` with per-block ×0.7; stage-3 head LR 5e-5 with ×0.75. AdamW (wd .05), clip norm 1, smoothed BCE (.05), cosine by stage, inverse-frequency weighted replacement sampling; FP32 on MPS, AMP only on CUDA. All `04` backbones use parameter EMA with `min(.999,(1+step)/(10+step))` (successful updates, starting at 1, continuous across stages/resumes). Copy online buffers including BatchNorm state after each update. Online and EMA both validate in eval mode on the same tensors. OOM retries from the last committed state with half the batch, never with a half-applied optimizer update.
* `best.pt` holds the EMA selected on **full** validation recall at specificity ≥90% (earliest tie). `last.pt` also contains the online model, optimizer, AMP state and batch cursor for resume. `log.csv` reports full and clean empirical ROC operating points, F1 at probability .5 and smoothed BCE. `val_preds.npz` contains best-EMA original-view logits, binary labels, group IDs, relative paths and clean flags. `metrics.json` contains 1,000 group-bootstrap 95% intervals, shortcut warnings and effective batch. These are not calibrated or clinical estimates.
* `training_steps.csv` records the first 300 actual minibatch losses and training-batch AUROCs (or all steps of shorter runs). Each `epoch-NNN-preds.npz` retains both models’ validation logits; `epoch-NNN-checks.json` records tensor moments, optimizer coverage, head changes and buffer/eval checks. `log.csv` contains paired group-bootstrap validation AUROC intervals and training-group BCE intervals per epoch. V1 remains readable for inference, not for v2 training resume.
* In a notebook that loaded `00_common`, use `m=load_model(run_dir)` then `m.predict(images, tta=True)` or `predict(images, tta=True)`. Output is sigmoid of the mean original/hflip logits. Use `tta=False` for comparison to validation predictions.

```sh
.venv/bin/papermill ml/notebooks/04_train_cls.ipynb runs/out/04-staged-smoke.ipynb -k veyra
.venv/bin/papermill ml/notebooks/04_train_cls.ipynb runs/out/04-staged-full.ipynb -k veyra -p SMOKE False -p NAME eff_b0_A_full
# Reproduce the original all-unfrozen benchmark with the corrected EMA. Do not overwrite v1 runs.
.venv/bin/papermill ml/notebooks/04_train_cls.ipynb runs/out/04-ema-v2-eff-match-s3.ipynb -k veyra -p SMOKE False -p EPOCHS_PER_STAGE 0,0,1 -p NAME ema_v2_eff_match_s3 -p BATCH 32
.venv/bin/papermill ml/notebooks/04_train_cls.ipynb runs/out/04-ema-v2-conv-match-s3.ipynb -k veyra -p SMOKE False -p BACKBONE convnext_tiny -p EPOCHS_PER_STAGE 0,0,1 -p NAME ema_v2_conv_match_s3 -p BATCH 16
# Separate full 1/1/1 investigation; compile the report from already-saved results without training or opening images.
.venv/bin/papermill ml/notebooks/04_train_cls.ipynb runs/out/04-ema-v2-full.ipynb -k veyra -p SMOKE False -p EPOCHS_PER_STAGE 1,1,1 -p NAME ema_v2_eff_111_A
.venv/bin/papermill ml/notebooks/04_train_cls.ipynb runs/out/04-ema-v2-report.ipynb -k veyra -p REPORT_ONLY True
```

[EMA diagnosis and per-epoch 95% intervals](reports/ema_debug/report.md) · [v2 hard-kill/resume proof](reports/ema_debug/kill_resume.json) · [historical v1 interruption proof](reports/staged_classifier/kill_resume.json). `MAX_MINUTES` is per invocation; a paused run resumes under the same NAME, and incompatible configs cannot overwrite existing results.

#### Rotation-robust split candidates (`02c`; not an active release)

[`02c_regroup_v3.ipynb`](ml/notebooks/02c_regroup_v3.ipynb) compares **all** S = 0.95, 0.97, 0.98 on the original 8,913-image development pool. It uses the maximum over every pair of 24 median-masked orientation embeddings, the undirected union of top-5 links and all v2 links, and capped agglomerative groups which cannot break a v2 component. Only 09 can screen sealed data. Inspect the [gate report](reports/regroup_v3/summary.md), [component cuts](reports/regroup_v3/agglomerative_cuts.json), and [removal counts](reports/regroup_v3/removal.csv). If any setting removes **more than 45%**, there is no new split or real v3 validation result. If all pass, `data/splits_v3.csv` distinguishes the three candidates by `similarity_threshold`; no threshold is selected and the active reader remains v2.

```sh
HF_HUB_OFFLINE=1 VEYRA_SPLITS_VERSION=v2 .venv/bin/papermill ml/notebooks/02c_regroup_v3.ipynb runs/out/02c-regroup-v3-smoke.ipynb -k veyra -p SMOKE True --no-progress-bar
HF_HUB_OFFLINE=1 VEYRA_SPLITS_VERSION=v2 .venv/bin/papermill ml/notebooks/02c_regroup_v3.ipynb runs/out/02c-regroup-v3-full.ipynb -k veyra --no-progress-bar
```

Each checked development feature tile is resumable. A completed sealed-screen receipt is reused without opening sealed pixels again. Neither command scores the test or changes v1/v2.

---

## License

Private — All rights reserved.
