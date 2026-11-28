"""
Veyra Platform - ML Model Registry Router
Coordinates model versioning, evaluation metrics, and deployment lifecycles.
"""
import uuid
import math
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.enums import UserRole, DeploymentStatus
from app.services.auth import CurrentUser, get_current_user, require_roles
from app.crud.model_registry import (
    create_ml_model,
    get_ml_model_by_id,
    list_ml_models,
    update_model_deployment_status,
)
from app.schemas.model_registry import (
    MLModelCreate,
    MLModelStatusUpdate,
    MLModelResponse,
)
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix="/models", tags=["AI Model Registry"])

@router.post(
    "",
    response_model=MLModelResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new ML model version"
)
def register_model(
    payload: MLModelCreate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(
        require_roles([UserRole.RESEARCHER, UserRole.ADMIN])
    ),
):
    """Registers trained model architectures with evaluation metrics and training provenance."""
    try:
        model = create_ml_model(db, payload)
        return model
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get(
    "",
    response_model=PaginatedResponse[MLModelResponse],
    summary="List registered ML models and version history"
)
def list_models_endpoint(
    deployment_status: Optional[DeploymentStatus] = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    skip = (max(1, int(page)) - 1) * int(page_size)
    items, total = list_ml_models(
        db=db,
        deployment_status=deployment_status,
        skip=skip,
        limit=int(page_size),
    )
    total_pages = math.ceil(total / int(page_size)) if total > 0 else 0
    return PaginatedResponse[MLModelResponse](
        items=[MLModelResponse.from_orm(m) for m in items],
        total=total,
        page=int(page),
        page_size=int(page_size),
        total_pages=total_pages,
    )

@router.get(
    "/{model_id}",
    response_model=MLModelResponse,
    summary="Get ML model metadata and evaluation metrics"
)
def get_model_detail(
    model_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    model = get_ml_model_by_id(db, model_id)
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model {model_id} not found."
        )
    return model

@router.patch(
    "/{model_id}/status",
    response_model=MLModelResponse,
    summary="Update model deployment status (staging, active, deprecated, archived)"
)
def update_status(
    model_id: uuid.UUID,
    payload: MLModelStatusUpdate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(
        require_roles([UserRole.ADMIN, UserRole.RESEARCHER])
    ),
):
    model = update_model_deployment_status(db, model_id, payload.deployment_status)
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model {model_id} not found."
        )
    return model
