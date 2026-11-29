"""Local Gemma gates only: in-memory notebook, invented prediction, no pixels, SDK or sockets."""
import json
import runpy
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import dotenv
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, create_db_engine, get_db
from app.models import AIAnalysis
from app.routers.workspace import router
from app.services import workspace as service
from app.services.auth import get_current_user

API = '/api/v1/analyze'
HEADERS = {'Content-Type': 'image/png', 'X-Veyra-Research': 'deidentified'}
FAKE_KEY = 'inert-gemma-readiness-fixture'
FREE = 'google/gemma-4-31b-it:free'
RESULT = {'status': 'ok', 'decision': 'no_fracture_detected', 'probability': .123456,
          'quality_ok': True, 'filename': 'never-on-the-wire', 'study_id': 'discard-me'}


def notebook(source):
    return json.dumps({'cells': [{'cell_type': 'code', 'metadata': {'tags': ['parameters']}, 'source': source}]})


@pytest.mark.parametrize(('has_root', 'shell', 'file_value', 'expected'), [
    (True, None, '1', True), (True, '0', '1', False), (True, '', '1', False), (True, '1', '0', True),
    (True, None, 'true', False), (True, None, None, False), (False, None, '1', False), (False, '1', '0', True),
])
def test_server_setting_precedence_without_opening_any_dotenv(monkeypatch, has_root, shell, file_value, expected):
    # Exercise real python-dotenv precedence against an in-memory stream, including an ancestor's
    # attempted opt-in. The user's file is never inspected, opened, created or edited by this fixture.
    root = Path(__file__).resolve().parents[1]
    real_exists, real_load = Path.exists, dotenv.load_dotenv
    monkeypatch.setattr(Path, 'exists', lambda p: has_root if p == root / '.env' else real_exists(p))
    monkeypatch.delenv('PYTHON_DOTENV_DISABLED', raising=False)
    flag = 'VEYRA_LIVE_EXPLANATIONS'
    monkeypatch.setenv(flag, shell if shell is not None else 'fixture')  # restore even if dotenv supplies it later
    if shell is None:
        monkeypatch.delenv(flag)

    def memory_load(dotenv_path=None, **kwargs):
        assert dotenv_path == (root / '.env' if has_root else None)
        return real_load(stream=StringIO('' if file_value is None else f'{flag}={file_value}\n'), **kwargs)

    monkeypatch.setattr(dotenv, 'load_dotenv', memory_load)
    assert runpy.run_path(str(root / 'app' / 'config.py'))['settings'].LIVE_EXPLANATIONS is expected


@pytest.fixture
def offline(monkeypatch):
    root = MagicMock()
    read = root.__truediv__.return_value.read_text
    read.return_value = notebook(['SEED = 42\n', 'LIVE_TEST = True'])
    monkeypatch.setattr(service, 'ROOT', root)
    monkeypatch.setattr(settings, 'LIVE_EXPLANATIONS', True)
    monkeypatch.setenv('OPENROUTER_API_KEY', FAKE_KEY)
    monkeypatch.delenv('LLM_MODEL', raising=False)
    monkeypatch.setattr(service.llm_report, '_load_env', lambda: None)
    no_dispatch = Mock(side_effect=AssertionError('Offline checks must never construct a client or send a request'))
    for name in ('_cached_client', '_new_client', '_call'):
        monkeypatch.setattr(service.llm_report, name, no_dispatch)
    yield read
    no_dispatch.assert_not_called()


@pytest.fixture
def workspace(offline, monkeypatch, tmp_path, doctor_user):
    # Use only the ASGI router and a disposable database; no server, ML weights or image decoder.
    engine = create_db_engine(f'sqlite:///{tmp_path / "research.db"}')
    Base.metadata.create_all(engine)

    def db():
        with Session(engine, expire_on_commit=False) as session:
            yield session

    app = FastAPI()
    app.include_router(router, prefix='/api/v1')
    app.dependency_overrides[get_current_user] = lambda: doctor_user
    app.dependency_overrides[get_db] = db
    manifest = {'model_version': 'veyra-test-offline', 'adapter_sha256': '0' * 64}
    monkeypatch.setattr(service, '_bundle', lambda: (manifest, None, None))
    monkeypatch.setattr(service, '_pipeline', lambda: SimpleNamespace(analyze_loaded=lambda *_a, **_kw: RESULT))
    monkeypatch.setattr(service, 'sanitize_image', lambda *_a, **_kw: b'synthetic fixture, not pixels')
    monkeypatch.setattr(service.storage_service, 'provider', 'local')
    monkeypatch.setattr(service.storage_service, 'base_storage_dir', str(tmp_path / 'objects'))
    try:
        with TestClient(app) as client:
            yield client, engine
    finally:
        engine.dispose()


