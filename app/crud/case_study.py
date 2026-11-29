"""
Veyra Platform - Veyra Academy Case Studies CRUD Operations
Handles case study retrieval, multi-attribute educational searches,
expert reviews, literature linkages, and immutable revision tracking.
"""
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Tuple, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func, or_

from app.models.case_study import AICaseStudy, CaseStudyXray, CaseStudyPaper, CaseStudyRevision
from app.models.paper import ResearchPaper
from app.models.xray import Xray
from app.models.enums import ReviewStatus, PublicationStatus
from app.schemas.case_study import (
    CaseStudyReviewRequest,
    ResearchPaperCreate,
)
from app.services.case_study import create_case_study_snapshot
from app.services.storage import storage_service

# -------------------------------------------------------------
# Case Studies Query & Detail
# -------------------------------------------------------------

def get_case_study_by_id(db: Session, case_study_id: uuid.UUID) -> Optional[AICaseStudy]:
    return db.query(AICaseStudy).filter(AICaseStudy.id == case_study_id).first()

def list_case_studies(
    db: Session,
    anatomical_region: Optional[str] = None,
    suspected_fracture_type: Optional[str] = None,
    publication_status: Optional[PublicationStatus] = None,
    review_status: Optional[ReviewStatus] = None,
    is_fracture_positive: Optional[bool] = None,
    search_query: Optional[str] = None,
    skip: int = 0,
    limit: int = 20
) -> Tuple[List[AICaseStudy], int]:
    """
    Search and filter case studies for Veyra Academy:
    Supports searching by anatomy, fracture classification, publication status, and free-text queries.
    """
    query = db.query(AICaseStudy)

    if publication_status:
        query = query.filter(AICaseStudy.publication_status == publication_status)
    if review_status:
        query = query.filter(AICaseStudy.review_status == review_status)
    if anatomical_region:
        query = query.filter(AICaseStudy.anatomical_region.ilike(f"%{anatomical_region}%"))
    if suspected_fracture_type:
        query = query.filter(AICaseStudy.suspected_fracture_type.ilike(f"%{suspected_fracture_type}%"))
    if is_fracture_positive is not None:
        query = query.filter(AICaseStudy.is_fracture_positive == is_fracture_positive)

    if search_query:
        search_pattern = f"%{search_query}%"
        query = query.filter(
            or_(
                AICaseStudy.title.ilike(search_pattern),
                AICaseStudy.ai_case_description.ilike(search_pattern),
                AICaseStudy.suspected_fracture_type.ilike(search_pattern),
                AICaseStudy.reviewed_case_description.ilike(search_pattern),
                AICaseStudy.ai_anatomical_explanation.ilike(search_pattern),
                AICaseStudy.ai_treatment_education.ilike(search_pattern)
            )
        )

    total = query.count()
    items = query.order_by(AICaseStudy.created_at.desc()).offset(skip).limit(limit).all()
    return items, total

# -------------------------------------------------------------
# Expert Review & Revisions
# -------------------------------------------------------------

def review_case_study(
    db: Session,
    case_study: AICaseStudy,
    review_in: CaseStudyReviewRequest,
    reviewer_id: uuid.UUID
) -> AICaseStudy:
    """
    Qualified doctor/radiologist reviews, refines, and evaluates the case study.
    - AI draft content is preserved unmodified in the ai_* columns.
    - Expert edits are written to reviewed_* columns.
    - Creates a new revision record in case_study_revisions.
    """
    case_study.is_expert_reviewed = True
    case_study.review_status = review_in.decision
    case_study.reviewer_id = reviewer_id
    case_study.reviewer_comments = review_in.reviewer_comments
    case_study.reviewer_corrections_summary = review_in.reviewer_corrections_summary
    case_study.reviewed_at = datetime.now(timezone.utc)

    # Apply reviewed text sections if provided
    if review_in.reviewed_case_description is not None:
        case_study.reviewed_case_description = review_in.reviewed_case_description
    if review_in.reviewed_radiographic_observations is not None:
        case_study.reviewed_radiographic_observations = review_in.reviewed_radiographic_observations
    if review_in.reviewed_anatomical_explanation is not None:
        case_study.reviewed_anatomical_explanation = review_in.reviewed_anatomical_explanation
    if review_in.reviewed_treatment_education is not None:
        case_study.reviewed_treatment_education = review_in.reviewed_treatment_education
    if review_in.reviewed_possible_complications is not None:
        case_study.reviewed_possible_complications = review_in.reviewed_possible_complications
    if review_in.reviewed_rehabilitation_info is not None:
        case_study.reviewed_rehabilitation_info = review_in.reviewed_rehabilitation_info

    # Publication transition if requested
    if review_in.publish_immediately and review_in.decision == ReviewStatus.APPROVED:
        case_study.publication_status = PublicationStatus.PUBLISHED
        case_study.published_at = datetime.now(timezone.utc)

    db.add(case_study)
    db.commit()
    db.refresh(case_study)

    # Compute next revision number
    latest_rev = db.query(func.max(CaseStudyRevision.revision_number)).filter(
        CaseStudyRevision.case_study_id == case_study.id
    ).scalar() or 1
    next_rev = latest_rev + 1

    # Record revision history
    snapshot = create_case_study_snapshot(case_study)
    rev = CaseStudyRevision(
        case_study_id=case_study.id,
        revision_number=next_rev,
        modified_by=reviewer_id,
        change_summary=f"Clinical Review by Specialist ({review_in.decision.value}): {review_in.reviewer_comments[:100]}",
        snapshot_content=snapshot,
        review_status=case_study.review_status,
        publication_status=case_study.publication_status,
    )
    db.add(rev)
    db.commit()
    db.refresh(case_study)

    return case_study

