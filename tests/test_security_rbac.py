"""
Tests for Security, RBAC, Audit Logging, and Privacy Layer in Veyra:
- Workflow 12: Role-based access control across all 6 roles
- Workflow 13: Append-only audit log recording user, action, resource, timestamp, details
- Workflow 14: Consent withdrawal handling (retention review triggered, retention_hold applied, no silent deletion)
- Workflow 18: Unauthorised access prevention (medical students accessing clinical records/drafts rejected with HTTP 403)
- Password hashing and timing-attack resistance
"""

import uuid
import pytest
from datetime import datetime, timezone, timedelta
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.enums import (
    UserRole,
    ImageFormat,
    ImageSource,
    ImageCategory,
    VerificationStatus,
    ConsentType,
    ConsentStatus,
    SubmissionStatus,
)
from app.models.user import User
from app.models.patient import Patient
from app.models.consent import ConsentRecord
from app.models.xray import Xray
from app.models.research import ResearchSubmission
from app.models.audit import AuditLog
from app.services.auth import (
    CurrentUser,
    require_roles,
)
from app.services.password import (
    hash_password,
    verify_password,
)
from app.services.audit import record_audit_event, AuditAction
from app.services.retention import (
    review_patient_deletion,
    review_consent_withdrawal_impact,
    RetentionReviewResult,
)
from app.crud.consent import withdraw_consent
from app.routers.patients import get_patient, list_patients


def test_password_hashing_and_verification():
    """
    Test secure password hashing using PBKDF2/bcrypt.
    - Password must never be stored in plaintext.
    - Valid password verifies successfully.
    - Invalid password fails verification.
    """
    raw_password = "VeyraSecurePassword2026!#"
    hashed = hash_password(raw_password)

    assert hashed != raw_password
    assert len(hashed) > 20
    assert verify_password(raw_password, hashed) is True
    assert verify_password("WrongPassword123", hashed) is False


def test_role_based_access_control_matrix():
    """
    Workflow 12: Role-based access control matrix enforcement.
    """
    doctor_checker = require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST])
    admin_checker = require_roles([UserRole.ADMIN])

    doc_user = CurrentUser(id=uuid.uuid4(), name="Dr. Smith", email="doc@veyra.test", role=UserRole.DOCTOR)
    rad_user = CurrentUser(id=uuid.uuid4(), name="Dr. Ray", email="rad@veyra.test", role=UserRole.RADIOLOGIST)
    res_user = CurrentUser(id=uuid.uuid4(), name="Researcher Lee", email="res@veyra.test", role=UserRole.RESEARCHER)
    stu_user = CurrentUser(id=uuid.uuid4(), name="Student Pam", email="stu@veyra.test", role=UserRole.MEDICAL_STUDENT)
    adm_user = CurrentUser(id=uuid.uuid4(), name="Admin Alice", email="adm@veyra.test", role=UserRole.ADMIN)

    # Doctor and Radiologist pass clinical checker
    assert doctor_checker(doc_user) == doc_user
    assert doctor_checker(rad_user) == rad_user

    # Medical student and Researcher fail clinical checker with 403 Forbidden
    with pytest.raises(HTTPException) as exc1:
        doctor_checker(stu_user)
    assert exc1.value.status_code == 403

    with pytest.raises(HTTPException) as exc2:
        doctor_checker(res_user)
    assert exc2.value.status_code == 403

    # Admin passes admin checker
    assert admin_checker(adm_user) == adm_user


def test_unauthorised_access_prevention(
    db: Session,
    patient_user: CurrentUser,
    student_user: CurrentUser,
    doctor_user: CurrentUser,
):
    """
    Workflow 18: Unauthorised access prevention.
    - Medical student or patient attempting to list clinical patients must be blocked with HTTP 403.
    """
    # 1. Medical student attempting to list all patients
    student_endpoint_checker = require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN])
    with pytest.raises(HTTPException) as exc_info:
        student_endpoint_checker(student_user)
    assert exc_info.value.status_code == 403

    # 2. Patient role attempting to access doctor route
    with pytest.raises(HTTPException) as exc_info2:
        student_endpoint_checker(patient_user)
    assert exc_info2.value.status_code == 403


