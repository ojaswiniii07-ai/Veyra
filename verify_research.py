"""
Veyra Platform - Comprehensive Medical Research Data Management Verification
Tests research submissions, 5-state lifecycle, provenance & licensing,
patient-level data leakage prevention, annotation corrections, and modification history.
"""
import sys
import os
import uuid
import json

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models.enums import (
    UserRole,
    SubmissionStatus,
    ImageCategory,
    ImageSource,
    ImageFormat,
    VerificationStatus,
    DatasetSplit,
    ConsentStatus
)
from app.services.auth import CurrentUser
from app.services.research import DataLeakageException
from app.schemas.research import (
    ResearchSubmissionCreate,
    ResearchSubmissionReview,
    ReferenceDatasetCreate,
    DatasetEntryPromote,
    DatasetEntryCreate,
    AnnotationCorrectionCreate,
)
from app.crud.xray import create_xray_record

# Router functions
from app.routers.research import (
    submit_research_xray,
    get_research_submissions,
    get_submission_detail,
    review_research_submission,
    withdraw_research_submission,
    register_dataset,
    get_datasets,
    get_dataset_detail,
    promote_submission,
    add_dataset_entry,
    get_dataset_entries,
    run_leakage_audit,
    record_correction,
    get_dataset_history,
)

def run_research_verification():
    print("\n" + "="*80, flush=True)
    print(" VEYRA MEDICAL RESEARCH DATA MANAGEMENT SYSTEM VERIFICATION", flush=True)
    print("="*80, flush=True)

    # Initialize in-memory test database
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    # User Contexts
    researcher = CurrentUser(
        id=uuid.UUID("b0000000-0000-0000-0000-000000000004"),
        name="Dr. Alan Grant",
        email="alan.grant@ortho-ai.edu",
        role=UserRole.RESEARCHER
    )
    reviewer = CurrentUser(
        id=uuid.UUID("b0000000-0000-0000-0000-000000000002"),
        name="Dr. Marcus Bell (Reviewing Radiologist)",
        email="marcus.bell@hospital.org",
        role=UserRole.RADIOLOGIST
    )
    admin = CurrentUser(
        id=uuid.UUID("a0000000-0000-0000-0000-000000000001"),
        name="Veyra Dataset Curator",
        email="curator@veyra.dev",
        role=UserRole.ADMIN
    )

    # Setup 2 test X-rays in object storage
    xray_1 = create_xray_record(
        db=db,
        patient_id=None,
        category=ImageCategory.RESEARCH,
        source=ImageSource.PATIENT_UPLOAD,
        anatomical_region="upper_extremity",
        body_part="wrist",
        file_format=ImageFormat.DICOM,
        file_bytes=b"MOCK_DICOM_RESEARCH_PAYLOAD_WRIST_1",
        original_filename="wrist_sub1.dcm",
        actor_id=str(researcher.id)
    )
    xray_2 = create_xray_record(
        db=db,
        patient_id=None,
        category=ImageCategory.RESEARCH,
        source=ImageSource.PATIENT_UPLOAD,
        anatomical_region="upper_extremity",
        body_part="wrist",
        file_format=ImageFormat.DICOM,
        file_bytes=b"MOCK_DICOM_RESEARCH_PAYLOAD_WRIST_2",
        original_filename="wrist_sub2.dcm",
        actor_id=str(researcher.id)
    )

    # -------------------------------------------------------------
    # 1. Researcher Submits X-ray for Research
    # -------------------------------------------------------------
    print("\n[TEST 1] Researcher Submits X-ray with Metadata, Usage, and Consent...", flush=True)
    sub_in = ResearchSubmissionCreate(
        xray_id=xray_1.id,
        research_purpose="Validation cohort for distal radius intra-articular step-off classification",
        research_subject_id="VYR-SUBJ-202611-ALPHA1",
        permitted_data_usage={
            "purposes": ["academic_research", "model_training", "benchmark_evaluation"],
            "commercial_use": False,
            "external_sharing": True
        },
        anatomical_region="upper_extremity",
        body_part="wrist",
        fracture_type="AO_23_B1_radius_fracture",
        is_fracture_positive=True
    )
    submission = submit_research_xray(submission_in=sub_in, db=db, current_user=researcher)
    print(f"  ✓ Submission Created Successfully!")
    print(f"    - Research Submission ID: {submission.id}")
    print(f"    - Subject Identifier:     {submission.research_subject_id}")
    print(f"    - Initial Status:         {submission.status.value}")
    print(f"    - Fracture Positive:      {submission.is_fracture_positive}")
    print(f"    - Permitted Usage:        {submission.permitted_data_usage['purposes']}")

    assert submission.status == SubmissionStatus.PENDING, "Initial submission status must be PENDING"
    assert submission.is_fracture_positive is True

    # -------------------------------------------------------------
    # 2. Multi-State Review Lifecycle (Pending -> Under Review -> Approved)
    # -------------------------------------------------------------
    print("\n[TEST 2] Reviewer Transitioning Submission Lifecycle (Pending -> Under Review -> Approved)...", flush=True)
    # Step 2a: Transition to under_review
    under_rev = review_research_submission(
        submission_id=submission.id,
        review_in=ResearchSubmissionReview(
            decision=SubmissionStatus.UNDER_REVIEW,
            review_notes="Assigned to Dr. Bell for image quality & de-identification compliance check."
        ),
        db=db,
        current_user=reviewer
    )
    print(f"  ✓ Transitioned to: {under_rev.status.value}")
    assert under_rev.status == SubmissionStatus.UNDER_REVIEW

    # Step 2b: Approve
    approved_sub = review_research_submission(
        submission_id=submission.id,
        review_in=ResearchSubmissionReview(
            decision=SubmissionStatus.APPROVED,
            review_notes="DICOM header verified sterile. Radiographic quality high. AO classification confirmed."
        ),
        db=db,
        current_user=reviewer
    )
    print(f"  ✓ Transitioned to: {approved_sub.status.value} by Reviewer {reviewer.name}")
    assert approved_sub.status == SubmissionStatus.APPROVED

    # -------------------------------------------------------------
    # 3. Rule Enforcement: Non-Automatic Dataset Inclusion
    # -------------------------------------------------------------
    print("\n[TEST 3] Verifying Approved Submission is NOT Automatically in Training Dataset...", flush=True)
    # Register a curated dataset
    dataset_in = ReferenceDatasetCreate(
        dataset_name="Veyra-Global-Orthopaedic-Benchmark-v1.0",
        dataset_source="Stanford/MGH Orthopaedic AI Collaboration & Veyra Network",
        licensing={
            "license": "CC-BY-NC-4.0",
            "permitted_uses": ["academic_research", "model_training", "validation"],
            "commercial_use_prohibited": True,
            "attribution_required": "Veyra Medical AI Consortium (2026)"
        }
    )
    dataset = register_dataset(dataset_in=dataset_in, db=db, current_user=admin)
    print(f"  ✓ Curated Dataset Registered: '{dataset.dataset_name}' (ID: {dataset.id})")
    print(f"    - Source Provenance: {dataset.dataset_source}")
    print(f"    - Licensing Terms:   {dataset.licensing['license']}")

    # Check dataset entries - must be 0!
    entries_res = get_dataset_entries(dataset_id=dataset.id, db=db, current_user=admin)
    print(f"  ✓ Dataset Entry Count immediately after submission approval: {entries_res.total}")
    assert entries_res.total == 0, "Approved research submissions must NEVER automatically appear in dataset entries!"

    # -------------------------------------------------------------
    # 4. Explicit Curation & Promotion into Training Split
    # -------------------------------------------------------------
    print("\n[TEST 4] Curator Explicitly Promotes Approved Submission into Training Split...", flush=True)
    promote_req = DatasetEntryPromote(
        submission_id=submission.id,
        dataset_split=DatasetSplit.TRAINING,
        expert_annotations={"ao_classification": "AO-23-B1", "bounding_box": {"x": 350, "y": 500, "w": 120, "h": 90}},
        notes="Promoted into primary training set for distal radius detection."
    )
    curated_entry = promote_submission(dataset_id=dataset.id, promote_in=promote_req, db=db, current_user=admin)
    print(f"  ✓ Submission Promoted to Dataset Entry! ID: {curated_entry.id}")
    print(f"    - Split:                {curated_entry.dataset_split.value}")
    print(f"    - Subject Identifier:   {curated_entry.research_subject_id}")
    print(f"    - Verification Status:  {curated_entry.verification_status.value}")
    print(f"    - Provenance Link:      Source Submission {curated_entry.source_submission_id}")

    # -------------------------------------------------------------
    # 5. Normal vs. Fracture-Positive Reference Images
    # -------------------------------------------------------------
    print("\n[TEST 5] Adding Normal / Control Reference Image to Dataset...", flush=True)
    normal_entry_in = DatasetEntryCreate(
        xray_id=xray_2.id,
        research_subject_id="VYR-SUBJ-202611-CONTROL99",
        anatomical_region="upper_extremity",
        body_part="wrist",
        is_fracture_positive=False,  # Normal / control image
        fracture_classification="normal",
        expert_annotations={"findings": "No acute fracture or dislocation. Normal carpal alignment."},
        dataset_split=DatasetSplit.TRAINING
    )
    normal_entry = add_dataset_entry(dataset_id=dataset.id, entry_in=normal_entry_in, db=db, current_user=admin)
    print(f"  ✓ Normal Control Image Ingested! ID: {normal_entry.id}")
    print(f"    - is_fracture_positive: {normal_entry.is_fracture_positive}")
    print(f"    - Classification:       {normal_entry.fracture_classification}")
    assert normal_entry.is_fracture_positive is False

    # -------------------------------------------------------------
    # 6. Patient-Level Data Leakage Prevention (Crucial Requirement)
    # -------------------------------------------------------------
    print("\n[TEST 6] Testing Patient-Level Data Leakage Prevention...", flush=True)
    print(f"  Subject '{submission.research_subject_id}' is currently in split: TRAINING.")
    print(f"  Attempting to assign a second X-ray of the SAME Subject to split: TESTING...")

    # Upload another X-ray for the SAME subject
    xray_leak_attempt = create_xray_record(
        db=db,
        patient_id=None,
        category=ImageCategory.RESEARCH,
        source=ImageSource.PATIENT_UPLOAD,
        anatomical_region="upper_extremity",
        body_part="wrist",
        file_format=ImageFormat.DICOM,
        file_bytes=b"MOCK_DICOM_FOLLOWUP_VISIT_SAME_PATIENT",
        original_filename="followup_lateral.dcm",
        actor_id=str(researcher.id)
    )

    leakage_entry_in = DatasetEntryCreate(
        xray_id=xray_leak_attempt.id,
        research_subject_id=submission.research_subject_id,  # SAME SUBJECT!
        anatomical_region="upper_extremity",
        body_part="wrist",
        is_fracture_positive=True,
        fracture_classification="AO_23_B1_radius_fracture",
        dataset_split=DatasetSplit.TESTING  # DIFFERENT SPLIT -> MUST FAIL!
    )

    leakage_caught = False
    try:
        add_dataset_entry(dataset_id=dataset.id, entry_in=leakage_entry_in, db=db, current_user=admin)
    except Exception as e:
        leakage_caught = True
        print(f"  ✓ LEAKAGE PREVENTED! Error caught: {getattr(e, 'detail', str(e))}")

    assert leakage_caught, "System failed to block patient-level data leakage across splits!"

    # Now verify that assigning the SAME subject to the SAME split (TRAINING) succeeds
    valid_entry_in = DatasetEntryCreate(
        xray_id=xray_leak_attempt.id,
        research_subject_id=submission.research_subject_id,  # SAME SUBJECT
        anatomical_region="upper_extremity",
        body_part="wrist",
        is_fracture_positive=True,
        fracture_classification="AO_23_B1_radius_fracture",
        dataset_split=DatasetSplit.TRAINING  # SAME SPLIT -> MUST SUCCEED!
    )
    same_split_entry = add_dataset_entry(dataset_id=dataset.id, entry_in=valid_entry_in, db=db, current_user=admin)
    print(f"  ✓ Legitimate multi-view image for same subject in same split allowed: ID {same_split_entry.id}")

    # Run dataset leakage audit
    audit = run_leakage_audit(dataset_id=dataset.id, db=db, current_user=admin)
    print(f"  ✓ Complete Dataset Leakage Audit: is_leak_free = {audit['is_leak_free']}, violations = {audit['violations_count']}")
    assert audit["is_leak_free"] is True

    # -------------------------------------------------------------
    # 7. Reviewer Label Verification & Annotation Corrections
    # -------------------------------------------------------------
    print("\n[TEST 7] Reviewer Corrects Annotation & Updates Label...", flush=True)
    correction_in = AnnotationCorrectionCreate(
        corrected_classification="AO/OTA 23-B1.3 (Volarly displaced partial articular fracture)",
        corrected_annotations={
            "bounding_box": {"x": 355, "y": 505, "w": 130, "h": 95},
            "articular_step_off_mm": 2.4,
            "ao_subclassification": "23-B1.3"
        },
        correction_reason="Sub-millimeter volar displacement noted on secondary review by orthopaedic radiologist."
    )
    correction = record_correction(
        entry_id=curated_entry.id,
        correction_in=correction_in,
        db=db,
        current_user=reviewer
    )
    print(f"  ✓ Annotation Correction Recorded! ID: {correction.id}")
    print(f"    - Previous Classification:  {correction.previous_classification}")
    print(f"    - Corrected Classification: {correction.corrected_classification}")
    print(f"    - Reason:                   {correction.correction_reason}")
    assert correction.corrected_classification.startswith("AO/OTA 23-B1.3")

    # -------------------------------------------------------------
    # 8. Dataset Modification History & Audit Trail
    # -------------------------------------------------------------
    print("\n[TEST 8] Reviewing Dataset Modification Audit Trail...", flush=True)
    history_res = get_dataset_history(dataset_id=dataset.id, db=db, current_user=admin)
    print(f"  ✓ Total Audit Events Logged for Dataset: {history_res.total}")
    for item in history_res.items:
        print(f"    - [{item.created_at.strftime('%H:%M:%S')}] {item.action}: {item.details}")

    actions = [item.action for item in history_res.items]
    assert "DATASET_CREATED" in actions
    assert "ENTRY_PROMOTED" in actions
    assert "ENTRY_ADDED" in actions
    assert "ANNOTATION_CORRECTED" in actions

    # -------------------------------------------------------------
    # 9. Withdrawal Lifecycle Test
    # -------------------------------------------------------------
    print("\n[TEST 9] Researcher Withdraws a Pending Submission...", flush=True)
    # Create a 3rd submission to withdraw
    sub3 = submit_research_xray(
        submission_in=ResearchSubmissionCreate(
            xray_id=xray_2.id,
            research_purpose="Withdrawn pilot trial",
            anatomical_region="upper_extremity",
            body_part="wrist",
            fracture_type="normal",
            is_fracture_positive=False
        ),
        db=db,
        current_user=researcher
    )
    withdrawn = withdraw_research_submission(submission_id=sub3.id, db=db, current_user=researcher)
    print(f"  ✓ Submission {withdrawn.id} status transitioned to: {withdrawn.status.value}")
    assert withdrawn.status == SubmissionStatus.WITHDRAWN

    print("\n" + "="*80, flush=True)
    print(" ALL 9 RESEARCH DATA MANAGEMENT TEST SUITES PASSED WITH ZERO ERRORS!", flush=True)
    print("="*80 + "\n", flush=True)

if __name__ == "__main__":
    run_research_verification()
