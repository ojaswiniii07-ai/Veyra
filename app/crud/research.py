"""
Veyra Platform - Medical Research Data Management CRUD Operations
Handles submissions, peer review, curated datasets, label verification,
annotation corrections, patient leakage prevention, and modification audit history.
"""
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Tuple, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func, distinct

from app.models.research import ResearchSubmission, AnnotationCorrection
from app.models.reference import ReferenceDataset, ReferenceImage, DatasetModificationHistory
from app.models.xray import Xray
from app.models.enums import SubmissionStatus, ConsentStatus, VerificationStatus, DatasetSplit
from app.schemas.research import (
    ResearchSubmissionCreate,
    ReferenceDatasetCreate,
    DatasetEntryPromote,
    DatasetEntryCreate,
    AnnotationCorrectionCreate,
)
from app.services.pseudonym import generate_research_subject_pseudonym
from app.services.research import validate_no_patient_leakage

# -------------------------------------------------------------
# 1. Research Submissions
# -------------------------------------------------------------

def create_research_submission(
    db: Session,
    contributor_id: uuid.UUID,
    submission_in: ResearchSubmissionCreate
) -> ResearchSubmission:
    """
    Submits an X-ray for research purposes.
    - Generates de-identified research subject ID if not provided.
    - Captures permitted data usage restrictions and consent state.
    - Staged initially as PENDING (never automatically approved or placed in training sets).
    """
    # Verify X-ray existence
    xray = db.query(Xray).filter(Xray.id == submission_in.xray_id).first()
    if not xray:
        raise ValueError(f"Referenced X-ray {submission_in.xray_id} does not exist.")

    subject_id = submission_in.research_subject_id or generate_research_subject_pseudonym()

    submission = ResearchSubmission(
        contributor_id=contributor_id,
        xray_id=submission_in.xray_id,
        research_subject_id=subject_id,
        status=SubmissionStatus.PENDING,
        research_purpose=submission_in.research_purpose,
        permitted_data_usage=submission_in.permitted_data_usage or {},
        consent_status=ConsentStatus.GRANTED,
        anatomical_region=submission_in.anatomical_region,
        body_part=submission_in.body_part,
        fracture_type=submission_in.fracture_type,
        is_fracture_positive=submission_in.is_fracture_positive,
    )
    db.add(submission)
    db.commit()
    db.refresh(submission)
    return submission

def get_submission_by_id(db: Session, submission_id: uuid.UUID) -> Optional[ResearchSubmission]:
    """Retrieves a research submission by UUID."""
    return db.query(ResearchSubmission).filter(ResearchSubmission.id == submission_id).first()

def list_submissions(
    db: Session,
    contributor_id: Optional[uuid.UUID] = None,
    status: Optional[SubmissionStatus] = None,
    anatomical_region: Optional[str] = None,
    is_fracture_positive: Optional[bool] = None,
    skip: int = 0,
    limit: int = 50
) -> Tuple[List[ResearchSubmission], int]:
    """Queries research submissions with multi-attribute filtering."""
    query = db.query(ResearchSubmission)

    if contributor_id:
        query = query.filter(ResearchSubmission.contributor_id == contributor_id)
    if status:
        query = query.filter(ResearchSubmission.status == status)
    if anatomical_region:
        query = query.filter(ResearchSubmission.anatomical_region.ilike(f"%{anatomical_region}%"))
    if is_fracture_positive is not None:
        query = query.filter(ResearchSubmission.is_fracture_positive == is_fracture_positive)

    total = query.count()
    items = query.order_by(ResearchSubmission.submission_date.desc()).offset(skip).limit(limit).all()
    return items, total

def review_submission(
    db: Session,
    submission: ResearchSubmission,
    decision: SubmissionStatus,
    reviewer_id: uuid.UUID,
    review_notes: str
) -> ResearchSubmission:
    """
    Reviewer transitions a submission:
    - UNDER_REVIEW
    - APPROVED
    - REJECTED
    """
    submission.status = decision
    submission.reviewer_id = reviewer_id
    submission.review_notes = review_notes
    submission.reviewed_at = datetime.now(timezone.utc)

    db.add(submission)
    db.commit()
    db.refresh(submission)
    return submission

