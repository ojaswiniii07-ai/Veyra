"""Research workspace adapter. Privacy and persistence live here, not in the ML notebooks."""
import ast
import asyncio
import json
import os
import uuid
from datetime import timezone
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.crud.xray import create_xray_record
from app.models.ai_analysis import AIAnalysis
from app.models.enums import ImageCategory, ImageFormat, ImageSource, ProcessingStatus
from app.models.xray import Xray
from app.services.storage import storage_service
from app.services.workspace_image import sanitize_image
from ml.scripts import llm_report

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = 'veyra-research-workspace-v1'
MODEL = 'veyra-frozen-image-pipeline'
MAX_BYTES = 12 * 1024 * 1024
MAX_PIXELS = 12_000_000
IMAGE_TYPES = {'image/png': ('PNG', ImageFormat.PNG), 'image/jpeg': ('JPEG', ImageFormat.JPEG)}


def provenance(version, validation_status):
    # A legacy archive without evaluation evidence is never presented as sealed-test evaluated.
    status = 'sealed_test_evaluated' if validation_status == 'sealed_test_evaluated' else 'development_only'
    return {'model_version': version, 'test_model': bool(version and version.startswith('veyra-test')),
            'validation_status': status if version else None}


def _pipeline():
    # The pipeline's project root is explicit; a server does not need any research datasets.
    os.environ.setdefault('VEYRA', str(ROOT))
    from ml.scripts import pipeline
    return pipeline


def _bundle():
    try:
        # On a no-release checkout, even a cold status request need not import Torch.
        if not (settings.BUNDLE_DIR / 'bundle.json').is_file():
            raise FileNotFoundError
        return _pipeline().frozen_bundle(settings.BUNDLE_DIR)
    except FileNotFoundError:
        raise HTTPException(503, 'Frozen model bundle missing. No prediction was made.') from None
    except Exception:
        raise HTTPException(503, 'Frozen model or inference runtime unavailable. No prediction was made.') from None


def predict(data: bytes):
    release = _bundle()  # one validated manifest/config/adapter snapshot for both inference and provenance
    manifest, _, _ = release
    try:
        result = _pipeline().analyze_loaded(data, release, include_heatmap=False)
        if result.get('status') != 'ok':
            raise ValueError('inference unavailable')
        prediction = llm_report.sanitize(result)
        if prediction['decision'] == 'unknown' or prediction['probability'] is None:
            raise ValueError('incomplete output')
        # Local provenance is from the validated snapshot, not the narrower external-wire allowlist.
        prediction.update(provenance(manifest['model_version'], manifest.get('validation_status')))
        return prediction, manifest['adapter_sha256']
    except Exception:
        raise HTTPException(503, 'The frozen predictor did not return a usable result. Nothing was saved.',
                            headers={'X-Model-Version': manifest['model_version']}) from None


def predict_upload(data: bytes, mime: str):
    clean = sanitize_image(data, mime, max_pixels=MAX_PIXELS, max_bytes=MAX_BYTES)
    prediction, digest = predict(clean)
    return clean, prediction, digest


def _notebook_live_enabled() -> bool:
    """Require one unambiguous saved literal in the parameters cell; never run notebook code."""
    try:
        nb = json.loads((ROOT / 'ml/notebooks/12_llm_report.ipynb').read_text(encoding='utf-8'))
        cells = [c for c in nb['cells'] if c['cell_type'] == 'code'
                 and isinstance(tags := c.get('metadata', {}).get('tags', []), list) and 'parameters' in tags]
        if len(cells) != 1:
            return False
        source = cells[0]['source']
        if isinstance(source, list):
            source = ''.join(source)
        if not isinstance(source, str) or len(source) > 16_384:
            return False
        flags = []
        for node in ast.parse(source).body:
            # Accept declarative parameters only. Do not guess what a branch, import,
            # function call or later reassignment might do to a seemingly literal opt-in.
            if not (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)):
                return False
            ast.literal_eval(node.value)  # rejects executable/dynamic values, never executes Python
            if node.targets[0].id == 'LIVE_TEST':
                flags.append(isinstance(node.value, ast.Constant) and node.value.value is True)
        return flags == [True]
    except (OSError, ValueError, SyntaxError, KeyError, TypeError, AttributeError, RecursionError):
        return False


def live_allowed() -> bool:
    """Deployment and notebook consent gates (not a claim about provider configuration)."""
    return settings.LIVE_EXPLANATIONS is True and _notebook_live_enabled()


def provider_gates() -> tuple[bool, bool]:
    """Local configuration only. Never create a client, probe a key or expose a configured value."""
    # key_present loads the same server environment used by explain. Only inspect the resolved
    # model after that load; the helper maps its historical Gemma alias to the locked free route.
    try:
        key = llm_report.key_present() and bool(os.environ.get('OPENROUTER_API_KEY', '').strip())
    except Exception:
        key = False
    try:
        free_route = llm_report._model(None) == llm_report.DEFAULT_MODEL
    except Exception:
        free_route = False
    return key, free_route