@pytest.mark.parametrize('route', [None, '', FREE, 'google/gemma-4-31b-it'])
def test_status_reports_only_local_configuration(workspace, monkeypatch, route):
    client, _ = workspace
    if route is not None:
        monkeypatch.setenv('LLM_MODEL', route)
    never = Mock(side_effect=AssertionError('Status cannot request an explanation'))
    monkeypatch.setattr(service.llm_report, 'explain', never)
    response = client.get(API + '/status')
    assert response.status_code == 200 and FAKE_KEY not in response.text
    status = response.json()
    assert status['ready'] and status['live_opt_in_available']
    assert status['live_explanation'] == {'server_enabled': True, 'notebook_enabled': True, 'key_present': True,
                                           'free_route_configured': True, 'blockers': []}
    never.assert_not_called()


@pytest.mark.parametrize(('issue', 'field', 'reason'), [
    ('server', 'server_enabled', 'Server opt-in'), ('notebook', 'notebook_enabled', 'LIVE_TEST=True'),
    ('no_key', 'key_present', 'OpenRouter API key'), ('blank_key', 'key_present', 'OpenRouter API key'),
    ('route', 'free_route_configured', 'free Gemma 4 route'), ('release', None, 'frozen model'),
    ('database', None, 'database'), ('storage', None, 'storage'),
])
def test_blocker_disables_offer_and_prevents_direct_upload_dispatch(workspace, offline, monkeypatch, issue, field, reason):
    client, engine = workspace
    if issue == 'server':
        monkeypatch.setattr(settings, 'LIVE_EXPLANATIONS', False)
    elif issue == 'notebook':
        offline.return_value = notebook('LIVE_TEST = False')
    elif issue == 'no_key':
        monkeypatch.delenv('OPENROUTER_API_KEY')
    elif issue == 'blank_key':
        monkeypatch.setenv('OPENROUTER_API_KEY', '  ')
    elif issue == 'route':
        monkeypatch.setenv('LLM_MODEL', 'private-unapproved-route')
    elif issue == 'release':
        monkeypatch.setattr(service, '_bundle', Mock(side_effect=HTTPException(503, 'Missing fixture release.')))
    elif issue == 'database':
        AIAnalysis.__table__.drop(engine)
    elif issue == 'storage':
        monkeypatch.setattr(service.storage_service, 'provider', 'unsupported')

    never = Mock(side_effect=AssertionError('A disabled prerequisite cannot reach generation'))
    monkeypatch.setattr(service.llm_report, 'explain', never)
    response = client.get(API + '/status')
    assert response.status_code == 200 and FAKE_KEY not in response.text and 'private-unapproved-route' not in response.text
    status = response.json()
    assert status['live_opt_in_available'] is False
    detail = status['live_explanation']
    assert len(detail['blockers']) == 1 and reason in detail['blockers'][0]
    if field:
        assert detail[field] is False
    upload = client.post(API, headers={**HEADERS, 'X-Veyra-Explain': 'allow'}, content=b'fixture')
    if field:  # A missing Gemma prerequisite must not disable offline research reports.
        assert status['ready'] and upload.status_code == 201
        saved = client.get(upload.headers['location']).json()['explanation']
        assert saved['source'] == 'template' and saved['model'] is None
        assert saved['disclaimer'] == service.llm_report.DISCLAIMER
    else:
        assert not status['ready'] and upload.status_code == 503
    never.assert_not_called()


@pytest.mark.parametrize('source', [
    'LIVE_TEST = 1', 'LIVE_TEST = "True"', 'LIVE_TEST = bool(1)', 'if True:\n    LIVE_TEST = True',
    'LIVE_TEST = True\nLIVE_TEST = False', 'LIVE_TEST = True\nif other:\n    LIVE_TEST = False',
    'LIVE_TEST = True\nimport other as LIVE_TEST', 'LIVE_TEST = other = True', {'LIVE_TEST = True': 1},
])
def test_saved_notebook_requires_one_literal_and_no_dynamic_rebinding(offline, source):
    offline.return_value = notebook(source)
    assert not service.live_allowed()


