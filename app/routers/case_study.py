"""
Veyra Platform - Veyra Academy Case Studies Router
Coordinates AI case study draft synthesis, qualified specialist review,
educational literature linkage, multi-attribute search, and immutable revision history.
"""
import uuid
import math
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.enums import UserRole, ReviewStatus, PublicationStatus
from app.models.case_study import AICaseStudy
from app.models.paper import ResearchPaper
from app.services.auth import CurrentUser, get_current_user, require_roles
from app.services.storage import storage_service
from app.services.case_study import synthesize_draft_case_study
from app.crud.case_study import (
    get_case_study_by_id,
    list_case_studies,
    review_case_study,
    update_case_study_publication,
    link_xray_to_case_study,
    link_paper_to_case_study,
    create_research_paper,
    list_research_papers,
    list_case_study_revisions,
)
from app.schemas.case_study import (
    PublishedCaseCard,
    CaseStudyGenerateRequest,
    CaseStudyReviewRequest,
    CaseStudyPublishRequest,
    CaseStudyLinkXrayRequest,
    CaseStudyLinkPaperRequest,
    CaseStudyResponse,
    CaseStudyRevisionResponse,
    AssociatedXrayItem,
    AssociatedPaperItem,
    ResearchPaperCreate,
    ResearchPaperResponse,
)
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix="/academy", tags=["Veyra Academy Case Studies"])


@router.get('/catalog', response_model=list[PublishedCaseCard], summary='Latest approved educational case summaries')
def published_catalog(db: Session = Depends(get_db), current_user: CurrentUser = Depends(get_current_user)):
    # Same public-facing catalog for every authenticated role; never load drafts, private images or signed URLs.
    cs = AICaseStudy
    query = (select(cs.id, cs.title, cs.anatomical_region, cs.reviewed_case_description)
             .where(cs.publication_status == PublicationStatus.PUBLISHED, cs.review_status == ReviewStatus.APPROVED,
                    cs.is_expert_reviewed.is_(True))
             .order_by(cs.published_at.desc(), cs.id.desc()).limit(20))
    return db.execute(query).mappings().all()


def format_case_study_response(cs: AICaseStudy) -> CaseStudyResponse:
    """Helper to convert AICaseStudy model to fully populated CaseStudyResponse schema."""
    xrays_list: List[AssociatedXrayItem] = []
    for assoc in cs.xray_associations:
        signed_url = None
        storage_uri = "veyra-xrays://unlinked"
        file_fmt = "DICOM"
        if assoc.xray:
            storage_uri = assoc.xray.storage_uri
            file_fmt = assoc.xray.format.value if hasattr(assoc.xray.format, "value") else str(assoc.xray.format)
            try:
                url_dict = storage_service.generate_presigned_download_url(
                    bucket=assoc.xray.storage_bucket,
                    object_key=assoc.xray.object_key
                )
                signed_url = url_dict.get("signed_url")
            except Exception as e:
                signed_url = None

        xrays_list.append(
            AssociatedXrayItem(
                xray_id=assoc.xray_id,
                is_primary_view=assoc.is_primary_view,
                view_label=assoc.view_label or "Standard Radiograph",
                storage_uri=storage_uri,
                format=file_fmt,
                signed_url=signed_url,
            )
        )

    papers_list: List[AssociatedPaperItem] = []
    for assoc in cs.paper_associations:
        if assoc.paper:
            authors_val = assoc.paper.authors if isinstance(assoc.paper.authors, list) else []
            papers_list.append(
                AssociatedPaperItem(
                    paper_id=assoc.paper.id,
                    title=assoc.paper.title,
                    authors=authors_val,
                    doi=assoc.paper.doi,
                    relevance_notes=assoc.relevance_notes,
                )
            )

    return CaseStudyResponse(
        id=cs.id,
        title=cs.title,
        anatomical_region=cs.anatomical_region,
        body_part=cs.body_part,
        suspected_fracture_type=cs.suspected_fracture_type,
        is_fracture_positive=cs.is_fracture_positive,
        model_name=cs.model_name,
        model_version=cs.model_version,
        analysis_id=cs.analysis_id,
        generated_at=cs.generated_at,
        # AI Draft Content
        ai_case_description=cs.ai_case_description,
        ai_radiographic_observations=cs.ai_radiographic_observations or [],
        ai_clinical_context=cs.ai_clinical_context,
        ai_anatomical_explanation=cs.ai_anatomical_explanation,
        ai_treatment_education=cs.ai_treatment_education,
        ai_possible_complications=cs.ai_possible_complications or [],
        ai_rehabilitation_info=cs.ai_rehabilitation_info,
        # Expert Reviewed Content
        is_expert_reviewed=cs.is_expert_reviewed,
        reviewed_case_description=cs.reviewed_case_description,
        reviewed_radiographic_observations=cs.reviewed_radiographic_observations,
        reviewed_anatomical_explanation=cs.reviewed_anatomical_explanation,
        reviewed_treatment_education=cs.reviewed_treatment_education,
        reviewed_possible_complications=cs.reviewed_possible_complications,
        reviewed_rehabilitation_info=cs.reviewed_rehabilitation_info,
        reviewer_comments=cs.reviewer_comments,
        reviewer_corrections_summary=cs.reviewer_corrections_summary,
        reviewed_at=cs.reviewed_at,
        # Status & Governance
        review_status=cs.review_status,
        reviewer_id=cs.reviewer_id,
        publication_status=cs.publication_status,
        published_at=cs.published_at,
        disclaimer=cs.disclaimer,
        # Junctions
        associated_xrays=xrays_list,
        supporting_research_papers=papers_list,
        created_at=cs.created_at,
        updated_at=cs.updated_at,
    )


