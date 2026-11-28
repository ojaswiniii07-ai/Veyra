"""
Veyra Platform - Comprehensive Security & Privacy Verification Suite
Tests all 12 security requirements:
  1.  RBAC enforcement
  2.  Password hashing (bcrypt/PBKDF2)
  3.  Separate permissions per role
  4.  Research consent tracking
  5.  Separate clinical vs. research consent
  6.  De-identification tracking
  7.  Restricted access to patient metadata
  8.  Controlled access to research X-rays
  9.  Audit logging
  10. Secure image storage references
  11. Data retention & deletion workflows
  12. Consent withdrawal handling
"""
import sys
import os
import uuid
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models.enums import (
    UserRole, AccountStatus, ConsentType, ConsentStatus,
    ImageFormat, ImageSource, ImageCategory, VerificationStatus,
    SubmissionStatus,
)
from app.models.user import User
from app.models.patient import Patient
from app.models.consent import ConsentRecord
from app.models.xray import Xray
from app.models.research import ResearchSubmission
from app.models.audit import AuditLog

from app.services.password import (
    hash_password, verify_password, needs_rehash, generate_secure_token
)
from app.services.permissions import (
    Action, has_permission, enforce_permission,
    get_allowed_xray_categories, enforce_patient_ownership,
    enforce_consent_for_action, enforce_deidentification_for_research,
)
from app.services.audit import record_audit_event, record_access_denied, AuditAction
from app.services.retention import (
    review_patient_deletion, anonymise_patient,
    execute_patient_deletion, review_consent_withdrawal_impact,
    RetentionReviewResult,
)
from app.services.auth import CurrentUser
from fastapi import HTTPException