def withdraw_submission(
    db: Session,
    submission: ResearchSubmission
) -> ResearchSubmission:
    """Transitions a submission to WITHDRAWN status."""
    submission.status = SubmissionStatus.WITHDRAWN
    db.add(submission)
    db.commit()
    db.refresh(submission)
    return submission

# -------------------------------------------------------------
# 2. Curated Reference Datasets & Provenance
# -------------------------------------------------------------

def create_reference_dataset(
    db: Session,
    dataset_in: ReferenceDatasetCreate,
    actor_id: Optional[uuid.UUID] = None
) -> ReferenceDataset:
    """
    Registers a curated reference dataset with provenance and licensing terms.
    Initializes the dataset modification audit log.
    """
    existing = db.query(ReferenceDataset).filter(ReferenceDataset.dataset_name == dataset_in.dataset_name).first()
    if existing:
        raise ValueError(f"Dataset with name '{dataset_in.dataset_name}' already exists.")

    dataset = ReferenceDataset(
        dataset_name=dataset_in.dataset_name,
        dataset_source=dataset_in.dataset_source,
        licensing=dataset_in.licensing,
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)

    # Record creation in modification history
    log_dataset_modification(
        db=db,
        dataset_id=dataset.id,
        action="DATASET_CREATED",
        actor_id=actor_id,
        entry_id=None,
        details={
            "dataset_name": dataset.dataset_name,
            "source": dataset.dataset_source,
            "licensing": dataset.licensing
        }
    )

    return dataset

def get_reference_dataset_by_id(db: Session, dataset_id: uuid.UUID) -> Optional[ReferenceDataset]:
    return db.query(ReferenceDataset).filter(ReferenceDataset.id == dataset_id).first()

def list_reference_datasets(db: Session, skip: int = 0, limit: int = 50) -> Tuple[List[ReferenceDataset], int]:
    total = db.query(ReferenceDataset).count()
    items = db.query(ReferenceDataset).order_by(ReferenceDataset.created_at.desc()).offset(skip).limit(limit).all()
    return items, total

def get_dataset_stats(db: Session, dataset_id: uuid.UUID) -> Dict[str, int]:
    """Computes total images, unique subjects, and split distribution."""
    total_images = db.query(func.count(ReferenceImage.id)).filter(ReferenceImage.dataset_id == dataset_id).scalar() or 0
    total_subjects = db.query(func.count(distinct(ReferenceImage.research_subject_id))).filter(ReferenceImage.dataset_id == dataset_id).scalar() or 0
    
    train_count = db.query(func.count(ReferenceImage.id)).filter(
        ReferenceImage.dataset_id == dataset_id,
        ReferenceImage.dataset_split == DatasetSplit.TRAINING
    ).scalar() or 0

    val_count = db.query(func.count(ReferenceImage.id)).filter(
        ReferenceImage.dataset_id == dataset_id,
        ReferenceImage.dataset_split == DatasetSplit.VALIDATION
    ).scalar() or 0

    test_count = db.query(func.count(ReferenceImage.id)).filter(
        ReferenceImage.dataset_id == dataset_id,
        ReferenceImage.dataset_split == DatasetSplit.TESTING
    ).scalar() or 0

    return {
        "total_images": total_images,
        "total_subjects": total_subjects,
        "training_count": train_count,
        "validation_count": val_count,
        "testing_count": test_count,
    }

# -------------------------------------------------------------
# 3. Curated Dataset Entries & Non-Automatic Promotion
# -------------------------------------------------------------