# -------------------------------------------------------------
# 1. Draft Case Study Synthesis
# -------------------------------------------------------------

@router.post(
    "/cases/generate",
    response_model=CaseStudyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Automatically synthesize draft educational case study from AI analysis"
)
def generate_draft_case(
    payload: CaseStudyGenerateRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(
        require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.RESEARCHER, UserRole.ADMIN])
    ),
):
    """
    Synthesizes an educational case study from an analysed X-ray.
    - AI-generated sections are segregated in ai_* columns.
    - Expert reviewed sections remain unpopulated until specialist curation.
    - Revision #1 is recorded automatically.
    """
    try:
        case_study = synthesize_draft_case_study(
            db=db,
            xray_id=payload.xray_id,
            analysis_id=payload.analysis_id,
            custom_title=payload.custom_title,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

    return format_case_study_response(case_study)


# -------------------------------------------------------------
# 2. Academy Case Studies Search & Listing
# -------------------------------------------------------------

@router.get(
    "/cases",
    response_model=PaginatedResponse[CaseStudyResponse],
    summary="Search Veyra Academy educational case studies"
)
def list_cases(
    anatomical_region: Optional[str] = None,
    suspected_fracture_type: Optional[str] = None,
    publication_status: Optional[PublicationStatus] = None,
    review_status: Optional[ReviewStatus] = None,
    is_fracture_positive: Optional[bool] = None,
    search_query: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    """
    Search and filter case studies for Veyra Academy.
    - Students / unprivileged viewers can only access PUBLISHED case studies.
    - Doctors, Radiologists, and Admins can query drafts, pending reviews, and archives.
    """
    # Enforce publication visibility for non-staff
    allowed_internal_roles = {UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.RESEARCHER, UserRole.ADMIN}
    if current_user.role not in allowed_internal_roles:
        publication_status = PublicationStatus.PUBLISHED

    skip = (int(page) - 1) * int(page_size)
    items, total = list_case_studies(
        db=db,
        anatomical_region=anatomical_region,
        suspected_fracture_type=suspected_fracture_type,
        publication_status=publication_status,
        review_status=review_status,
        is_fracture_positive=is_fracture_positive,
        search_query=search_query,
        skip=skip,
        limit=int(page_size),
    )

    formatted_items = [format_case_study_response(cs) for cs in items]
    total_pages = math.ceil(total / int(page_size)) if total > 0 else 0

    return PaginatedResponse[CaseStudyResponse](
        items=formatted_items,
        total=total,
        page=int(page),
        page_size=int(page_size),
        total_pages=total_pages,
    )


# -------------------------------------------------------------
# 3. Retrieve Case Study Detail
# -------------------------------------------------------------

@router.get(
    "/cases/{case_id}",
    response_model=CaseStudyResponse,
    summary="Get case study details with signed X-ray URLs and literature"
)
def get_case_study(
    case_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    """
    Retrieves full case study record including all 17 requirements,
    signed URLs for associated radiographs, and linked research citations.
    """
    case_study = get_case_study_by_id(db, case_id)
    if not case_study:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case study {case_id} not found."
        )

    # Restrict unprivileged users from viewing unpublished drafts
    allowed_internal_roles = {UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.RESEARCHER, UserRole.ADMIN}
    if case_study.publication_status != PublicationStatus.PUBLISHED and current_user.role not in allowed_internal_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This case study is currently under specialist review and has not yet been published to Veyra Academy."
        )

    return format_case_study_response(case_study)


# -------------------------------------------------------------
# 4. Expert Specialist Review
# -------------------------------------------------------------

@router.post(
    "/cases/{case_id}/review",
    response_model=CaseStudyResponse,
    summary="Expert medical review and curation of AI case study"
)
def review_case(
    case_id: uuid.UUID,
    payload: CaseStudyReviewRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(
        require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN])
    ),
):
    """
    Enables qualified orthopaedic surgeons or radiologists to:
    1. Approve, reject, or request revision on AI-generated cases.
    2. Provide curated medical text without overwriting the AI draft.
    3. Document reviewer comments and corrections summary.
    4. Automatically records an immutable snapshot in case_study_revisions.
    """
    case_study = get_case_study_by_id(db, case_id)
    if not case_study:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case study {case_id} not found."
        )

    reviewed_cs = review_case_study(
        db=db,
        case_study=case_study,
        review_in=payload,
        reviewer_id=current_user.id,
    )

    return format_case_study_response(reviewed_cs)


