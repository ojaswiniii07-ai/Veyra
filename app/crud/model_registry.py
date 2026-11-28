"""
Veyra Platform - ML Model Registry CRUD Operations
"""
import uuid
from datetime import datetime, timezone
from typing import Optional, List, Tuple
from sqlalchemy.orm import Session

from app.models.model_registry import MLModel
from app.models.enums import DeploymentStatus
from app.schemas.model_registry import MLModelCreate

def create_ml_model(db: Session, model_in: MLModelCreate) -> MLModel:
    """Registers a new model version in the registry."""
    existing = get_ml_model_by_name_version(db, model_in.model_name, model_version=model_in.model_version)
    if existing:
        raise ValueError(f"Model {model_in.model_name} version {model_in.model_version} already registered.")

    model = MLModel(
        model_name=model_in.model_name,
        model_version=model_in.model_version,
        training_dataset=model_in.training_dataset,
        trained_at=model_in.trained_at or datetime.now(timezone.utc),
        evaluation_metrics=model_in.evaluation_metrics or {},
        deployment_status=model_in.deployment_status,
    )
    db.add(model)
    db.commit()
    db.refresh(model)
    return model

def get_ml_model_by_id(db: Session, model_id: uuid.UUID) -> Optional[MLModel]:
    return db.query(MLModel).filter(MLModel.id == model_id).first()

def get_ml_model_by_name_version(db: Session, model_name: str, model_version: str) -> Optional[MLModel]:
    return db.query(MLModel).filter(
        MLModel.model_name == model_name,
        MLModel.model_version == model_version
    ).first()

def list_ml_models(
    db: Session,
    deployment_status: Optional[DeploymentStatus] = None,
    skip: int = 0,
    limit: int = 20
) -> Tuple[List[MLModel], int]:
    query = db.query(MLModel)
    if deployment_status:
        query = query.filter(MLModel.deployment_status == deployment_status)

    total = query.count()
    items = query.order_by(MLModel.created_at.desc()).offset(skip).limit(limit).all()
    return items, total

def update_model_deployment_status(
    db: Session,
    model_id: uuid.UUID,
    new_status: DeploymentStatus
) -> Optional[MLModel]:
    model = get_ml_model_by_id(db, model_id)
    if not model:
        return None
    model.deployment_status = new_status
    db.commit()
    db.refresh(model)
    return model