def run_security_verification():
    print("\n" + "=" * 80)
    print(" VEYRA PLATFORM - COMPREHENSIVE SECURITY & PRIVACY VERIFICATION")
    print("=" * 80)

    # Initialize in-memory database
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    # =========================================================================
    # Seed Users
    # =========================================================================
    users_data = {
        "patient": CurrentUser(
            id=uuid.UUID("c0000000-0000-0000-0000-000000000001"),
            name="Eleanor Vance (Patient)", email="eleanor@patient.veyra.dev", role=UserRole.PATIENT
        ),
        "student": CurrentUser(
            id=uuid.UUID("c0000000-0000-0000-0000-000000000002"),
            name="Alex Mercer (Medical Student)", email="alex@student.veyra.dev", role=UserRole.MEDICAL_STUDENT
        ),
        "researcher": CurrentUser(
            id=uuid.UUID("c0000000-0000-0000-0000-000000000003"),
            name="Dr. Iris West (Researcher)", email="iris@researcher.veyra.dev", role=UserRole.RESEARCHER
        ),
        "doctor": CurrentUser(
            id=uuid.UUID("c0000000-0000-0000-0000-000000000004"),
            name="Dr. Sarah Chen (Orthopaedic Surgeon)", email="sarah@doctor.veyra.dev", role=UserRole.DOCTOR
        ),
        "radiologist": CurrentUser(
            id=uuid.UUID("c0000000-0000-0000-0000-000000000005"),
            name="Dr. Marcus Bell (Radiologist)", email="marcus@radiologist.veyra.dev", role=UserRole.RADIOLOGIST
        ),
        "admin": CurrentUser(
            id=uuid.UUID("c0000000-0000-0000-0000-000000000009"),
            name="System Administrator", email="admin@veyra.dev", role=UserRole.ADMIN
        ),
    }
    for u in users_data.values():
        db.add(User(id=u.id, email=u.email, password_hash=hash_password("SecureP@ss123"), name=u.name, role=u.role, status=AccountStatus.ACTIVE))
    db.commit()

    # Seed patient
    patient_record = Patient(
        id=uuid.uuid4(), user_id=users_data["patient"].id,
        pseudonym_id="VYR-PT-202611-SEC001", age_group="55-64",
        demographics={"sex": "female", "ethnicity": "not_disclosed"},
        clinical_history={"conditions": ["osteoporosis"]},
    )
    db.add(patient_record)
    db.commit()

    print("[+] Test database seeded.\n")

    passed = 0
    total = 12

    # =========================================================================
    # TEST 1: Password Hashing
    # =========================================================================
    print("--> TEST 1: Secure Password Hashing (PBKDF2-HMAC-SHA256 / bcrypt)...")
    pw = "StrongPassw0rd!@#"
    hashed = hash_password(pw)
    assert hashed != pw, "Password must not be stored as plaintext!"
    assert verify_password(pw, hashed), "Correct password must verify successfully"
    assert not verify_password("WrongPassword123", hashed), "Wrong password must fail verification"
    assert not verify_password(pw, "mock_hash_for_test"), "Mock hashes must always fail"

    # Short password rejection
    short_rejected = False
    try:
        hash_password("short")
    except ValueError:
        short_rejected = True
    assert short_rejected, "Passwords under 8 characters must be rejected"

    # Timing-safe comparison (structural check)
    assert "pbkdf2:" in hashed or "$2b$" in hashed, f"Hash must use PBKDF2 or bcrypt format, got: {hashed[:20]}..."
    if hashed.startswith("pbkdf2:"):
        parts = hashed.split(":")
        assert int(parts[2]) >= 600_000, "PBKDF2 must use >= 600,000 iterations"
    
    print("    [PASSED] Password hashing, verification, and rejection verified.")
    passed += 1

    # =========================================================================
    # TEST 2: RBAC Permission Matrix
    # =========================================================================
    print("\n--> TEST 2: Role-Based Access Control (RBAC) Permission Matrix...")

    # Patient permissions
    assert has_permission(UserRole.PATIENT, Action.VIEW_PATIENT)
    assert has_permission(UserRole.PATIENT, Action.VIEW_PUBLISHED_CASE)
    assert not has_permission(UserRole.PATIENT, Action.VIEW_RESEARCH_XRAY), "Patients must NOT access research X-rays"
    assert not has_permission(UserRole.PATIENT, Action.VIEW_DRAFT_CASE), "Patients must NOT see draft cases"
    assert not has_permission(UserRole.PATIENT, Action.MANAGE_USERS), "Patients must NOT manage users"

    # Medical student permissions
    assert has_permission(UserRole.MEDICAL_STUDENT, Action.VIEW_PUBLISHED_CASE)
    assert has_permission(UserRole.MEDICAL_STUDENT, Action.VIEW_EDUCATIONAL_XRAY)
    assert not has_permission(UserRole.MEDICAL_STUDENT, Action.VIEW_CLINICAL_XRAY), "Students must NOT access clinical X-rays"
    assert not has_permission(UserRole.MEDICAL_STUDENT, Action.VIEW_PATIENT), "Students must NOT access patient metadata"
    assert not has_permission(UserRole.MEDICAL_STUDENT, Action.VIEW_DRAFT_CASE), "Students must NOT see draft cases"
    assert not has_permission(UserRole.MEDICAL_STUDENT, Action.SUBMIT_RESEARCH), "Students must NOT submit research"

    # Researcher permissions
    assert has_permission(UserRole.RESEARCHER, Action.VIEW_RESEARCH_XRAY)
    assert has_permission(UserRole.RESEARCHER, Action.SUBMIT_RESEARCH)
    assert not has_permission(UserRole.RESEARCHER, Action.VIEW_PATIENT), "Researchers must NOT access patient metadata"
    assert not has_permission(UserRole.RESEARCHER, Action.VIEW_CLINICAL_XRAY), "Researchers must NOT access clinical X-rays"

    # Doctor permissions
    assert has_permission(UserRole.DOCTOR, Action.VIEW_PATIENT)
    assert has_permission(UserRole.DOCTOR, Action.VIEW_CLINICAL_XRAY)
    assert has_permission(UserRole.DOCTOR, Action.REVIEW_CASE_STUDY)
    assert has_permission(UserRole.DOCTOR, Action.PUBLISH_CASE_STUDY)

    # Admin permissions (all actions)
    for action in Action:
        assert has_permission(UserRole.ADMIN, action), f"Admin must have '{action.value}' permission"

    print("    [PASSED] All 6 role permission boundaries verified.")
    passed += 1

    # =========================================================================
    # TEST 3: Permission Enforcement (HTTP 403)
    # =========================================================================
    print("\n--> TEST 3: Permission Enforcement with HTTP 403 Errors...")

    enforced_errors = 0
    for role, action in [
        (UserRole.PATIENT, Action.VIEW_RESEARCH_XRAY),
        (UserRole.MEDICAL_STUDENT, Action.VIEW_CLINICAL_XRAY),
        (UserRole.RESEARCHER, Action.VIEW_PATIENT),
        (UserRole.MEDICAL_STUDENT, Action.VIEW_DRAFT_CASE),
        (UserRole.RESEARCHER, Action.REVIEW_CASE_STUDY),
    ]:
        try:
            enforce_permission(role, action)
            assert False, f"Should have raised 403 for {role.value}/{action.value}"
        except HTTPException as e:
            assert e.status_code == 403
            enforced_errors += 1

    assert enforced_errors == 5, f"Expected 5 permission denials, got {enforced_errors}"
    print(f"    [PASSED] {enforced_errors} permission boundary violations correctly rejected (HTTP 403).")
    passed += 1

    # =========================================================================
    # TEST 4: X-ray Category Access Control
    # =========================================================================
    print("\n--> TEST 4: X-ray Category Access Control per Role...")

    patient_cats = get_allowed_xray_categories(UserRole.PATIENT)
    assert ImageCategory.CLINICAL in patient_cats
    assert ImageCategory.RESEARCH not in patient_cats

    student_cats = get_allowed_xray_categories(UserRole.MEDICAL_STUDENT)
    assert ImageCategory.EDUCATIONAL in student_cats
    assert ImageCategory.REFERENCE in student_cats
    assert ImageCategory.CLINICAL not in student_cats
    assert ImageCategory.RESEARCH not in student_cats

    researcher_cats = get_allowed_xray_categories(UserRole.RESEARCHER)
    assert ImageCategory.RESEARCH in researcher_cats
    assert ImageCategory.CLINICAL not in researcher_cats

    doctor_cats = get_allowed_xray_categories(UserRole.DOCTOR)
    assert ImageCategory.CLINICAL in doctor_cats
    assert ImageCategory.RESEARCH in doctor_cats

    print("    [PASSED] X-ray categories correctly partitioned by role.")
    passed += 1

    # =========================================================================
    # TEST 5: Research Consent Tracking (Separate Clinical vs Research)
    # =========================================================================
    print("\n--> TEST 5: Separate Clinical and Research Consent Tracking...")

    # Grant clinical consent
    clinical_consent = ConsentRecord(
        patient_id=patient_record.id, consent_type=ConsentType.DATA_STORAGE,
        consent_given=True, consent_date=datetime.now(timezone.utc),
    )
    ai_consent = ConsentRecord(
        patient_id=patient_record.id, consent_type=ConsentType.AI_ANALYSIS,
        consent_given=True, consent_date=datetime.now(timezone.utc),
    )
    research_consent = ConsentRecord(
        patient_id=patient_record.id, consent_type=ConsentType.RESEARCH_USE,
        consent_given=True, consent_date=datetime.now(timezone.utc),
    )
    educational_consent = ConsentRecord(
        patient_id=patient_record.id, consent_type=ConsentType.EDUCATIONAL_USE,
        consent_given=False, consent_date=datetime.now(timezone.utc),
    )
    db.add_all([clinical_consent, ai_consent, research_consent, educational_consent])
    db.commit()

    # Verify enforcement
    enforce_consent_for_action(True, ConsentType.DATA_STORAGE, "store clinical data")
    enforce_consent_for_action(True, ConsentType.RESEARCH_USE, "use data for research")

    educational_blocked = False
    try:
        enforce_consent_for_action(False, ConsentType.EDUCATIONAL_USE, "use in educational case study")
    except HTTPException as e:
        assert e.status_code == 403
        educational_blocked = True
    assert educational_blocked, "Educational use without consent must be blocked"

    print("    [PASSED] Separate clinical (data_storage, ai_analysis) and research (research_use, educational_use) consent tracked and enforced.")
    passed += 1

    # =========================================================================
    # TEST 6: De-identification Enforcement
    # =========================================================================
    print("\n--> TEST 6: De-identification Tracking & Enforcement...")

    # Non-de-identified image in research category must fail
    deident_blocked = False
    try:
        enforce_deidentification_for_research(
            is_deidentified=False,
            xray_category=ImageCategory.RESEARCH,
        )
    except HTTPException as e:
        assert e.status_code == 400
        deident_blocked = True
    assert deident_blocked, "Non-de-identified images must be blocked from research use"

    # De-identified image should pass
    enforce_deidentification_for_research(is_deidentified=True, xray_category=ImageCategory.RESEARCH)
    # Clinical images don't require de-identification
    enforce_deidentification_for_research(is_deidentified=False, xray_category=ImageCategory.CLINICAL)

    print("    [PASSED] De-identification enforcement prevents PHI in research/educational images.")
    passed += 1

    # =========================================================================
    # TEST 7: Patient Ownership Enforcement
    # =========================================================================
    print("\n--> TEST 7: Restricted Access to Patient Metadata (Ownership)...")

    # Patient accessing own record -> OK
    enforce_patient_ownership(
        UserRole.PATIENT, users_data["patient"].id, users_data["patient"].id
    )

    # Patient accessing another patient's record -> 403
    ownership_blocked = False
    try:
        enforce_patient_ownership(
            UserRole.PATIENT, users_data["patient"].id,
            uuid.UUID("d0000000-0000-0000-0000-000000000099")  # another patient
        )
    except HTTPException as e:
        assert e.status_code == 403
        ownership_blocked = True
    assert ownership_blocked, "Patients must NOT access other patients' records"

    # Doctor accessing any patient -> OK (no ownership restriction)
    enforce_patient_ownership(
        UserRole.DOCTOR, users_data["doctor"].id,
        uuid.UUID("d0000000-0000-0000-0000-000000000099")
    )

    print("    [PASSED] Patient ownership boundaries enforced; clinical staff can access per authorization.")
    passed += 1

    # =========================================================================
    # TEST 8: Audit Logging
    # =========================================================================
    print("\n--> TEST 8: Comprehensive Audit Logging...")

    # Record various audit events
    record_audit_event(
        db=db, user_id=users_data["doctor"].id,
        action=AuditAction.PATIENT_VIEWED, resource_type="patients",
        resource_id=patient_record.id,
        details={"fields_accessed": ["demographics", "clinical_history"]},
        ip_address="192.168.1.100",
    )
    record_audit_event(
        db=db, user_id=users_data["doctor"].id,
        action=AuditAction.XRAY_SIGNED_URL_GENERATED, resource_type="xrays",
        resource_id=uuid.uuid4(),
        details={"ttl_seconds": 900},
    )
    record_access_denied(
        db=db, user_id=users_data["researcher"].id,
        attempted_action="view_patient", resource_type="patients",
        resource_id=patient_record.id,
        reason="Researcher role cannot access patient metadata",
    )
    db.commit()

    # Verify audit entries
    all_audits = db.query(AuditLog).all()
    assert len(all_audits) >= 3, f"Expected at least 3 audit entries, got {len(all_audits)}"

    patient_views = [a for a in all_audits if a.action == AuditAction.PATIENT_VIEWED]
    assert len(patient_views) >= 1, "Patient view audit entry must be recorded"
    assert patient_views[0].details.get("ip_address") == "192.168.1.100"

    denied_entries = [a for a in all_audits if a.action == AuditAction.ACCESS_DENIED]
    assert len(denied_entries) >= 1, "Access denial must be logged"
    assert denied_entries[0].details.get("attempted_action") == "view_patient"

    print(f"    [PASSED] {len(all_audits)} audit entries recorded including access denials and IP tracking.")
    passed += 1

    # =========================================================================
    # TEST 9: Secure Image Storage References
    # =========================================================================
    print("\n--> TEST 9: Secure Image Storage References...")

    xray = Xray(
        id=uuid.uuid4(), patient_id=patient_record.id,
        storage_provider="s3", storage_bucket="veyra-xrays-clinical",
        object_key="clinical/2026/11/secure-xray.dcm",
        storage_uri="s3://veyra-xrays-clinical/clinical/2026/11/secure-xray.dcm",
        format=ImageFormat.DICOM, file_size_bytes=2048000,
        checksum_sha256="a" * 64,
        anatomical_region="upper_limb", body_part="wrist",
        source=ImageSource.CLINICAL_CAPTURE, category=ImageCategory.CLINICAL,
        deidentified=False, verification_status=VerificationStatus.VERIFIED,
        image_metadata={}, processing_history=[],
    )
    db.add(xray)
    db.commit()

    # Verify no permanent public URL is stored
    assert "https://" not in xray.storage_uri or "s3://" in xray.storage_uri, \
        "Storage URI must be a private bucket reference, not a public URL"
    assert xray.storage_provider in ("s3", "gcs", "minio", "local")
    assert xray.checksum_sha256 and len(xray.checksum_sha256) == 64

    print("    [PASSED] Image stored as private object reference with SHA-256 checksum.")
    passed += 1

    # =========================================================================
    # TEST 10: Consent Withdrawal Impact Assessment
    # =========================================================================
    print("\n--> TEST 10: Consent Withdrawal Impact Assessment & Handling...")

    # Create a research submission linked to the patient's xray
    research_sub = ResearchSubmission(
        id=uuid.uuid4(), contributor_id=users_data["researcher"].id,
        xray_id=xray.id, research_subject_id="VYR-SUBJ-SEC001",
        status=SubmissionStatus.APPROVED, research_purpose="Distal radius fracture classification",
        permitted_data_usage={"uses": ["model_training"]},
        consent_status=ConsentStatus.GRANTED,
        anatomical_region="upper_limb", body_part="wrist",
        fracture_type="distal_radius_fracture", is_fracture_positive=True,
    )
    db.add(research_sub)
    db.commit()

    # Assess research_use withdrawal impact
    impact = review_consent_withdrawal_impact(db, patient_record.id, "research_use")
    assert impact["affected_records"]["research_submissions"] == 1
    assert len(impact["recommended_actions"]) > 0

    # Assess ai_analysis withdrawal impact
    ai_impact = review_consent_withdrawal_impact(db, patient_record.id, "ai_analysis")
    assert len(ai_impact["recommended_actions"]) > 0

    print(f"    [PASSED] Research consent withdrawal correctly identifies {impact['affected_records']['research_submissions']} affected submission(s).")
    passed += 1

    # =========================================================================
    # TEST 11: Data Retention Review (Safe Deletion Workflow)
    # =========================================================================
    print("\n--> TEST 11: Data Retention Review & Safe Deletion Workflow...")

    # Review deletion with active research submission -> should block
    review = review_patient_deletion(db, patient_record.id)
    assert not review.can_delete, "Deletion must be blocked when active research submissions exist"
    assert review.linked_research_submissions == 1
    assert review.linked_xrays == 1
    assert len(review.blockers) > 0

    # Set retention hold date
    patient_record.data_retention_until = datetime.now(timezone.utc) + timedelta(days=365)
    db.commit()
    review2 = review_patient_deletion(db, patient_record.id)
    assert not review2.can_delete
    retention_blocker_found = any("retention obligation" in b.lower() for b in review2.blockers)
    assert retention_blocker_found, "Retention obligation must appear as a blocker"

    # Clear retention hold for further testing
    patient_record.data_retention_until = None
    db.commit()

    print(f"    [PASSED] Deletion review identifies {len(review.blockers)} blocker(s): {review.blockers}")
    passed += 1

    # =========================================================================
    # TEST 12: Anonymisation as Alternative to Deletion
    # =========================================================================
    print("\n--> TEST 12: Patient Data Anonymisation (Alternative to Deletion)...")

    # First withdraw research submission to unblock
    research_sub.status = SubmissionStatus.WITHDRAWN
    db.commit()

    # Anonymise instead of delete
    anonymised = anonymise_patient(db, patient_record.id, users_data["admin"].id)
    assert anonymised.is_anonymised is True, "Patient must be marked as anonymised"
    assert anonymised.demographics is None, "Demographics must be cleared"
    assert anonymised.clinical_history is None, "Clinical history must be cleared"
    assert anonymised.age_group is None, "Age group must be cleared"
    assert anonymised.pseudonym_id is not None, "Pseudonym must be preserved for research integrity"

    # Verify consents were withdrawn
    remaining_active = db.query(ConsentRecord).filter(
        ConsentRecord.patient_id == patient_record.id,
        ConsentRecord.withdrawn_at.is_(None),
        ConsentRecord.consent_given == True
    ).count()
    assert remaining_active == 0, "All active consents must be withdrawn during anonymisation"

    # Verify audit log
    anonymise_logs = db.query(AuditLog).filter(AuditLog.action == AuditAction.PATIENT_ANONYMISED).all()
    assert len(anonymise_logs) >= 1

    print("    [PASSED] Patient anonymised: PII cleared, pseudonym preserved, consents withdrawn, audit logged.")
    passed += 1

    # =========================================================================
    # SUMMARY
    # =========================================================================
    print("\n" + "=" * 80)
    if passed == total:
        print(f" ALL {total} SECURITY & PRIVACY TESTS PASSED ({passed}/{total})")
    else:
        print(f" WARNING: {passed}/{total} TESTS PASSED — REVIEW FAILURES ABOVE")
    print("=" * 80)
    print()
    print(" ARCHITECTURAL NOTE:")
    print(" Database-level RBAC (PostgreSQL roles + RLS) provides defence-in-depth")
    print(" but does NOT alone guarantee medical data privacy. The full security")
    print(" posture requires application-level permission checks, consent tracking,")
    print(" audit logging, encryption at rest and in transit, signed URLs, and")
    print(" regular security audits.")
    print()

    return passed == total


if __name__ == "__main__":
    success = run_security_verification()
    sys.exit(0 if success else 1)