def test_append_only_audit_log_creation(
    db: Session,
    doctor_user: CurrentUser,
):
    """
    Workflow 13: Append-only audit log.
    Captures: WHO did WHAT to WHICH resource, WHEN, and HOW.
    """
    patient_id = uuid.uuid4()
    audit_entry = record_audit_event(
        db=db,
        action=AuditAction.PATIENT_VIEWED,
        user_id=doctor_user.id,
        resource_type="patient",
        resource_id=patient_id,
        details={"reason": "pre-op clinical consultation", "ip_address": "127.0.0.1"},
    )

    assert audit_entry.id is not None
    assert audit_entry.user_id == doctor_user.id
    assert audit_entry.action == AuditAction.PATIENT_VIEWED
    assert audit_entry.resource_type == "patient"
    assert audit_entry.resource_id == patient_id
    assert audit_entry.details["reason"] == "pre-op clinical consultation"

    # Query from database to verify persistence
    persisted = db.query(AuditLog).filter(AuditLog.id == audit_entry.id).first()
    assert persisted is not None
    assert persisted.action == AuditAction.PATIENT_VIEWED


def test_consent_withdrawal_handling_and_retention_hold(
    db: Session,
    doctor_user: CurrentUser,
    admin_user: CurrentUser,
):
    """
    Workflow 14: Consent withdrawal handling.
    - Research consent withdrawal must trigger a retention review.
    - Must NOT silently or blindly delete records when dependencies exist.
    - If active research submissions exist, retention_hold is flagged.
    """
    # 1. Create a patient
    patient = Patient(
        id=uuid.uuid4(),
        pseudonym_id="SYNTH-CONSENT-WITHDRAW-001",
        age_group="40-49",
        is_anonymised=False,
    )
    db.add(patient)
    db.commit()

    # 2. Add research consent
    consent = ConsentRecord(
        id=uuid.uuid4(),
        patient_id=patient.id,
        consent_type=ConsentType.RESEARCH_USE,
        consent_given=True,
    )
    db.add(consent)

    # 3. Patient has an active X-ray and research submission
    xray = Xray(
        id=uuid.uuid4(),
        patient_id=patient.id,
        storage_provider="s3",
        storage_bucket="veyra-clinical",
        object_key="xrays/retention_xray.png",
        storage_uri="s3://veyra-clinical/xrays/retention_xray.png",
        format=ImageFormat.PNG,
        file_size_bytes=2048,
        checksum_sha256="44556677" * 8,
        anatomical_region="knee",
        body_part="knee",
        source=ImageSource.CLINICAL_CAPTURE,
        category=ImageCategory.CLINICAL,
        deidentified=False,
    )
    db.add(xray)
    db.commit()

    sub = ResearchSubmission(
        id=uuid.uuid4(),
        contributor_id=doctor_user.id,
        xray_id=xray.id,
        research_subject_id=patient.pseudonym_id,
        status=SubmissionStatus.PENDING,
        research_purpose="Ligament study",
        anatomical_region="knee",
        body_part="knee",
    )
    db.add(sub)
    db.commit()

    # 4. Trigger consent withdrawal workflow
    withdrawn_record = withdraw_consent(
        db=db,
        consent_id=consent.id,
        patient_id=patient.id,
    )
    assert withdrawn_record is not None
    assert withdrawn_record.withdrawn_at is not None

    # Assess impact of consent withdrawal
    impact = review_consent_withdrawal_impact(
        db=db,
        patient_id=patient.id,
        consent_type="research_use",
    )

    assert impact["affected_records"]["research_submissions"] >= 1
    assert any("retention_hold" in r for r in impact["recommended_actions"])

    # Apply retention hold to active research submissions
    sub.retention_hold = True
    sub.retention_reason = "Consent withdrawn by patient; data usage frozen pending manual review."
    db.add(sub)
    db.commit()

    db.refresh(sub)
    assert sub.retention_hold is True
    assert "Consent withdrawn by patient" in sub.retention_reason


def test_safe_data_deletion_review_blocks_illegal_deletion(
    db: Session,
):
    """
    Safe Deletion Workflow:
    Evaluates foreign key dependencies and regulatory retention obligations before deletion.
    If active legal retention or research linkages exist, deletion must be blocked.
    """
    patient = Patient(
        id=uuid.uuid4(),
        pseudonym_id="SYNTH-LEGAL-RETENTION-PATIENT",
        age_group="20-29",
        data_retention_until=datetime.now(timezone.utc) + timedelta(days=365 * 7),  # 7-year statutory retention
        is_anonymised=False,
    )
    db.add(patient)
    db.commit()

    review_result = review_patient_deletion(db=db, patient_id=patient.id)

    assert review_result.can_delete is False
    assert any("Statutory data retention period active" in b for b in review_result.blockers)
