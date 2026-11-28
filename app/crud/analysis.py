"""
Veyra Platform - AI Analysis CRUD Operations
"""
import uuid
from datetime import datetime, timezone
from typing import Optional, List, Tuple
from sqlalchemy.orm import Session

from app.models.ai_analysis import AIAnalysis
from app.models.enums import ProcessingStatus
from app.schemas.analysis import AIAnalysisCreate

def create_ai_analysis(db: Session, analysis_in: AIAnalysisCreate) -> AIAnalysis:
    """Records an AI analysis inference execution."""
    analysis = AIAnalysis(
        xray_id=analysis_in.xray_id,
        model_id=analysis_in.model_id,
        model_name=analysis_in.model_name,
        model_version=analysis_in.model_version,
        predicted_fracture_class=analysis_in.predicted_fracture_class,
        anatomical_localisation=analysis_in.anatomical_localisation,
        bounding_boxes=analysis_in.bounding_boxes,
        findings=analysis_in.findings,
        status=ProcessingStatus.COMPLETED,
        analysed_at=datetime.now(timezone.utc),
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis

def get_ai_analysis_by_id(db: Session, analysis_id: uuid.UUID) -> Optional[AIAnalysis]:
    return db.query(AIAnalysis).filter(AIAnalysis.id == analysis_id).first()

def list_ai_analyses(
    db: Session,
    xray_id: Optional[uuid.UUID] = None,
    status: Optional[ProcessingStatus] = None,
    model_name: Optional[str] = None,
    skip: int = 0,
    limit: int = 20
) -> Tuple[List[AIAnalysis], int]:
    query = db.query(AIAnalysis)
    if xray_id:
        query = query.filter(AIAnalysis.xray_id == xray_id)
    if status:
        query = query.filter(AIAnalysis.status == status)
    if model_name:
        query = query.filter(AIAnalysis.model_name.ilike(f"%{model_name}%"))

    total = query.count()
    items = query.order_by(AIAnalysis.analysed_at.desc()).offset(skip).limit(limit).all()
    return items, total

def update_ai_analysis_status(
    db: Session,
    analysis_id: uuid.UUID,
    new_status: ProcessingStatus
) -> Optional[AIAnalysis]:
    analysis = get_ai_analysis_by_id(db, analysis_id)
    if not analysis:
        return None
    analysis.status = new_status
    db.commit()
    db.refresh(analysis)
    return analysis
