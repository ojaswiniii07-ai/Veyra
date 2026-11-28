"""
Veyra Platform - Medical Research Data Management Router
Coordinates research submissions, peer review, reference datasets,
label verification, annotation corrections, and patient leakage audits.
"""
import uuid
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.enums import (
    UserRole,
    SubmissionStatus,
    DatasetSplit,
    VerificationStatus
)
from app.services.auth import CurrentUser, get_current_user, require_roles
from app.services.research import audit_dataset_for_patient_leakage, DataLeakageException
from app.crud import (
    create_research_submission,
    get_submission_by_id,
    list_submissions,
    review_submission,
    withdraw_submission,
    create_reference_dataset,
    get_reference_dataset_by_id,
    list_reference_datasets,
    get_dataset_stats,
    promote_submission_to_dataset,
    add_direct_dataset_entry,
    list_dataset_entries,
    record_annotation_correction,
    list_dataset_modifications,
)
from app.schemas.research import (
    ResearchSubmissionCreate,
    ResearchSubmissionReview,
    ResearchSubmissionResponse,
    ReferenceDatasetCreate,
    ReferenceDatasetResponse,
    DatasetEntryPromote,
    DatasetEntryCreate,
    DatasetEntryResponse,
    AnnotationCorrectionCreate,
    AnnotationCorrectionResponse,
    DatasetModificationResponse,
)
from app.schemas.common import MessageResponse, PaginatedResponse

router = APIRouter(prefix="/research", tags=["Medical Research Data Management"])

# -------------------------------------------------------------
# 1. Research Submissions
# -------------------------------------------------------------

@router.post(
    "/submissions",
    response_model=ResearchSubmissionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit an X-ray for medical research and model development"
)
def submit_research_xray(
    submission_in: ResearchSubmissionCreate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.RESEARCHER, UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN]))
):
    try:
        submission = create_research_submission(
            db=db,
            contributor_id=current_user.id,
            submission_in=submission_in
        )
        return submission
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get(
    "/submissions",
    response_model=PaginatedResponse[ResearchSubmissionResponse],
    summary="List research submissions with lifecycle and pathology filters"
)
def get_research_submissions(
    status_filter: Optional[SubmissionStatus] = None,
    anatomical_region: Optional[str] = None,
    is_fracture_positive: Optional[bool] = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.RESEARCHER, UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN]))
):
    contributor_filter = current_user.id if current_user.role == UserRole.RESEARCHER else None

    skip = (max(1, int(page)) - 1) * int(page_size)
    items, total = list_submissions(
        db=db,
        contributor_id=contributor_filter,
        status=status_filter,
        anatomical_region=anatomical_region,
        is_fracture_positive=is_fracture_positive,
        skip=skip,
        limit=int(page_size)
    )

    total_pages = (total + int(page_size) - 1) // int(page_size) if total > 0 else 1

    return PaginatedResponse[ResearchSubmissionResponse](
        items=[ResearchSubmissionResponse.from_orm(s) for s in items],
        total=total,
        page=int(page),
        page_size=int(page_size),
        total_pages=total_pages
    )

@router.get(
    "/submissions/{submission_id}",
    response_model=ResearchSubmissionResponse,
    summary="Retrieve details for a specific research submission"
)
def get_submission_detail(
    submission_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.RESEARCHER, UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN]))
):
    submission = get_submission_by_id(db, submission_id)
    if not submission:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research submission not found.")

    if current_user.role == UserRole.RESEARCHER and submission.contributor_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this submission.")

    return submission

