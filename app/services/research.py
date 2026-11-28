"""
Veyra Platform - Medical ML Dataset Integrity & Data Leakage Prevention Service
Guarantees zero patient-level data leakage across Training, Validation, and Testing splits.
"""
import uuid
from typing import Dict, Any, List, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func, distinct

from app.models.reference import ReferenceImage
from app.models.enums import DatasetSplit

class DataLeakageException(ValueError):
    """Raised when an operation would cause patient-level data leakage across dataset splits."""
    def __init__(self, subject_id: str, existing_split: str, attempted_split: str, message: str | None = None):
        self.subject_id = subject_id
        self.existing_split = existing_split
        self.attempted_split = attempted_split
        detail = message or (
            f"Patient-level data leakage prevented! Research Subject '{subject_id}' already has images assigned "
            f"to the '{existing_split}' split. All X-rays belonging to the same subject must reside in the exact same split "
            f"(attempted assignment: '{attempted_split}')."
        )
        super().__init__(detail)


def validate_no_patient_leakage(
    db: Session,
    dataset_id: uuid.UUID,
    subject_id: str,
    target_split: DatasetSplit
) -> bool:
    """
    Validates that assigning an X-ray of `subject_id` to `target_split` in `dataset_id`
    does not violate patient-level data independence.
    
    If the subject already exists in a different split in this dataset,
    raises DataLeakageException immediately.
    """
    existing_splits = db.query(ReferenceImage.dataset_split).filter(
        ReferenceImage.dataset_id == dataset_id,
        ReferenceImage.research_subject_id == subject_id
    ).distinct().all()

    for (split,) in existing_splits:
        if split != target_split:
            raise DataLeakageException(
                subject_id=subject_id,
                existing_split=split.value if hasattr(split, "value") else str(split),
                attempted_split=target_split.value if hasattr(target_split, "value") else str(target_split)
            )

    return True


def audit_dataset_for_patient_leakage(
    db: Session,
    dataset_id: uuid.UUID
) -> Dict[str, Any]:
    """
    Performs a full audit across all subjects in a dataset to guarantee
    zero patient-level leakage across training, validation, and testing splits.
    """
    # Group by subject and count distinct splits
    subject_split_counts = db.query(
        ReferenceImage.research_subject_id,
        func.count(distinct(ReferenceImage.dataset_split)).label("split_count")
    ).filter(
        ReferenceImage.dataset_id == dataset_id
    ).group_by(
        ReferenceImage.research_subject_id
    ).having(
        func.count(distinct(ReferenceImage.dataset_split)) > 1
    ).all()

    violations = []
    for subject_id, count in subject_split_counts:
        # Find all offending splits for this subject
        conflicting_entries = db.query(
            ReferenceImage.id,
            ReferenceImage.dataset_split
        ).filter(
            ReferenceImage.dataset_id == dataset_id,
            ReferenceImage.research_subject_id == subject_id
        ).all()

        splits_found = list({e.dataset_split.value for e in conflicting_entries})
        violations.append({
            "subject_id": subject_id,
            "conflicting_splits": splits_found,
            "entry_count": len(conflicting_entries),
            "entry_ids": [str(e.id) for e in conflicting_entries]
        })

    # Summary counts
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
        "dataset_id": str(dataset_id),
        "is_leak_free": len(violations) == 0,
        "total_images": total_images,
        "total_unique_subjects": total_subjects,
        "split_distribution": {
            "training": train_count,
            "validation": val_count,
            "testing": test_count
        },
        "violations_count": len(violations),
        "violations": violations
    }
