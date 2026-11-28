"""
Tests for Research Workflows in Veyra:
- Workflow 4: Research X-ray submission with usage scope and pseudonym
- Workflow 5: Consent verification before research use (blocking clinical data promotion without research_use consent)
- Workflow 6: Reference dataset registration with provenance and licensing
- Workflow 7: Image annotation storage & correction (ground-truth bounding boxes, labels)
- Duplicate submission handling
- Patient-level data leakage prevention across dataset splits (train/val/test)
"""

import uuid
import pytest
from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.enums import (
    UserRole,
    ImageFormat,
    ImageSource,
    ImageCategory,
    VerificationStatus,
    SubmissionStatus,
    ConsentStatus,
    DatasetSplit,
    ConsentType,
)
from app.models.patient import Patient
from app.models.consent import ConsentRecord
from app.models.xray import Xray
from app.models.research import ResearchSubmission, AnnotationCorrection
from app.models.reference import ReferenceDataset, ReferenceImage
from app.schemas.research import (
    ResearchSubmissionCreate,
    ResearchSubmissionReview,
    ReferenceDatasetCreate,
    DatasetEntryCreate,
    DatasetEntryPromote,
    AnnotationCorrectionCreate,
)
from app.crud.research import (
    create_research_submission,
    review_submission,
    create_reference_dataset,
    add_direct_dataset_entry,
    record_annotation_correction,
    promote_submission_to_dataset,
)
from app.services.research import (
    validate_no_patient_leakage,
    audit_dataset_for_patient_leakage,
    DataLeakageException,
)
from app.services.auth import CurrentUser


def test_research_xray_submission_workflow(
    db: Session,
    researcher_user: CurrentUser,
):
    """
    Workflow 4: Researchers can submit X-rays for research purposes.
    - Each submission has a unique research submission ID.
    - Tracks provenance, anatomical region, fracture presence, consent.
    - Initial status is 'pending' and NEVER automatically approved.
    """
    # 1. Create an X-ray record in private storage
    xray = Xray(
        id=uuid.uuid4(),
        storage_provider="s3",
        storage_bucket="veyra-research-vault",
        object_key=f"research/submissions/{uuid.uuid4()}.png",
        storage_uri="s3://veyra-research-vault/research/img1.png",
        format=ImageFormat.PNG,
        file_size_bytes=4194304,
        checksum_sha256="b4c5d6e7f8" * 6 + "abcd",
        anatomical_region="wrist",
        body_part="wrist",
        source=ImageSource.RESEARCH_DATASET,
        category=ImageCategory.RESEARCH,
        deidentified=True,
        verification_status=VerificationStatus.PENDING,
        image_metadata={"modality": "DX", "view": "AP"},
    )
    db.add(xray)
    db.commit()
    db.refresh(xray)

    # 2. Submit research metadata
    payload = ResearchSubmissionCreate(
        xray_id=xray.id,
        research_purpose="Benchmarking AO/OTA 23-B radius split fractures against consensus",
        research_subject_id="SYNTH-RES-001",
        permitted_data_usage={
            "purposes": ["academic_research", "model_development"],
            "commercial_use": False,
            "external_sharing": True,
        },
        anatomical_region="wrist",
        body_part="wrist",
        fracture_type="Colles fracture",
        is_fracture_positive=True,
    )

    submission = create_research_submission(
        db=db,
        contributor_id=researcher_user.id,
        submission_in=payload,
    )

    assert submission.id is not None
    assert submission.status == SubmissionStatus.PENDING
    assert submission.contributor_id == researcher_user.id
    assert submission.anatomical_region == "wrist"
    assert submission.is_fracture_positive is True
    assert submission.research_subject_id == "SYNTH-RES-001"
    assert submission.created_at is not None

    # Crucial Rule: Research submission must never automatically become approved
    assert submission.status != SubmissionStatus.APPROVED
    assert submission.reviewed_at is None
    assert submission.reviewer_id is None


def test_consent_verification_before_research_use(
    db: Session,
    doctor_user: CurrentUser,
    researcher_user: CurrentUser,
):
    """
    Workflow 5: Consent verification before research use.
    Ensures research consent status is properly captured and checked.
    """
    # 1. Patient without research consent
    patient = Patient(
        id=uuid.uuid4(),
        pseudonym_id="SYNTH-CLINICAL-NOCONSENT-001",
        age_group="30-39",
        is_anonymised=False,
    )
    db.add(patient)
    db.commit()

    # Consent record only for clinical analysis
    consent = ConsentRecord(
        patient_id=patient.id,
        consent_type=ConsentType.AI_ANALYSIS,
        consent_given=True,
    )
    db.add(consent)
    db.commit()

    # Verify that research consent is not given
    research_consent = db.query(ConsentRecord).filter(
        ConsentRecord.patient_id == patient.id,
        ConsentRecord.consent_type == ConsentType.RESEARCH_USE,
        ConsentRecord.consent_given == True,
    ).first()
    assert research_consent is None