def promote_submission_to_dataset(
    db: Session,
    dataset_id: uuid.UUID,
    promote_in: DatasetEntryPromote,
    actor_id: Optional[uuid.UUID] = None
) -> ReferenceImage:
    """
    EXPLICIT CURATION STEP:
    A research submission must NEVER automatically become a training dataset entry.
    
    Rules enforced:
    1. Submission must be in APPROVED status.
    2. Zero patient-level data leakage: The research_subject_id MUST NOT exist in any
       different split within this dataset.
    3. Audit event is permanently logged in dataset modification history.
    """
    dataset = get_reference_dataset_by_id(db, dataset_id)
    if not dataset:
        raise ValueError(f"Dataset {dataset_id} not found.")

    submission = get_submission_by_id(db, promote_in.submission_id)
    if not submission:
        raise ValueError(f"Research submission {promote_in.submission_id} not found.")

    # Rule 1: Must be explicitly approved first
    if submission.status != SubmissionStatus.APPROVED:
        raise ValueError(
            f"Cannot promote submission {submission.id} with status '{submission.status.value}'. "
            f"Submissions must be explicitly reviewed and set to 'approved' before dataset curation."
        )

    # Rule 2: Enforce patient-level data leakage prevention
    validate_no_patient_leakage(
        db=db,
        dataset_id=dataset_id,
        subject_id=submission.research_subject_id,
        target_split=promote_in.dataset_split
    )

    xray = submission.xray
    storage_uri = xray.storage_uri if xray else f"s3://veyra-xrays-research/{submission.id}.dcm"

    entry = ReferenceImage(
        dataset_id=dataset_id,
        research_subject_id=submission.research_subject_id,
        storage_uri=storage_uri,
        anatomical_region=submission.anatomical_region,
        body_part=submission.body_part,
        is_fracture_positive=submission.is_fracture_positive,
        fracture_classification=submission.fracture_type,
        expert_annotations=promote_in.expert_annotations or {},
        dataset_split=promote_in.dataset_split,
        source_submission_id=submission.id,
        verification_status=VerificationStatus.VERIFIED,
        verified_by=actor_id,
        verified_at=datetime.now(timezone.utc),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)

    # Record modification history
    log_dataset_modification(
        db=db,
        dataset_id=dataset_id,
        action="ENTRY_PROMOTED",
        actor_id=actor_id,
        entry_id=entry.id,
        details={
            "source_submission_id": str(submission.id),
            "research_subject_id": submission.research_subject_id,
            "assigned_split": promote_in.dataset_split.value,
            "fracture_classification": submission.fracture_type,
            "is_fracture_positive": submission.is_fracture_positive,
            "curator_notes": promote_in.notes
        }
    )

    return entry

def add_direct_dataset_entry(
    db: Session,
    dataset_id: uuid.UUID,
    entry_in: DatasetEntryCreate,
    actor_id: Optional[uuid.UUID] = None
) -> ReferenceImage:
    """Directly ingests a reference image, enforcing patient-level leakage validation."""
    dataset = get_reference_dataset_by_id(db, dataset_id)
    if not dataset:
        raise ValueError(f"Dataset {dataset_id} not found.")

    xray = db.query(Xray).filter(Xray.id == entry_in.xray_id).first()
    storage_uri = xray.storage_uri if xray else f"s3://veyra-xrays-reference/{entry_in.xray_id}.png"

    # Enforce patient-level leakage check
    validate_no_patient_leakage(
        db=db,
        dataset_id=dataset_id,
        subject_id=entry_in.research_subject_id,
        target_split=entry_in.dataset_split
    )

    entry = ReferenceImage(
        dataset_id=dataset_id,
        research_subject_id=entry_in.research_subject_id,
        storage_uri=storage_uri,
        anatomical_region=entry_in.anatomical_region,
        body_part=entry_in.body_part,
        is_fracture_positive=entry_in.is_fracture_positive,
        fracture_classification=entry_in.fracture_classification,
        expert_annotations=entry_in.expert_annotations or {},
        dataset_split=entry_in.dataset_split,
        verification_status=VerificationStatus.VERIFIED if actor_id else VerificationStatus.PENDING,
        verified_by=actor_id,
        verified_at=datetime.now(timezone.utc) if actor_id else None,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)

    log_dataset_modification(
        db=db,
        dataset_id=dataset_id,
        action="ENTRY_ADDED",
        actor_id=actor_id,
        entry_id=entry.id,
        details={
            "research_subject_id": entry_in.research_subject_id,
            "split": entry_in.dataset_split.value,
            "classification": entry_in.fracture_classification
        }
    )

    return entry