# -------------------------------------------------------------
# 5. Publication Lifecycle Management
# -------------------------------------------------------------

@router.post(
    "/cases/{case_id}/publish",
    response_model=CaseStudyResponse,
    summary="Update case study publication status"
)
def publish_case(
    case_id: uuid.UUID,
    payload: CaseStudyPublishRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(
        require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN])
    ),
):
    """Publishes, unpublishes (draft), or archives a case study."""
    case_study = get_case_study_by_id(db, case_id)
    if not case_study:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case study {case_id} not found."
        )

    # Prevent publishing unapproved cases
    if payload.publication_status == PublicationStatus.PUBLISHED and case_study.review_status != ReviewStatus.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot publish a case study that has not been approved by a qualified medical reviewer."
        )

    updated_cs = update_case_study_publication(
        db=db,
        case_study=case_study,
        new_status=payload.publication_status,
        user_id=current_user.id,
    )

    return format_case_study_response(updated_cs)


# -------------------------------------------------------------
# 6. Associated X-rays & Literature Linkage
# -------------------------------------------------------------

@router.post(
    "/cases/{case_id}/xrays",
    response_model=CaseStudyResponse,
    summary="Associate an X-ray radiograph with the case study"
)
def link_xray(
    case_id: uuid.UUID,
    payload: CaseStudyLinkXrayRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(
        require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.RESEARCHER, UserRole.ADMIN])
    ),
):
    """Links an additional X-ray view (e.g. Lateral, AP, Mortise, Oblique) to a case study."""
    case_study = get_case_study_by_id(db, case_id)
    if not case_study:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case study {case_id} not found.")

    link_xray_to_case_study(
        db=db,
        case_study_id=case_id,
        xray_id=payload.xray_id,
        is_primary_view=payload.is_primary_view,
        view_label=payload.view_label,
    )
    db.refresh(case_study)
    return format_case_study_response(case_study)


@router.post(
    "/cases/{case_id}/papers",
    response_model=CaseStudyResponse,
    summary="Associate supporting scientific research paper with the case study"
)
def link_paper(
    case_id: uuid.UUID,
    payload: CaseStudyLinkPaperRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(
        require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.RESEARCHER, UserRole.ADMIN])
    ),
):
    """Links peer-reviewed literature or clinical guidelines to a case study."""
    case_study = get_case_study_by_id(db, case_id)
    if not case_study:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case study {case_id} not found.")

    link_paper_to_case_study(
        db=db,
        case_study_id=case_id,
        paper_id=payload.paper_id,
        relevance_notes=payload.relevance_notes,
    )
    db.refresh(case_study)
    return format_case_study_response(case_study)


# -------------------------------------------------------------
# 7. Research Paper Catalogue Endpoints
# -------------------------------------------------------------

@router.post(
    "/papers",
    response_model=ResearchPaperResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a peer-reviewed research paper in the repository"
)
@router.post(
    "/references",
    response_model=ResearchPaperResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a peer-reviewed research paper in the repository"
)
def create_paper_endpoint(
    payload: ResearchPaperCreate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(
        require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.RESEARCHER, UserRole.ADMIN])
    ),
):
    """Registers scientific literature with DOI, authors, journal, and title."""
    paper = create_research_paper(db, payload)
    return paper


@router.get(
    "/papers",
    response_model=PaginatedResponse[ResearchPaperResponse],
    summary="List registered scientific papers"
)
@router.get(
    "/references",
    response_model=PaginatedResponse[ResearchPaperResponse],
    summary="List registered scientific papers / references"
)
def list_papers_endpoint(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    """Browse catalogued medical research papers for case citations."""
    skip = (int(page) - 1) * int(page_size)
    items, total = list_research_papers(db, skip=skip, limit=int(page_size))
    total_pages = math.ceil(total / int(page_size)) if total > 0 else 0
    return PaginatedResponse[ResearchPaperResponse](
        items=items,
        total=total,
        page=int(page),
        page_size=int(page_size),
        total_pages=total_pages,
    )


# -------------------------------------------------------------
# 8. Revision History
# -------------------------------------------------------------

@router.get(
    "/cases/{case_id}/revisions",
    response_model=List[CaseStudyRevisionResponse],
    summary="Audit trail and revision snapshots for a case study"
)
def get_case_revisions(
    case_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(
        require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.RESEARCHER, UserRole.ADMIN])
    ),
):
    """Returns complete version history snapshots showing all expert edits and review comments."""
    case_study = get_case_study_by_id(db, case_id)
    if not case_study:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case study {case_id} not found.")

    revisions = list_case_study_revisions(db, case_id)
    return revisions
