"""The same ASGI app the browser uses, an isolated SQL database, and only generated pixels."""
import io
import uuid
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image, PngImagePlugin
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.config import settings
from app.database import Base, create_db_engine, get_db
from app.main import app
from app.models import AIAnalysis, Xray
from app.services import workspace as service
from app.services.auth import CurrentUser, UserRole, get_current_user
from workspace_fixtures import synthetic_adapter, synthetic_png

API='/api/v1/analyze'
HEADERS={'Content-Type':'image/png','X-Veyra-Research':'deidentified'}


@pytest.fixture
def stack(tmp_path, monkeypatch):
    engine=create_db_engine('sqlite:///'+str(tmp_path/'workspace.db'))
    Base.metadata.create_all(engine)
    def session():
        with Session(engine, expire_on_commit=False) as db:
            yield db
    monkeypatch.setitem(app.dependency_overrides,get_db,session)
    for key,value in [('AUTH_MODE','local'),('APP_ENV','development'),('BUNDLE_DIR',tmp_path/'missing'),('LIVE_EXPLANATIONS',False)]:
        monkeypatch.setattr(settings,key,value)
    monkeypatch.setattr(service.storage_service,'provider','local'); monkeypatch.setattr(service.storage_service,'base_storage_dir',str(tmp_path/'objects'))
    def disallow(*args,**kwargs):pytest.fail('No live SDK call is allowed in the integration suite.')
    monkeypatch.setattr(service.llm_report,'explain',disallow)
    with TestClient(app,base_url='http://127.0.0.1',client=('127.0.0.1',3344)) as client:
        yield client,engine,tmp_path/'objects'
    engine.dispose()


def test_real_not_ready_and_no_writes(stack):
    c,e,objects=stack
    status=c.get(API+'/status').json(); assert status['database_ready'] and not status['model_ready'] and not status['ready']
    r=c.post(API,headers=HEADERS,content=synthetic_png());assert r.status_code==503 and 'No prediction was made' in r.json()['detail']
    assert not objects.exists() and c.get(API+'/history').json()==[]


def test_ui_api_ml_persistence_and_readback(stack,monkeypatch):
    c,e,objects=stack
    with synthetic_adapter():
        assert c.get(API+'/status').json()['ready']
        r=c.post(API,headers={**HEADERS,'X-Veyra-Explain':'allow','Content-Disposition':'inline; filename=private-patient-name.png'},content=synthetic_png());assert r.status_code==201,r.text
    out=r.json();assert out['prediction']['decision']=='fracture_suspected' and out['prediction']['probability']==.731
    assert out['explanation']['source']=='template' and out['explanation']['disclaimer']==service.llm_report.DISCLAIMER
    assert c.get(r.headers['location']).json() == out
    recent = c.get(API+'/history').json()[0]
    assert recent['id'] == out['id'] and recent['created_at'] == out['created_at'] and recent['created_at'].endswith('Z')
    # PostgreSQL can return the same instant in the server's non-UTC timezone after a reconnect.
    from datetime import datetime, timedelta, timezone
    utc = datetime.fromisoformat(out['created_at'].replace('Z', '+00:00'))
    assert service.as_utc(utc.astimezone(timezone(timedelta(hours=5, minutes=30)))).isoformat() == utc.isoformat()
    with Session(e) as db:
        study=db.get(Xray,uuid.UUID(out['xray_id']));record=db.get(AIAnalysis,uuid.UUID(out['id']));assert record.xray_id==study.id
        assert study.patient_id is None and study.deidentified and 'private-patient' not in study.object_key
        assert (objects/study.storage_bucket/study.object_key).read_bytes()==synthetic_png() and record.findings['adapter_sha256']=='0'*64
    assert not any(word in r.text for word in ['private-patient','storage_bucket','heatmap_png_base64','adapter_sha256'])
    other=CurrentUser(id=uuid.uuid4(),name='Other',email='other@example.invalid',role=UserRole.DOCTOR)
    monkeypatch.setitem(app.dependency_overrides,get_current_user,lambda:other)
    assert c.get(r.headers['location']).status_code==404 and c.get(API+'/history').json()==[]


def test_rejections_before_inference(stack,monkeypatch):
    c,e,objects=stack;monkeypatch.setattr(service,'predict',lambda *_:pytest.fail('Invalid input reached inference'))
    for data,headers,code in [(synthetic_png(),{'Content-Type':'image/png'},422),(b'bad',HEADERS,422),(synthetic_png(),{**HEADERS,'Content-Type':'image/jpeg'},415),(synthetic_png(),{**HEADERS,'Content-Type':'application/dicom'},415)]:
        assert c.post(API,headers=headers,content=data).status_code==code
    meta=PngImagePlugin.PngInfo();meta.add_text('Comment','fixture text');b=io.BytesIO();Image.new('L',(8,8)).save(b,format='PNG',pnginfo=meta)
    assert c.post(API,headers=HEADERS,content=b.getvalue()).status_code==422
    with patch.object(service,'MAX_BYTES',8):assert c.post(API,headers=HEADERS,content=iter([b'1234',b'567890'])).status_code==413
    with patch.object(service,'MAX_PIXELS',8):assert c.post(API,headers=HEADERS,content=synthetic_png()).status_code==413
    assert not objects.exists()


