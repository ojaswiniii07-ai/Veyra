"""
Veyra Platform - Clinical Reviews & Expert Feedback Router
Captures specialist clinical evaluations of AI analyses and case studies.
"""
import uuid
import math
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.enums import UserRole, ReviewDecision
from app.services.auth import CurrentUser, get_current_user, require_roles
from app.crud.review import (
    create_expert_review,
    get_expert_review_by_id,
    list_expert_reviews,
)
from app.schemas.review import (
    ExpertReviewCreate,
    ExpertReviewResponse,
)
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix="/clinical/reviews", tags=["Clinical Reviews & Feedback"])

@router.post(
    "",
    response_model=ExpertReviewResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit an expert clinical review on an analysis or case study"
)
def submit_review(
    payload: ExpertReviewCreate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(
        require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN])
    ),
):
    """
    Orthopaedic specialists or radiologists submit clinical feedback:
    confirming, correcting, or rejecting AI inferences or educational drafts.
    """
    review = create_expert_review(db, reviewer_id=current_user.id, review_in=payload)
    return review

@router.get(
    "",
    response_model=PaginatedResponse[ExpertReviewResponse],
    summary="List and filter clinical expert reviews"
)
def list_reviews_endpoint(
    reviewer_id: Optional[uuid.UUID] = None,
    analysis_id: Optional[uuid.UUID] = None,
    case_study_id: Optional[uuid.UUID] = None,
    decision: Optional[ReviewDecision] = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(
        require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN])
    ),
):
    skip = (max(1, int(page)) - 1) * int(page_size)
    items, total = list_expert_reviews(
        db=db,
        reviewer_id=reviewer_id,
        analysis_id=analysis_id,
        case_study_id=case_study_id,
        decision=decision,
        skip=skip,
        limit=int(page_size),
    )
    total_pages = math.ceil(total / int(page_size)) if total > 0 else 0
    return PaginatedResponse[ExpertReviewResponse](
        items=[ExpertReviewResponse.from_orm(r) for r in items],
        total=total,
        page=int(page),
        page_size=int(page_size),
        total_pages=total_pages,
    )

@router.get(
    "/{review_id}",
    response_model=ExpertReviewResponse,
    summary="Retrieve specific clinical review details"
)
def get_review_detail(
    review_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(
        require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN])
    ),
):
    review = get_expert_review_by_id(db, review_id)
    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Expert review {review_id} not found."
        )
    return review