def update_case_study_publication(
    db: Session,
    case_study: AICaseStudy,
    new_status: PublicationStatus,
    user_id: uuid.UUID
) -> AICaseStudy:
    """Updates publication status and captures a revision snapshot."""
    case_study.publication_status = new_status
    if new_status == PublicationStatus.PUBLISHED:
        case_study.published_at = datetime.now(timezone.utc)

    db.add(case_study)
    db.commit()
    db.refresh(case_study)

    latest_rev = db.query(func.max(CaseStudyRevision.revision_number)).filter(
        CaseStudyRevision.case_study_id == case_study.id
    ).scalar() or 1

    rev = CaseStudyRevision(
        case_study_id=case_study.id,
        revision_number=latest_rev + 1,
        modified_by=user_id,
        change_summary=f"Publication status changed to '{new_status.value}'",
        snapshot_content=create_case_study_snapshot(case_study),
        review_status=case_study.review_status,
        publication_status=case_study.publication_status,
    )
    db.add(rev)
    db.commit()
    db.refresh(case_study)

    return case_study

# -------------------------------------------------------------
# Junction Operations (X-rays & Literature)
# -------------------------------------------------------------

def link_xray_to_case_study(
    db: Session,
    case_study_id: uuid.UUID,
    xray_id: uuid.UUID,
    is_primary_view: bool = False,
    view_label: str = "Standard Radiograph"
) -> CaseStudyXray:
    """Associates an X-ray with a case study."""
    existing = db.query(CaseStudyXray).filter(
        CaseStudyXray.case_study_id == case_study_id,
        CaseStudyXray.xray_id == xray_id
    ).first()
    if existing:
        existing.is_primary_view = is_primary_view
        existing.view_label = view_label
        db.commit()
        return existing

    assoc = CaseStudyXray(
        case_study_id=case_study_id,
        xray_id=xray_id,
        is_primary_view=is_primary_view,
        view_label=view_label
    )
    db.add(assoc)
    db.commit()
    db.refresh(assoc)
    return assoc

def link_paper_to_case_study(
    db: Session,
    case_study_id: uuid.UUID,
    paper_id: uuid.UUID,
    relevance_notes: Optional[str] = None
) -> CaseStudyPaper:
    """Associates a supporting research paper with a case study."""
    existing = db.query(CaseStudyPaper).filter(
        CaseStudyPaper.case_study_id == case_study_id,
        CaseStudyPaper.paper_id == paper_id
    ).first()
    if existing:
        if relevance_notes:
            existing.relevance_notes = relevance_notes
        db.commit()
        return existing

    assoc = CaseStudyPaper(
        case_study_id=case_study_id,
        paper_id=paper_id,
        relevance_notes=relevance_notes
    )
    db.add(assoc)
    db.commit()
    db.refresh(assoc)
    return assoc

# -------------------------------------------------------------
# Research Papers
# -------------------------------------------------------------

def create_research_paper(db: Session, paper_in: ResearchPaperCreate) -> ResearchPaper:
    existing = None
    if paper_in.doi:
        existing = db.query(ResearchPaper).filter(ResearchPaper.doi == paper_in.doi).first()
    if existing:
        return existing

    paper = ResearchPaper(
        title=paper_in.title,
        authors=paper_in.authors,
        doi=paper_in.doi,
        publication_year=paper_in.publication_year,
        journal=paper_in.journal,
        source_url=paper_in.source_url,
    )
    db.add(paper)
    db.commit()
    db.refresh(paper)
    return paper

def list_research_papers(db: Session, skip: int = 0, limit: int = 50) -> Tuple[List[ResearchPaper], int]:
    total = db.query(ResearchPaper).count()
    items = db.query(ResearchPaper).order_by(ResearchPaper.created_at.desc(), ResearchPaper.id.desc()).offset(skip).limit(limit).all()
    return items, total

def list_case_study_revisions(db: Session, case_study_id: uuid.UUID) -> List[CaseStudyRevision]:
    return db.query(CaseStudyRevision).filter(
        CaseStudyRevision.case_study_id == case_study_id
    ).order_by(CaseStudyRevision.revision_number.desc()).all()