def test_invalid_bundle_does_not_return_a_prediction(stack):
    c,_,objects=stack;settings.BUNDLE_DIR.mkdir();(settings.BUNDLE_DIR/'bundle.json').write_text('{"smoke":true}')
    assert not c.get(API+'/status').json()['model_ready']
    assert c.post(API,headers=HEADERS,content=synthetic_png()).status_code==503 and not objects.exists()


def test_rollback_does_not_keep_orphan_image(stack):
    c,e,objects=stack
    with synthetic_adapter(), patch.object(Session,'commit',side_effect=RuntimeError('injected test failure')):
        assert c.post(API,headers=HEADERS,content=synthetic_png()).status_code==503
    with Session(e) as db:
        assert db.scalar(select(func.count()).select_from(AIAnalysis))==db.scalar(select(func.count()).select_from(Xray))==0
    assert not any(f.is_file() for f in objects.rglob('*'))


def test_identity_and_same_origin(stack,monkeypatch):
    c,_,_=stack
    assert c.get(API+'/history',headers={'Origin':'https://example.invalid'}).status_code==403
    assert c.get(API+'/history',headers={'X-User-Role':'admin'}).status_code==403
    assert c.get(API+'/history',headers={'Host':'example.invalid'}).status_code==403
    monkeypatch.setattr(settings,'AUTH_MODE','disabled');assert c.get(API+'/history').status_code==401
    patient=CurrentUser(id=uuid.uuid4(),name='Fixture',email='fixture@example.invalid',role=UserRole.PATIENT)
    monkeypatch.setitem(app.dependency_overrides,get_current_user,lambda:patient)
    assert c.post(API,headers=HEADERS,content=synthetic_png()).status_code==403


def test_browser_entry_and_report_marker(stack,monkeypatch):
    c,_,_=stack
    root=c.get('/',headers={'accept':'text/html'},follow_redirects=False)
    if app.state.react_ready:
        import re
        assert 'veyra-api-contract' in root.text and 'no-store' in root.headers['cache-control']
        asset=re.search(r'<script[^>]+src="(/assets/[^" ]+\.js)"',root.text).group(1)
        assert 'immutable' in c.get(asset).headers['cache-control']
        for path in ('/clinical','/academy','/patient','/signin','/about'):
            assert c.get(path).text == root.text
    assert c.get('/api/v1/does-not-exist').status_code == c.get('/.env').status_code == 404
    monkeypatch.setitem(app.state._state,'react_ready',False)  # State exposes dynamic attributes; restore the underlying entry.
    assert c.get('/',headers={'accept':'text/html'},follow_redirects=False).headers['location']=='/ui/'
    assert c.get('/',headers={'accept':'application/json'}).json()['workspace']=='/ui/'
    page=c.get('/ui/');assert 'Research workspace' in page.text and 'no-store' in page.headers['cache-control'] and 'frame-ancestors' in page.headers['content-security-policy']
    assert c.get('/ui/workspace.js').is_success and c.get('/ui/workspace.css').is_success
    assert c.post('/api/v1/analyses',json={'xray_id':str(uuid.uuid4()),'model_name':service.MODEL}).status_code==400


@pytest.mark.asyncio
async def test_explanation_fallback_and_gate(stack,monkeypatch):
    p={'decision':'no_fracture_detected','probability':.1}
    monkeypatch.setattr(settings,'LIVE_EXPLANATIONS',True)
    # Use a temporary notebook switch so this test never depends on or alters the user's saved LIVE_TEST.
    import json,tempfile
    with tempfile.TemporaryDirectory() as t:
        root=Path(t);path=root/'ml/notebooks/12_llm_report.ipynb';path.parent.mkdir(parents=True);monkeypatch.setattr(service,'ROOT',root)
        for flag in ('False','True'):
            path.write_text(json.dumps({'cells':[{'cell_type':'code','metadata':{'tags':['parameters']},'source':['LIVE_TEST = '+flag]}]}))
            assert service.live_allowed()==(flag=='True')
        # User did not opt in; even an enabled deployment stays local.
        assert (await service.make_explanation(p,False))['source']=='template'
        failing=Mock(side_effect=TimeoutError());monkeypatch.setattr(service.llm_report,'explain',failing)
        result=await service.make_explanation(p,True);assert result['source']=='template' and failing.call_count==1