def list_dataset_entries(
    db: Session,
    dataset_id: uuid.UUID,
    split: Optional[DatasetSplit] = None,
    anatomical_region: Optional[str] = None,
    is_fracture_positive: Optional[bool] = None,
    skip: int = 0,
    limit: int = 50
) -> Tuple[List[ReferenceImage], int]:
    """Lists entries within a dataset with category and split filters."""
    query = db.query(ReferenceImage).filter(ReferenceImage.dataset_id == dataset_id)

    if split:
        query = query.filter(ReferenceImage.dataset_split == split)
    if anatomical_region:
        query = query.filter(ReferenceImage.anatomical_region.ilike(f"%{anatomical_region}%"))
    if is_fracture_positive is not None:
        query = query.filter(ReferenceImage.is_fracture_positive == is_fracture_positive)

    total = query.count()
    items = query.order_by(ReferenceImage.created_at.desc()).offset(skip).limit(limit).all()
    return items, total

# -------------------------------------------------------------
# 4. Label Verification & Annotation Corrections
# -------------------------------------------------------------

def record_annotation_correction(
    db: Session,
    reviewer_id: uuid.UUID,
    correction_in: AnnotationCorrectionCreate,
    submission_id: Optional[uuid.UUID] = None,
    entry_id: Optional[uuid.UUID] = None
) -> AnnotationCorrection:
    """
    Authorised reviewer corrects or refines an image's fracture classification
    or bounding box annotations.
    """
    previous_class = None
    previous_annos = None

    if entry_id:
        entry = db.query(ReferenceImage).filter(ReferenceImage.id == entry_id).first()
        if not entry:
            raise ValueError(f"Dataset entry {entry_id} not found.")
        previous_class = entry.fracture_classification
        previous_annos = entry.expert_annotations

        # Apply correction
        entry.fracture_classification = correction_in.corrected_classification
        entry.expert_annotations = correction_in.corrected_annotations
        entry.verification_status = VerificationStatus.VERIFIED
        entry.verified_by = reviewer_id
        entry.verified_at = datetime.now(timezone.utc)
        db.add(entry)

        log_dataset_modification(
            db=db,
            dataset_id=entry.dataset_id,
            action="ANNOTATION_CORRECTED",
            actor_id=reviewer_id,
            entry_id=entry.id,
            details={
                "previous_classification": previous_class,
                "corrected_classification": correction_in.corrected_classification,
                "reason": correction_in.correction_reason
            }
        )

    elif submission_id:
        sub = get_submission_by_id(db, submission_id)
        if not sub:
            raise ValueError(f"Submission {submission_id} not found.")
        previous_class = sub.fracture_type
        sub.fracture_type = correction_in.corrected_classification
        db.add(sub)

    correction = AnnotationCorrection(
        submission_id=submission_id,
        reference_image_id=entry_id,
        reviewer_id=reviewer_id,
        previous_classification=previous_class,
        corrected_classification=correction_in.corrected_classification,
        previous_annotations=previous_annos,
        corrected_annotations=correction_in.corrected_annotations,
        correction_reason=correction_in.correction_reason,
    )
    db.add(correction)
    db.commit()
    db.refresh(correction)
    return correction

# -------------------------------------------------------------
# 5. Dataset Modification Audit History
# -------------------------------------------------------------

def log_dataset_modification(
    db: Session,
    dataset_id: uuid.UUID,
    action: str,
    actor_id: Optional[uuid.UUID],
    entry_id: Optional[uuid.UUID],
    details: Dict[str, Any]
) -> DatasetModificationHistory:
    """Appends an immutable event to the dataset modification audit log."""
    history = DatasetModificationHistory(
        dataset_id=dataset_id,
        action=action,
        actor_id=actor_id,
        entry_id=entry_id,
        details=details or {},
    )
    db.add(history)
    db.commit()
    db.refresh(history)
    return history

def list_dataset_modifications(
    db: Session,
    dataset_id: uuid.UUID,
    skip: int = 0,
    limit: int = 50
) -> Tuple[List[DatasetModificationHistory], int]:
    """Retrieves full modification audit history for a dataset."""
    query = db.query(DatasetModificationHistory).filter(DatasetModificationHistory.dataset_id == dataset_id)
    total = query.count()
    items = query.order_by(DatasetModificationHistory.created_at.desc()).offset(skip).limit(limit).all()
    return items, total
