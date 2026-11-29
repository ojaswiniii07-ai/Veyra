"""Authenticated same-origin research inference and report read-back (no client-provided predictions)."""
import asyncio
import threading
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AIAnalysis, Xray, UserRole
from app.services import workspace as service
from app.services.auth import CurrentUser, require_roles

router = APIRouter(prefix='/analyze', tags=['Research workspace'])
operator = require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN])
slots = threading.BoundedSemaphore(2)

ValidationStatus = Literal['development_only', 'sealed_test_evaluated']


class ModelProvenance(BaseModel):
    model_version: str
    validation_status: ValidationStatus
    test_model: bool


class LiveExplanationReadiness(BaseModel):
    server_enabled: bool
    notebook_enabled: bool
    key_present: bool
    free_route_configured: bool
    blockers: list[str]


class Readiness(BaseModel):
    model_version: str | None
    validation_status: ValidationStatus | None
    test_model: bool
    database_ready: bool
    model_ready: bool
    storage_ready: bool
    ready: bool
    model_note: str
    live_opt_in_available: bool
    live_explanation: LiveExplanationReadiness


class Box(BaseModel):
    box: list[float]
    confidence: float | None
    source: str


class Prediction(ModelProvenance):
    decision: Literal['fracture_suspected', 'no_fracture_detected', 'uncertain_review', 'rejected_ood', 'rejected_invalid']
    probability: float | None
    uncertain: bool | None
    ood_flag: bool | None
    supported_range: bool | None
    quality_ok: bool | None
    findings: list[Box]


class Explanation(BaseModel):
    text: str
    source: Literal['template', 'llm']
    # Older saved reports did not record their provider model. Do not guess on read-back.
    model: str | None = None
    disclaimer: str


class Report(ModelProvenance):
    id: UUID
    xray_id: UUID
    created_at: datetime
    research_only: Literal[True]
    prediction: Prediction
    explanation: Explanation


class Summary(ModelProvenance):
    id: UUID
    created_at: datetime
    decision: str


def _database_ready(db: Session) -> bool:
    try:
        db.execute(select(AIAnalysis.id).join(Xray, AIAnalysis.xray_id == Xray.id).limit(0))
        return True
    except SQLAlchemyError:
        db.rollback()
        return False


def _upload_can_offer_live(db: Session) -> bool:
    # Called only after explicit per-upload consent and a successful frozen-model prediction.
    # Do not inspect provider settings when the server/notebook opt-ins are off. Generation
    # independently rechecks those opt-ins before handing off the sanitized prediction.
    return (service.storage_service.provider == 'local' and service.live_allowed()
            and all(service.provider_gates()) and _database_ready(db))


@router.get('/status', response_model=Readiness)
def readiness(request: Request, user: CurrentUser = Depends(operator), db: Session = Depends(get_db)):
    try:
        manifest, _, _ = service._bundle()
        origin = service.provenance(manifest['model_version'], manifest.get('validation_status'))
        request.state.model_version = origin['model_version']
        model, note = True, 'Validated frozen model ready.'
    except HTTPException as exc:
        model, note = False, exc.detail
        origin = service.provenance(None, None)
    database = _database_ready(db)
    storage = service.storage_service.provider == 'local'
    live = service.live_readiness(model_ready=model, database_ready=database, storage_ready=storage)
    return {**origin, 'database_ready': database, 'model_ready': model, 'storage_ready': storage,
            'ready': database and model and storage, 'model_note': note,
            'live_opt_in_available': not live['blockers'], 'live_explanation': live}


@router.post('', status_code=201, response_model=Report, openapi_extra={'requestBody': {'required': True, 'content': {
    mime: {'schema': {'type': 'string', 'format': 'binary'}} for mime in service.IMAGE_TYPES}}})
async def analyze_upload(request: Request, response: Response, x_veyra_research: str = Header(''),
                         x_veyra_explain: str = Header(''), user: CurrentUser = Depends(operator), db: Session = Depends(get_db)):
    if x_veyra_research != 'deidentified':
        raise HTTPException(422, 'Confirm this is an authorized de-identified research image.')
    mime = request.headers.get('content-type', '').split(';', 1)[0].lower()
    if mime not in service.IMAGE_TYPES:
        raise HTTPException(415, 'Send PNG or JPEG image bytes as the request body.')
    size = request.headers.get('content-length')
    if size is not None and (not size.isdigit() or len(size) > 12 or int(size) > service.MAX_BYTES):
        raise HTTPException(413, 'Image exceeds the 12 MiB limit.')
    if not slots.acquire(blocking=False):
        raise HTTPException(429, 'Two analyses are already running. Try again shortly.', headers={'Retry-After': '5'})
    try:
        body = bytearray()
        async for chunk in request.stream():
            if len(chunk) > service.MAX_BYTES - len(body):
                raise HTTPException(413, 'Image exceeds the 12 MiB limit.')
            body.extend(chunk)
        raw = bytes(body)
        del body
        clean, prediction, digest = await asyncio.to_thread(service.predict_upload, raw, mime)
        del raw
        request.state.model_version = prediction['model_version']
        requested = x_veyra_explain == 'allow' and await asyncio.to_thread(_upload_can_offer_live, db)
        explanation = await service.make_explanation(prediction, requested=requested)
        report = await asyncio.to_thread(service.save, db, user.id, clean, mime, prediction, digest, explanation)
        response.headers['Location'] = f"{request.url.path}/{report['id']}"
        return report
    finally:
        slots.release()


@router.get('/history', response_model=list[Summary])
def recent(user: CurrentUser = Depends(operator), db: Session = Depends(get_db)):
    try:
        query = service.owned_reports(user.id, AIAnalysis.id, AIAnalysis.created_at, AIAnalysis.model_version,
                                      AIAnalysis.findings['validation_status'].as_string().label('validation_status'),
                                      AIAnalysis.predicted_fracture_class.label('decision'))
        rows = db.execute(query.order_by(AIAnalysis.created_at.desc(), AIAnalysis.id.desc()).limit(20)).mappings()
        return [{**row, **service.provenance(row['model_version'], row['validation_status']),
                 'created_at': service.as_utc(row['created_at'])} for row in rows]
    except SQLAlchemyError:
        raise HTTPException(503, 'Saved research reports are unavailable.') from None


@router.get('/{report_id}', response_model=Report)
def read_report(report_id: UUID, request: Request, user: CurrentUser = Depends(operator), db: Session = Depends(get_db)):
    try:
        row = db.scalar(service.owned_reports(user.id).where(AIAnalysis.id == report_id))
    except SQLAlchemyError:
        raise HTTPException(503, 'Saved research reports are unavailable.') from None
    if row is None:
        raise HTTPException(404, 'Research report not found.')
    request.state.model_version = row.model_version
    return service.public_report(row)
