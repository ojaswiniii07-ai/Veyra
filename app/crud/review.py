"""
Veyra Platform - Expert Review CRUD Operations
"""
import uuid
from datetime import datetime, timezone
from typing import Optional, List, Tuple
from sqlalchemy.orm import Session

from app.models.review import ExpertReview
from app.models.enums import ReviewDecision
from app.schemas.review import ExpertReviewCreate

def create_expert_review(
    db: Session,
    reviewer_id: uuid.UUID,
    review_in: ExpertReviewCreate
) -> ExpertReview:
    """Creates a clinical review entry on an AI analysis or case study."""
    review = ExpertReview(
        reviewer_id=reviewer_id,
        analysis_id=review_in.analysis_id,
        case_study_id=review_in.case_study_id,
        decision=review_in.decision,
        corrected_findings=review_in.corrected_findings,
        comments=review_in.comments,
        review_date=datetime.now(timezone.utc),
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    return review

def get_expert_review_by_id(db: Session, review_id: uuid.UUID) -> Optional[ExpertReview]:
    return db.query(ExpertReview).filter(ExpertReview.id == review_id).first()

def list_expert_reviews(
    db: Session,
    reviewer_id: Optional[uuid.UUID] = None,
    analysis_id: Optional[uuid.UUID] = None,
    case_study_id: Optional[uuid.UUID] = None,
    decision: Optional[ReviewDecision] = None,
    skip: int = 0,
    limit: int = 20
) -> Tuple[List[ExpertReview], int]:
    query = db.query(ExpertReview)
    if reviewer_id:
        query = query.filter(ExpertReview.reviewer_id == reviewer_id)
    if analysis_id:
        query = query.filter(ExpertReview.analysis_id == analysis_id)
    if case_study_id:
        query = query.filter(ExpertReview.case_study_id == case_study_id)
    if decision:
        query = query.filter(ExpertReview.decision == decision)

    total = query.count()
    items = query.order_by(ExpertReview.review_date.desc()).offset(skip).limit(limit).all()
    return items, total