def test_missing_release_does_not_import_torch(stack, monkeypatch):
    c, _, _ = stack
    monkeypatch.setattr(service, '_pipeline', lambda: pytest.fail('Cold no-release check must not import Torch'))
    assert c.get(API+'/status').json()['model_ready'] is False
    assert c.post(API,headers=HEADERS,content=synthetic_png()).status_code == 503


def test_one_release_snapshot_and_compact_output(stack):
    from ml.scripts import pipeline
    import torch
    class HeatmapProbe(torch.nn.Module):
        def forward(self,x):
            return {'logit': x.new_tensor([1.]), 'ood_distance': x.new_tensor([.1]), 'heatmap': x[0,0],
                    'heatmap_box': x.new_tensor([.1,.2,.5,.6])}
    c, _, _ = stack
    with synthetic_adapter():
        manifest, cfg, _ = service._bundle()
        release = (manifest, cfg, HeatmapProbe().eval())
        full = pipeline.analyze_loaded(synthetic_png(), release)
        compact = pipeline.analyze_loaded(synthetic_png(), release, include_heatmap=False)
        assert 'heatmap' in full['localization'] and 'heatmap' not in compact['localization']
        assert service.llm_report.sanitize(full) == service.llm_report.sanitize(compact)
        with patch.object(service, '_bundle', return_value=release) as loader:
            r = c.post(API,headers=HEADERS,content=synthetic_png()); assert r.status_code==201
            loader.assert_called_once_with()
            assert r.json()['prediction']['findings'][0]['source']=='heatmap'
            assert r.json()['prediction']['model_version']==manifest['model_version']


def test_readonly_catalog_and_session(stack,monkeypatch):
    from app.models.case_study import AICaseStudy
    from app.models.enums import ReviewStatus,PublicationStatus
    from sqlalchemy import inspect
    c,engine,_=stack
    assert c.get('/api/v1/session').json()=={'role':'doctor','mode':'local'}
    def case(title, published, approved):
        return AICaseStudy(title=title,anatomical_region='fixture',suspected_fracture_type='fixture',
            ai_case_description='unreviewed text',ai_anatomical_explanation='test',ai_treatment_education='test',ai_rehabilitation_info='test',
            publication_status=PublicationStatus.PUBLISHED if published else PublicationStatus.DRAFT,
            review_status=ReviewStatus.APPROVED if approved else ReviewStatus.PENDING,is_expert_reviewed=approved,
            reviewed_case_description='Reviewed fixture')
    with Session(engine) as db:
        db.add_all([case('Shared fixture',True,True),case('Private draft',False,True),case('Unapproved listing',True,False)]); db.commit()
    rows=c.get('/api/v1/academy/catalog').json(); assert len(rows)==1
    assert rows[0]['title']=='Shared fixture' and set(rows[0])=={'id','title','anatomical_region','reviewed_case_description'}
    assert 'ix_ai_analyses_recent_model' in {x['name'] for x in inspect(engine).get_indexes('ai_analyses')}
    monkeypatch.setattr(settings,'AUTH_MODE','disabled')
    assert c.get('/api/v1/session').status_code == c.get('/api/v1/academy/catalog').status_code == 401


def test_spa_not_found_does_not_replace_api_or_assets(stack):
    c,_,_=stack
    browser={'accept':'text/html'}
    if app.state.react_ready:
        for path in ['/wrong-page','/not/a/route']:
            r=c.get(path,headers=browser); assert r.status_code==404 and 'veyra-api-contract' in r.text
            assert 'no-store' in r.headers['cache-control'] and 'frame-ancestors' in r.headers['content-security-policy']
    for path in ['/api/v1/missing','/assets/missing.js','/.env','/bogus.json']:
        r=c.get(path,headers=browser);assert r.status_code==404 and 'veyra-api-contract' not in r.text


def test_references_pagination_bounds_and_stable_ties(stack):
    from datetime import datetime, timezone
    from app.models.paper import ResearchPaper
    c,engine,_=stack
    instant=datetime(2026,1,1,tzinfo=timezone.utc)
    with Session(engine) as db:
        db.add_all([ResearchPaper(id=uuid.UUID(int=n),title=f'Fixture {n}',authors=[],created_at=instant) for n in range(1,13)]);db.commit()
    path='/api/v1/academy/references'; page1=c.get(path,params={'page':1,'page_size':10}).json();page2=c.get(path,params={'page':2,'page_size':10}).json()
    assert page1['total_pages']==2 and [v['title'] for v in page1['items']+page2['items']]==[f'Fixture {n}' for n in range(12,0,-1)]
    for params in [{'page':0},{'page_size':0},{'page_size':101}]:assert c.get(path,params=params).status_code==422