def live_readiness(*, model_ready: bool, database_ready: bool, storage_ready: bool) -> dict:
    """Safe operator-facing details, without credentials, paths, raw settings or provider I/O."""
    server, notebook = settings.LIVE_EXPLANATIONS is True, _notebook_live_enabled()
    key, route = provider_gates()
    checks = ((model_ready, 'A validated frozen model is required.'),
              (database_ready, 'The research database is unavailable.'),
              (storage_ready, 'Private local storage is not configured.'),
              (server, 'Server opt-in is off.'),
              (notebook, 'The saved notebook switch is not LIVE_TEST=True.'),
              (key, 'No OpenRouter API key could be confirmed on the server.'),
              (route, 'The configured model is not the free Gemma 4 route.'))
    return {'server_enabled': server, 'notebook_enabled': notebook, 'key_present': key,
            'free_route_configured': route, 'blockers': [note for ready, note in checks if not ready]}


async def make_explanation(prediction, requested=False):
    prediction = llm_report.sanitize(prediction)  # no private image, local provenance extras, or identifiers
    if (requested and prediction['decision'] in ('fracture_suspected', 'no_fracture_detected', 'uncertain_review')
            and prediction['probability'] is not None and await asyncio.to_thread(live_allowed)):
        try:
            # explain independently rechecks its free route/key before constructing a client.
            report = await asyncio.wait_for(asyncio.to_thread(llm_report.explain, prediction, deadline_s=10), timeout=12)
            # A template may carry the *attempted* model name. Attribute text only to
            # the locked free route after its generated response passed validation.
            if (report.get('source') == 'llm' and report.get('model') == llm_report.DEFAULT_MODEL
                    and llm_report.validate(report['text'], prediction)):
                return {'text': report['text'], 'source': 'llm', 'model': report['model'],
                        'disclaimer': llm_report.DISCLAIMER}
        except Exception:
            pass  # Never return or log provider errors or credentials.
    report = llm_report.template_only(prediction)
    return {'text': report['text'], 'source': 'template', 'model': None, 'disclaimer': report['disclaimer']}


def as_utc(value):
    # SQLite returns a naive UTC timestamp; PostgreSQL returns an aware session-local timestamp.
    return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)


def public_report(row):
    created = as_utc(row.created_at)
    origin = provenance(row.model_version, row.findings.get('validation_status'))
    return {'id': row.id, 'xray_id': row.xray_id, 'created_at': created, 'research_only': True, **origin,
            'prediction': {**row.findings['prediction'], **origin}, 'explanation': row.findings['explanation']}


def save(db: Session, actor: uuid.UUID, data: bytes, content_type: str, prediction: dict, digest: str, explanation: dict):
    """Publish both rows in one transaction. Only a successful run may retain an image."""
    stored_object = None
    try:
        if storage_service.provider != 'local':
            raise HTTPException(503, 'Private local object storage is not configured for this workspace.')
        fmt = IMAGE_TYPES[content_type][1]
        image = create_xray_record(db, None, ImageCategory.RESEARCH, ImageSource.EXTERNAL_IMPORT,
                                   'unspecified', 'unspecified', fmt, data, 'study.' + fmt.value,
                                   {'workflow': WORKFLOW, 'workspace_owner': str(actor)}, str(actor), commit=False)
        stored_object = image.storage_bucket, image.object_key
        origin = provenance(prediction['model_version'], prediction['validation_status'])
        row = AIAnalysis(id=uuid.uuid4(), xray=image, model_name=MODEL, model_version=origin['model_version'],
                         status=ProcessingStatus.COMPLETED, predicted_fracture_class=prediction['decision'],
                         bounding_boxes=prediction['findings'], findings={'workflow': WORKFLOW, 'adapter_sha256': digest,
                         **origin, 'prediction': prediction, 'explanation': explanation})
        db.add(row)
        db.flush()
        view = public_report(row)
        db.commit()
        return view
    except Exception:
        db.rollback()
        if stored_object is not None:
            storage_service.discard_new_object(*stored_object)
        raise HTTPException(503, 'Could not save the research report to private storage and the database.') from None


def owned_reports(actor, *columns):
    return (select(*(columns or (AIAnalysis,))).join(Xray, Xray.id == AIAnalysis.xray_id)
            .where(AIAnalysis.model_name == MODEL, Xray.image_metadata['workflow'].as_string() == WORKFLOW,
                   Xray.image_metadata['workspace_owner'].as_string() == str(actor),
                   AIAnalysis.findings['workflow'].as_string() == WORKFLOW))
