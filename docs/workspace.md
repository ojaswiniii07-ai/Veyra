# Integrated research workspace

## Start locally

From the checkout root, in the existing ML environment:

```sh
.venv/bin/python -m pip install -r requirements.txt
npm --prefix frontend ci   # once, for the full React UI
./bin/veyra-local
```

Open **http://127.0.0.1:8000/clinical**. React, FastAPI, private storage, and the database use one browser origin. The launcher builds the installed frontend before starting the API; it never installs npm packages at launch. Without a connected build, the server redirects to the no-Node workspace at `/ui/`. To choose another port: `PORT=8765 ./bin/veyra-local`. Stop a foreground run with Ctrl-C. The launcher binds to loopback, disables forwarded headers, and migrates **only** `.local/veyra/workspace.sqlite3`. Uploads go to `.local/veyra/objects/`. `VEYRA_LOCAL_DIR` selects a different private state directory. It deliberately overrides `DATABASE_URL` instead of migrating an unrelated database. No cloud account or provider key is needed. Do not forward the local development port or use it for patient care.

For frontend development, start the launcher and run `npm --prefix frontend run dev` in a second terminal. Open the localhost address Vite prints. Its `/api/` proxy preserves the browser host/origin and targets port 8000 (`VEYRA_DEV_API_PORT` overrides it). The production bundle uses `/api/v1`; installations with another API prefix automatically use the lightweight workspace.

## What the workspace does

1. **Analyze and save** checks availability on every valid click. The button stays usable when a model is missing: it explains what is unavailable and keeps the selected image and consent on the device. No upload or save is attempted until the database, private storage and validated frozen model are ready. The API independently returns **503** if the release is missing or invalid; existing saved reports remain readable.
2. Select an authorized, **already de-identified** PNG or JPEG; confirm the disclosure. You can choose the image even while the API is unavailable, and rechecking does not discard the selection. Only **Analyze and save** sends image bytes to the same-origin API, not to a model provider. The server checks actual format, frame count, size (12 MiB), dimensions (12 megapixels) and text/EXIF metadata. These checks cannot remove identifiers burned into pixels; de-identification is the uploader's responsibility. DICOM and clinical uploads are out of scope for this page.
3. The backend obtains one checksum-validated release snapshot with `pipeline.frozen_bundle(...)` and calls `pipeline.analyze_loaded(..., include_heatmap=False)`. The immutable adapter is cached per process. Validation and model work run outside the HTTP event loop; at most two uploads are in flight per worker. It stores the real decision, rounded score, quality/domain flags and estimated boxes, not the full heatmap. It links a generated-name private image in `xrays` to its report in `ai_analyses`; both rows commit together. Database failures roll back and discard the newly written file. Original filenames are not stored. No training or threshold fitting happens in this flow.
4. The saved report shows **Model data** first: the research decision, score (when usable), flags, estimated findings and the saved prediction JSON. Then it shows the plain-language explanation. **Gemma 4 explanation** is used only for validated `llm` text recorded with `model: "google/gemma-4-31b-it:free"`. A local template is explicitly labelled; an older AI report without a recorded model is not retroactively attributed to Gemma. The clinician-review disclaimer stays visible. Reopening an owner-scoped report reads the saved data, not a new prediction or generation. Hashed JS/CSS may be cached; private API responses are never cached. Existing `POST /api/v1/analyses` remains manual record entry, **not** server inference.