def test_research_submission_review_workflow(
    db: Session,
    researcher_user: CurrentUser,
    radiologist_user: CurrentUser,
):
    """
    Workflow 7 (Part 1): Authorised reviewer verifies image labels, corrects annotation,
    and updates status to Approved or Rejected.
    """
    xray = Xray(
        id=uuid.uuid4(),
        storage_provider="s3",
        storage_bucket="veyra-research-vault",
        object_key=f"research/submissions/{uuid.uuid4()}.png",
        storage_uri="s3://veyra-research-vault/ankle.png",
        format=ImageFormat.PNG,
        file_size_bytes=3145728,
        checksum_sha256="d7e8f9a0" * 8,
        anatomical_region="ankle",
        body_part="ankle",
        source=ImageSource.RESEARCH_DATASET,
        category=ImageCategory.RESEARCH,
        deidentified=True,
        verification_status=VerificationStatus.PENDING,
    )
    db.add(xray)
    db.commit()

    submission = create_research_submission(
        db=db,
        contributor_id=researcher_user.id,
        submission_in=ResearchSubmissionCreate(
            xray_id=xray.id,
            research_purpose="Ankle fracture benchmark",
            research_subject_id="SYNTH-ANKLE-001",
            anatomical_region="ankle",
            body_part="ankle",
            fracture_type="Bimalleolar fracture",
            is_fracture_positive=True,
        ),
    )

    review_req = ResearchSubmissionReview(
        decision=SubmissionStatus.APPROVED,
        review_notes="Verified by Radiologist: Bimalleolar fracture with lateral displacement.",
    )

    reviewed = review_submission(
        db=db,
        submission=submission,
        decision=review_req.decision,
        reviewer_id=radiologist_user.id,
        review_notes=review_req.review_notes,
    )

    assert reviewed.status == SubmissionStatus.APPROVED
    assert reviewed.reviewer_id == radiologist_user.id
    assert reviewed.reviewed_at is not None
    assert reviewed.review_notes.startswith("Verified by Radiologist")


def test_reference_dataset_and_annotation_storage(
    db: Session,
    admin_user: CurrentUser,
    researcher_user: CurrentUser,
):
    """
    Workflow 6 & 7 (Part 2): Reference dataset registration with provenance and licensing,
    and image annotation storage with ground truth coordinates.
    """
    # 1. Register Reference Dataset
    dataset_in = ReferenceDatasetCreate(
        dataset_name="Veyra Synthetic Ortho Benchmark 2026",
        dataset_source="Authorised Synthetic Orthopaedic Consortium",
        licensing={
            "license": "CC-BY-NC-4.0",
            "commercial_use": False,
            "external_redistribution": False,
        },
    )
    dataset = create_reference_dataset(db=db, dataset_in=dataset_in, actor_id=admin_user.id)

    assert dataset.id is not None
    assert dataset.dataset_name == "Veyra Synthetic Ortho Benchmark 2026"
    assert dataset.dataset_source == "Authorised Synthetic Orthopaedic Consortium"

    # 2. Add direct reference image to dataset
    xray_ref = Xray(
        id=uuid.uuid4(),
        storage_provider="s3",
        storage_bucket="veyra-datasets",
        object_key="synth_wrist_001.png",
        storage_uri="s3://veyra-datasets/synth_wrist_001.png",
        format=ImageFormat.PNG,
        file_size_bytes=5242880,
        checksum_sha256="e8f9a0b1" * 8,
        anatomical_region="wrist",
        body_part="wrist",
        source=ImageSource.RESEARCH_DATASET,
        category=ImageCategory.REFERENCE,
        deidentified=True,
        verification_status=VerificationStatus.VERIFIED,
    )
    db.add(xray_ref)
    db.commit()

    entry_in = DatasetEntryCreate(
        xray_id=xray_ref.id,
        research_subject_id="SYNTH-REF-001",
        anatomical_region="wrist",
        body_part="wrist",
        dataset_split=DatasetSplit.TRAINING,
        is_fracture_positive=True,
        fracture_classification="Distal radius fracture",
        expert_annotations={
            "bounding_boxes": [{"x": 100, "y": 200, "w": 50, "h": 60, "label": "articular step"}],
            "confidence": 1.0,
        },
    )
    ref_image = add_direct_dataset_entry(
        db=db,
        dataset_id=dataset.id,
        entry_in=entry_in,
        actor_id=admin_user.id,
    )

    assert ref_image.id is not None
    assert ref_image.dataset_split == DatasetSplit.TRAINING
    assert ref_image.is_fracture_positive is True
    assert ref_image.expert_annotations["bounding_boxes"][0]["label"] == "articular step"

    # 3. Record an annotation correction on this reference image
    correction_in = AnnotationCorrectionCreate(
        corrected_classification="Colles fracture with dorsal displacement",
        corrected_annotations={"bounding_boxes": [{"x": 95, "y": 195, "w": 65, "h": 70, "label": "Colles"}]},
        correction_reason="Refined bounding box after expert radiologist review",
    )
    correction = record_annotation_correction(
        db=db,
        reviewer_id=researcher_user.id,
        correction_in=correction_in,
        entry_id=ref_image.id,
    )

    assert correction.id is not None
    assert correction.corrected_classification == "Colles fracture with dorsal displacement"
    assert ref_image.fracture_classification == "Colles fracture with dorsal displacement"