@router.post(
    "/submissions/{submission_id}/review",
    response_model=ResearchSubmissionResponse,
    summary="Authorised reviewer evaluates research submission"
)
def review_research_submission(
    submission_id: uuid.UUID,
    review_in: ResearchSubmissionReview,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN]))
):
    if review_in.decision not in (SubmissionStatus.UNDER_REVIEW, SubmissionStatus.APPROVED, SubmissionStatus.REJECTED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="Review decision must be 'under_review', 'approved', or 'rejected'."
        )

    submission = get_submission_by_id(db, submission_id)
    if not submission:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research submission not found.")

    reviewed = review_submission(
        db=db,
        submission=submission,
        decision=review_in.decision,
        reviewer_id=current_user.id,
        review_notes=review_in.review_notes
    )
    return reviewed

@router.post(
    "/submissions/{submission_id}/withdraw",
    response_model=ResearchSubmissionResponse,
    summary="Withdraw a research submission"
)
def withdraw_research_submission(
    submission_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.RESEARCHER, UserRole.ADMIN]))
):
    submission = get_submission_by_id(db, submission_id)
    if not submission:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research submission not found.")

    if current_user.role == UserRole.RESEARCHER and submission.contributor_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot withdraw another researcher's submission.")

    withdrawn = withdraw_submission(db, submission)
    return withdrawn

# -------------------------------------------------------------
# 2. Curated Reference Datasets & Provenance
# -------------------------------------------------------------

@router.post(
    "/datasets",
    response_model=ReferenceDatasetResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a curated reference dataset with provenance and licensing"
)
def register_dataset(
    dataset_in: ReferenceDatasetCreate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.ADMIN]))
):
    try:
        dataset = create_reference_dataset(db, dataset_in, actor_id=current_user.id)
        stats = get_dataset_stats(db, dataset.id)
        
        response = ReferenceDatasetResponse.from_orm(dataset)
        response.total_images = stats["total_images"]
        response.total_subjects = stats["total_subjects"]
        response.training_count = stats["training_count"]
        response.validation_count = stats["validation_count"]
        response.testing_count = stats["testing_count"]
        return response
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get(
    "/datasets",
    response_model=PaginatedResponse[ReferenceDatasetResponse],
    summary="List curated reference datasets with provenance and split counts"
)
def get_datasets(
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.RESEARCHER, UserRole.MEDICAL_STUDENT, UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN]))
):
    skip = (max(1, int(page)) - 1) * int(page_size)
    items, total = list_reference_datasets(db, skip=skip, limit=int(page_size))

    results = []
    for d in items:
        stats = get_dataset_stats(db, d.id)
        res = ReferenceDatasetResponse.from_orm(d)
        res.total_images = stats["total_images"]
        res.total_subjects = stats["total_subjects"]
        res.training_count = stats["training_count"]
        res.validation_count = stats["validation_count"]
        res.testing_count = stats["testing_count"]
        results.append(res)

    total_pages = (total + int(page_size) - 1) // int(page_size) if total > 0 else 1

    return PaginatedResponse[ReferenceDatasetResponse](
        items=results,
        total=total,
        page=int(page),
        page_size=int(page_size),
        total_pages=total_pages
    )

@router.get(
    "/datasets/{dataset_id}",
    response_model=ReferenceDatasetResponse,
    summary="Retrieve curated reference dataset metadata and split distribution"
)
def get_dataset_detail(
    dataset_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.RESEARCHER, UserRole.MEDICAL_STUDENT, UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN]))
):
    dataset = get_reference_dataset_by_id(db, dataset_id)
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    stats = get_dataset_stats(db, dataset.id)
    res = ReferenceDatasetResponse.from_orm(dataset)
    res.total_images = stats["total_images"]
    res.total_subjects = stats["total_subjects"]
    res.training_count = stats["training_count"]
    res.validation_count = stats["validation_count"]
    res.testing_count = stats["testing_count"]
    return res

# -------------------------------------------------------------
# 3. Dataset Entries & Promotion (Non-Automatic)
# -------------------------------------------------------------