def test_unreadable_or_ambiguous_notebook_is_off(offline):
    offline.side_effect = OSError('private notebook path must not be disclosed')
    detail = service.live_readiness(model_ready=True, database_ready=True, storage_ready=True)
    assert not detail['notebook_enabled'] and 'private notebook path' not in str(detail)
    offline.side_effect = None
    cell = json.loads(notebook('LIVE_TEST=True'))['cells'][0]
    for value in ('not JSON', json.dumps({'cells': [cell, cell]}), notebook('LIVE_TEST =')):
        offline.return_value = value
        assert not service.live_allowed()


@pytest.mark.parametrize(('helper', 'failed', 'other'), [('key_present', 'key_present', 'free_route_configured'),
                                                         ('_model', 'free_route_configured', 'key_present')])
def test_failed_config_probe_is_local_and_discloses_no_exception(offline, monkeypatch, helper, failed, other):
    monkeypatch.setattr(service.llm_report, helper, Mock(side_effect=OSError('private-fixture-detail')))
    detail = service.live_readiness(model_ready=True, database_ready=True, storage_ready=True)
    assert not detail[failed] and detail[other] and len(detail['blockers']) == 1
    assert 'private-fixture-detail' not in str(detail)


def test_consent_is_per_upload_and_only_validated_allowlisted_text_gets_attribution(workspace, monkeypatch):
    client, _ = workspace
    def stand_in(prediction, *, deadline_s):
        assert deadline_s == 10
        # Offline stand-in for already validated display text; no credentials or client are used.
        return {**service.llm_report.template_only(prediction), 'source': 'llm', 'model': FREE}

    generate = Mock(side_effect=stand_in)
    monkeypatch.setattr(service.llm_report, 'explain', generate)
    assert client.get(API + '/status').json()['live_opt_in_available']
    result = client.post(API, headers={**HEADERS, 'X-Veyra-Explain': 'allow'}, content=b'fixture')
    assert result.status_code == 201
    saved = client.get(result.headers['location']).json()['explanation']
    assert saved['source'] == 'llm' and saved['model'] == FREE and saved['disclaimer'] == service.llm_report.DISCLAIMER
    generate.assert_called_once_with(service.llm_report.sanitize(RESULT), deadline_s=10)
    wire = generate.call_args.args[0]
    assert set(wire) == {'decision', 'probability', 'uncertain', 'ood_flag', 'supported_range',
                         'quality_ok', 'findings', 'model_version'} and wire['probability'] == .123
    assert not any(value in json.dumps(wire) for value in ('never-on-the-wire', 'discard-me', FAKE_KEY))
    for header in ({}, {'X-Veyra-Explain': 'true'}):
        following = client.post(API, headers={**HEADERS, **header}, content=b'fixture')
        assert following.status_code == 201
        local = following.json()['explanation']
        assert local['source'] == 'template' and local['model'] is None
    assert generate.call_count == 1


@pytest.mark.asyncio
@pytest.mark.parametrize('failure', ['bad_text', 'wrong_model', 'template_with_attempted_model', 'timeout'])
async def test_failed_generation_is_local_and_never_misattributed(offline, monkeypatch, failure):
    report = {**service.llm_report.template_only(RESULT), 'source': 'llm', 'model': FREE}
    if failure == 'bad_text':
        report['text'] = 'This text does not meet the required report schema.'
    elif failure == 'wrong_model':
        report['model'] = 'unapproved'
    elif failure == 'template_with_attempted_model':
        report['source'] = 'template'
    generate = Mock(return_value=report, side_effect=TimeoutError if failure == 'timeout' else None)
    monkeypatch.setattr(service.llm_report, 'explain', generate)
    fallback = await service.make_explanation(RESULT, requested=True)
    assert fallback['source'] == 'template' and fallback['model'] is None
    assert fallback['text'] == service.llm_report.template_only(RESULT)['text']
    assert fallback['disclaimer'] == service.llm_report.DISCLAIMER
    generate.assert_called_once()


@pytest.mark.asyncio
@pytest.mark.parametrize('prediction', [{'decision': 'unknown', 'probability': .1},
                                         {'decision': 'rejected_ood', 'probability': .1},
                                         {'decision': 'no_fracture_detected', 'probability': None}])
async def test_rejected_or_incomplete_prediction_does_not_request_text(offline, monkeypatch, prediction):
    never = Mock()
    monkeypatch.setattr(service.llm_report, 'explain', never)
    result = await service.make_explanation(prediction, requested=True)
    assert result['source'] == 'template' and result['model'] is None
    never.assert_not_called()
