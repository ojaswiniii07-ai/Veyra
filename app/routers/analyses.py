"""
Veyra Platform - AI Analysis Router
Manages automated radiographic fracture detection, bounding box localisations,
and inference pipeline execution.
"""
import uuid
import math
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.enums import UserRole, ProcessingStatus
from app.services.auth import CurrentUser, get_current_user, require_roles
from app.crud.analysis import (
    create_ai_analysis,
    get_ai_analysis_by_id,
    list_ai_analyses,
    update_ai_analysis_status,
)
from app.schemas.analysis import (
    AIAnalysisCreate,
    AIAnalysisResponse,
)
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix="/analyses", tags=["AI Radiographic Analysis"])

@router.post(
    "",
    response_model=AIAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record AI analysis inference on an X-ray"
)
def run_analysis(
    payload: AIAnalysisCreate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(
        require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.RESEARCHER, UserRole.ADMIN])
    ),
):
    """
    Executes or records the outcome of an AI vision inference pipeline.
    Captures predicted fracture class, anatomical localisation, and bounding boxes.
    """
    from app.services.workspace import MODEL, WORKFLOW
    if payload.model_name == MODEL or payload.findings.get('workflow') == WORKFLOW:
        raise HTTPException(400, 'Only the inference endpoint may create workspace model reports.')
    analysis = create_ai_analysis(db, payload)
    return analysis

@router.get(
    "",
    response_model=PaginatedResponse[AIAnalysisResponse],
    summary="List and filter AI analysis records"
)
def list_analyses_endpoint(
    xray_id: Optional[uuid.UUID] = None,
    status_filter: Optional[ProcessingStatus] = None,
    model_name: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(
        require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.RESEARCHER, UserRole.ADMIN])
    ),
):
    """Retrieves paginated AI analyses with optional filters."""
    skip = (max(1, int(page)) - 1) * int(page_size)
    items, total = list_ai_analyses(
        db=db,
        xray_id=xray_id,
        status=status_filter,
        model_name=model_name,
        skip=skip,
        limit=int(page_size),
    )
    total_pages = math.ceil(total / int(page_size)) if total > 0 else 0
    return PaginatedResponse[AIAnalysisResponse](
        items=[AIAnalysisResponse.from_orm(a) for a in items],
        total=total,
        page=int(page),
        page_size=int(page_size),
        total_pages=total_pages,
    )

@router.get(
    "/{analysis_id}",
    response_model=AIAnalysisResponse,
    summary="Retrieve AI analysis details and bounding boxes"
)
def get_analysis_detail(
    analysis_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(
        require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.RESEARCHER, UserRole.ADMIN])
    ),
):
    analysis = get_ai_analysis_by_id(db, analysis_id)
    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"AI Analysis {analysis_id} not found."
        )
    return analysis