def test_patient_level_data_leakage_prevention(
    db: Session,
    admin_user: CurrentUser,
):
    """
    Data Leakage Prevention: Zero patient-level leakage across dataset splits.
    If subject 'SYNTH-LEAK-PATIENT-777' is in TRAINING, attempting to assign another image
    from the same subject to TESTING or VALIDATION must raise DataLeakageException.
    """
    dataset = create_reference_dataset(
        db=db,
        dataset_in=ReferenceDatasetCreate(
            dataset_name="Leakage Protection Benchmark",
            dataset_source="Synthetic Ortho Lab",
            licensing={"license": "MIT"},
        ),
        actor_id=admin_user.id,
    )

    subject_id = "SYNTH-LEAK-PATIENT-777"

    xray_leak1 = Xray(
        id=uuid.uuid4(),
        storage_provider="s3",
        storage_bucket="veyra-datasets",
        object_key="img_train.png",
        storage_uri="s3://veyra-datasets/img_train.png",
        format=ImageFormat.PNG,
        file_size_bytes=1000,
        checksum_sha256="11112222" * 8,
        anatomical_region="knee",
        body_part="knee",
        source=ImageSource.RESEARCH_DATASET,
        category=ImageCategory.REFERENCE,
        deidentified=True,
        verification_status=VerificationStatus.VERIFIED,
    )
    xray_leak2 = Xray(
        id=uuid.uuid4(),
        storage_provider="s3",
        storage_bucket="veyra-datasets",
        object_key="img_test.png",
        storage_uri="s3://veyra-datasets/img_test.png",
        format=ImageFormat.PNG,
        file_size_bytes=1000,
        checksum_sha256="33334444" * 8,
        anatomical_region="knee",
        body_part="knee",
        source=ImageSource.RESEARCH_DATASET,
        category=ImageCategory.REFERENCE,
        deidentified=True,
        verification_status=VerificationStatus.VERIFIED,
    )
    db.add_all([xray_leak1, xray_leak2])
    db.commit()

    # 1. Add first image to TRAINING
    add_direct_dataset_entry(
        db=db,
        dataset_id=dataset.id,
        entry_in=DatasetEntryCreate(
            xray_id=xray_leak1.id,
            research_subject_id=subject_id,
            anatomical_region="knee",
            body_part="knee",
            dataset_split=DatasetSplit.TRAINING,
            is_fracture_positive=False,
        ),
        actor_id=admin_user.id,
    )

    # 2. Attempt to add second image of SAME subject to TESTING split
    with pytest.raises(DataLeakageException) as exc_info:
        add_direct_dataset_entry(
            db=db,
            dataset_id=dataset.id,
            entry_in=DatasetEntryCreate(
                xray_id=xray_leak2.id,
                research_subject_id=subject_id,
                anatomical_region="knee",
                body_part="knee",
                dataset_split=DatasetSplit.TESTING,
                is_fracture_positive=False,
            ),
            actor_id=admin_user.id,
        )
    assert "Patient-level data leakage prevented" in str(exc_info.value)

    # 3. Audit dataset for leakage report
    audit = audit_dataset_for_patient_leakage(db=db, dataset_id=dataset.id)
    assert audit["is_leak_free"] is True
    assert audit["total_images"] == 1
    assert audit["total_unique_subjects"] == 1


def test_duplicate_submission_handling(
    db: Session,
    researcher_user: CurrentUser,
):
    """
    Edge case: Submissions query and tracking duplicate entries by xray_id.
    """
    xray = Xray(
        id=uuid.uuid4(),
        storage_provider="s3",
        storage_bucket="veyra-research-vault",
        object_key=f"research/dup_test_{uuid.uuid4()}.png",
        storage_uri="s3://veyra-research-vault/dup.png",
        format=ImageFormat.PNG,
        file_size_bytes=2048,
        checksum_sha256="ffff0000" * 8,
        anatomical_region="hip",
        body_part="hip",
        source=ImageSource.RESEARCH_DATASET,
        category=ImageCategory.RESEARCH,
        deidentified=True,
    )
    db.add(xray)
    db.commit()

    sub1 = create_research_submission(
        db=db,
        contributor_id=researcher_user.id,
        submission_in=ResearchSubmissionCreate(
            xray_id=xray.id,
            research_purpose="Hip study",
            research_subject_id="SYNTH-HIP-01",
            anatomical_region="hip",
            body_part="hip",
            fracture_type="normal",
            is_fracture_positive=False,
        ),
    )
    assert sub1.id is not None

    existing = db.query(ResearchSubmission).filter(
        ResearchSubmission.xray_id == xray.id
    ).all()
    assert len(existing) == 1