@router.post(
    "/datasets/{dataset_id}/entries/promote",
    response_model=DatasetEntryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Curate and promote an APPROVED submission into a dataset split"
)
def promote_submission(
    dataset_id: uuid.UUID,
    promote_in: DatasetEntryPromote,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.ADMIN]))
):
    try:
        entry = promote_submission_to_dataset(
            db=db,
            dataset_id=dataset_id,
            promote_in=promote_in,
            actor_id=current_user.id
        )
        return entry
    except DataLeakageException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.post(
    "/datasets/{dataset_id}/entries",
    response_model=DatasetEntryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Directly ingest reference X-ray into a dataset split"
)
def add_dataset_entry(
    dataset_id: uuid.UUID,
    entry_in: DatasetEntryCreate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.ADMIN]))
):
    try:
        entry = add_direct_dataset_entry(
            db=db,
            dataset_id=dataset_id,
            entry_in=entry_in,
            actor_id=current_user.id
        )
        return entry
    except DataLeakageException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get(
    "/datasets/{dataset_id}/entries",
    response_model=PaginatedResponse[DatasetEntryResponse],
    summary="List dataset entries partitioned by split and pathology"
)
def get_dataset_entries(
    dataset_id: uuid.UUID,
    split: Optional[DatasetSplit] = None,
    anatomical_region: Optional[str] = None,
    is_fracture_positive: Optional[bool] = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.RESEARCHER, UserRole.MEDICAL_STUDENT, UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN]))
):
    skip = (max(1, int(page)) - 1) * int(page_size)
    items, total = list_dataset_entries(
        db=db,
        dataset_id=dataset_id,
        split=split,
        anatomical_region=anatomical_region,
        is_fracture_positive=is_fracture_positive,
        skip=skip,
        limit=int(page_size)
    )

    total_pages = (total + int(page_size) - 1) // int(page_size) if total > 0 else 1

    return PaginatedResponse[DatasetEntryResponse](
        items=[DatasetEntryResponse.from_orm(e) for e in items],
        total=total,
        page=int(page),
        page_size=int(page_size),
        total_pages=total_pages
    )

# -------------------------------------------------------------
# 4. Patient-Level Data Leakage Audit
# -------------------------------------------------------------

@router.get(
    "/datasets/{dataset_id}/leakage-audit",
    summary="Audit dataset splits for patient-level data leakage",
    response_model=dict
)
def run_leakage_audit(
    dataset_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.RESEARCHER, UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN]))
):
    dataset = get_reference_dataset_by_id(db, dataset_id)
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    audit_result = audit_dataset_for_patient_leakage(db, dataset_id)
    return audit_result

# -------------------------------------------------------------
# 5. Label Verification & Annotation Corrections
# -------------------------------------------------------------

@router.post(
    "/entries/{entry_id}/corrections",
    response_model=AnnotationCorrectionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Authorised reviewer records an annotation correction"
)
def record_correction(
    entry_id: uuid.UUID,
    correction_in: AnnotationCorrectionCreate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN]))
):
    try:
        correction = record_annotation_correction(
            db=db,
            reviewer_id=current_user.id,
            correction_in=correction_in,
            entry_id=entry_id
        )
        return correction
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

# -------------------------------------------------------------
# 6. Dataset Modification History
# -------------------------------------------------------------

@router.get(
    "/datasets/{dataset_id}/history",
    response_model=PaginatedResponse[DatasetModificationResponse],
    summary="Retrieve dataset modification audit history"
)
def get_dataset_history(
    dataset_id: uuid.UUID,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.RESEARCHER, UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN]))
):
    dataset = get_reference_dataset_by_id(db, dataset_id)
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    skip = (max(1, int(page)) - 1) * int(page_size)
    items, total = list_dataset_modifications(db, dataset_id, skip=skip, limit=int(page_size))

    total_pages = (total + int(page_size) - 1) // int(page_size) if total > 0 else 1

    return PaginatedResponse[DatasetModificationResponse](
        items=[DatasetModificationResponse.from_orm(m) for m in items],
        total=total,
        page=int(page),
        page_size=int(page_size),
        total_pages=total_pages
    )