On `/clinical` and `/ui/`, **Estimated regions on the submitted image** outlines a region only when the just-saved `fracture_suspected` prediction supplies a usable weak-saliency box. The browser draws each saved `heatmap` box (normalized left/top/right/bottom, measured from the oriented image's top left) on the exact file sent in that request. These outlines show where the model responded; they do **not** establish a fracture or identify anatomy. A report without a usable box shows no mark. Opening history never reloads the underlying image, even if a file with the same name is selected. Changing the file or leaving the report clears the illustration. The React form can also download the saved text or the displayed illustration as a labeled PNG; neither export sends another request.

### Frozen release and explanations

Supply the existing approved release at `weights/frozen/bundle.json` **and its matching checksum-verified TorchScript adapter**, or point `VEYRA_FROZEN_BUNDLE` to the release directory before launch. Only the pipeline's existing non-smoke, validation-calibrated release format is accepted. No arbitrary weights, synthetic outputs or demo scores are substituted when it is missing.

The default is a deterministic local explanation. For an optional **Gemma 4 explanation**, the server must first produce a prediction from a validated frozen release. The operator must authorize external use and all of the following must hold:

- Enable this checkout's server gate with `VEYRA_LIVE_EXPLANATIONS=1` in the **server-only root `.env`**, or run `VEYRA_LIVE_EXPLANATIONS=1 ./bin/veyra-local` for one launch. The launcher honors an explicit shell value first (including `0` or an empty value to disable); with neither setting it stays off. Restart your launcher after changing the server flag. Do not put provider settings in the frontend.
- The notebook owner must explicitly save the literal `LIVE_TEST = True` in the tagged parameters cell of `ml/notebooks/12_llm_report.ipynb`. The app checks that cell for simple literal assignments; it never edits or executes the notebook. Missing, dynamic, or ambiguous switches stay off.
- Supply `OPENROUTER_API_KEY` server-side. `LLM_MODEL` can be unset or `google/gemma-4-31b-it:free`; the report helper's historical `google/gemma-4-31b-it` alias also resolves **only** to that free route. Other models disable live explanations; there is no paid fallback.
- Select the optional Gemma checkbox **for this upload**. Setting the server or notebook switch is not upload consent. Only the allowlisted prediction fields are sent to OpenRouter, never study pixels, filenames or IDs.

`GET /api/v1/analyze/status` returns `live_opt_in_available` plus nonsecret `live_explanation` flags and blockers. Both forms explain what is missing. These are local checks: storage is checked for local configuration, not by writing a file, and a configured key and route do **not** prove the credential is valid, the provider is online, or free quota is available. Without consent, or if generation or output validation fails, a successful analysis saves a **Local template explanation**, not Gemma text. The generation budget is 12 seconds, separate from image inference. No external call is needed to check readiness or run the tests below.

### API

- `GET /api/v1/analyze/status`: database/model/storage readiness and live-explanation availability.
- `POST /api/v1/analyze`: send **raw PNG or JPEG bytes**, `Content-Type: image/png` or `image/jpeg`, and `X-Veyra-Research: deidentified`. Optionally `X-Veyra-Explain: allow` subject to the gates above. Returns `201` with the report and a `Location` header. Validation returns `413`/`415`/`422`; missing model or storage/database failures return `503`.
- `GET /api/v1/analyze/history`: up to 20 recent workspace reports for the current operator. `GET /api/v1/analyze/{id}`: reopen by report ID. Only doctor/radiologist/admin roles can use the inference workspace.
- `GET /api/v1/session`: the role verified by the server and the access mode. `/signin` checks this endpoint; it never collects a password or assigns roles.
- `/academy` reads `GET /api/v1/academy/catalog` (published, approved, expert-reviewed summaries only) and `/api/v1/academy/references`. Static teaching illustrations are separate. `/patient` is an education guide, not an upload form.
- `GET /` returns service metadata to JSON clients and the React landing page to browsers when built; `/clinical` opens the research workflow directly. `/ui/` is always available. Swagger remains at `/docs`.

### PostgreSQL / separately managed deployments

SQLite is the local default **only in the launcher**. For a separately administered instance, provision a dedicated PostgreSQL database, configure `DATABASE_URL` (server-side), `VEYRA` (checkout root), `STORAGE_PROVIDER=local`, `LOCAL_STORAGE_DIR` (private filesystem), and mount the approved release. Run `.venv/bin/alembic upgrade head` against the **intended** database, then run `.venv/bin/uvicorn app.main:app --host 127.0.0.1 --no-proxy-headers --no-access-log`. The same ORM uses native JSONB on PostgreSQL and JSON on SQLite. Use the Alembic schema for this workflow; do not also apply the independent raw SQL baseline to that same database.

Without an explicit auth mode the authenticated endpoints deny access. Local mode is single-user development only, never a shared login. For a shared deployment, put the backend behind a private authenticated TLS reverse proxy. `VEYRA_AUTH_MODE=trusted-proxy` requires an upstream that verifies human identities, strips all incoming `X-User-*`/`X-Veyra-Proxy-Token` headers, then supplies verified roles/IDs and its own server-only `VEYRA_PROXY_TOKEN` (at least 32 characters). Use a separate strong `SECRET_KEY` for signed local storage URLs. No identity provider or public deployment is installed by this feature. Cloud storage adapters are not implemented in the workspace. Access controls, retention, backup and clinical validation need a separate review before use with sensitive records.

## Verify without a dataset or release weights

`.venv/bin/python -m pip install -r requirements-test.txt`. Run `.venv/bin/python -m pytest tests` for the platform suite. The workspace tests use a fresh disposable database and programmatically generated pixels. One test substitutes only the release loader with **test weights**; preprocessing, the Torch operation, decision policy, application code and database are real. This verifies wiring, not predictive accuracy.

Notebook equivalent (from the checkout root, in the project's notebook environment):
```sh
mkdir -p reports/full_stack
.venv/bin/papermill ml/notebooks/13_platform_integration.ipynb reports/full_stack/13-offline.ipynb --cwd "$PWD/ml/notebooks" -k veyra --no-progress-bar
```

Optional Chromium smoke test (requires Python `playwright`, a local Chromium/Chrome executable, and the built React app):
```sh
npm --prefix frontend run build
# Exercise both inline region views with generated images and mocked HTTP only:
.venv/bin/python frontend/tests/research_regions_browser.py --chrome /path/to/chrome
.venv/bin/python tests/browser_workspace_smoke.py --ui react --chrome /path/to/chrome --receipt reports/full_stack/react-browser-sqlite.json
# To also create and tear down a disposable PostgreSQL cluster (never uses DATABASE_URL):
.venv/bin/python tests/browser_workspace_smoke.py --ui react --pg-bin /path/to/postgresql/bin --chrome /path/to/chrome --receipt reports/full_stack/react-browser-postgres.json
```
The browser uploads a synthetic PNG, sees the source and disclaimer, restarts the test server without test weights, and reopens the saved report over a fresh connection. No release manifest is created by the tests. Reports and private local state are excluded from Git.

## Measure the connected path

```sh
.venv/bin/python tests/benchmark_workspace.py --samples 50 --receipt reports/full_stack/latency-connected-sqlite.json
.venv/bin/python tests/benchmark_workspace.py --samples 50 --pg-bin /path/to/postgresql/bin --receipt reports/full_stack/latency-connected-postgres.json
```

Each command warms 20 requests, then measures 50 sequential HTTP requests per operation: upload → image decoding/preprocessing → Torch test adapter → offline explanation → private file + SQL commit, a 20-row history query, and report reopen. Connections are on loopback and the database is disposable. Receipts contain median and p95 milliseconds. This is a measure of the integration on the test machine, **not** production inference latency, concurrent throughput, or clinical accuracy. Repeat with an approved release and representative authorized inputs before setting a service-level target.
