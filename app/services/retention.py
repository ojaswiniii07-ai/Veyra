"""
Veyra Platform - Data Retention & Safe Deletion Service
Implements controlled data deletion workflows that respect:
  - Foreign key dependencies (never blindly delete)
  - Legal and regulatory retention obligations
  - Consent withdrawal impact assessment
  - Audit trail preservation (audit logs are NEVER deleted)
  - Anonymisation as an alternative to deletion
"""
import uuid
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.user import User
from app.models.patient import Patient
from app.models.consent import ConsentRecord
from app.models.xray import Xray
from app.models.research import ResearchSubmission
from app.models.enums import UserRole, SubmissionStatus
from app.services.audit import record_audit_event, AuditAction


class RetentionReviewResult:
    """Result of evaluating whether patient data can be safely deleted."""
    def __init__(self):
        self.can_delete: bool = True
        self.blockers: List[str] = []
        self.warnings: List[str] = []
        self.linked_research_submissions: int = 0
        self.linked_xrays: int = 0
        self.active_consents: int = 0
        self.retention_until: Optional[datetime] = None

    def add_blocker(self, reason: str):
        self.can_delete = False
        self.blockers.append(reason)

    def add_warning(self, reason: str):
        self.warnings.append(reason)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "can_delete": self.can_delete,
            "blockers": self.blockers,
            "warnings": self.warnings,
            "linked_research_submissions": self.linked_research_submissions,
            "linked_xrays": self.linked_xrays,
            "active_consents": self.active_consents,
            "retention_until": self.retention_until.isoformat() if self.retention_until else None,
        }


def review_patient_deletion(
    db: Session,
    patient_id: uuid.UUID,
) -> RetentionReviewResult:
    """
    Evaluates whether a patient's data can be safely deleted.
    Checks all foreign key dependencies and retention obligations.
    Does NOT actually delete anything.
    """
    result = RetentionReviewResult()

    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        result.add_blocker("Patient record not found.")
        return result

    # Check retention hold date
    if patient.data_retention_until:
        retention_date = patient.data_retention_until
        if retention_date.tzinfo is None:
            retention_date = retention_date.replace(tzinfo=timezone.utc)
        if retention_date > datetime.now(timezone.utc):
            result.retention_until = retention_date
            result.add_blocker(
                f"Statutory data retention period active until {retention_date.isoformat()}. "
                "Cannot delete before this date."
            )

    # Check linked X-rays
    xray_count = db.query(func.count(Xray.id)).filter(Xray.patient_id == patient_id).scalar()
    result.linked_xrays = xray_count
    if xray_count > 0:
        result.add_warning(
            f"Patient has {xray_count} linked X-ray records. "
            "X-ray patient_id will be SET NULL (images preserved for research if consented)."
        )

    # Check active research submissions linked through xrays
    research_count = db.query(func.count(ResearchSubmission.id)).join(
        Xray, ResearchSubmission.xray_id == Xray.id
    ).filter(
        Xray.patient_id == patient_id,
        ResearchSubmission.status.notin_([SubmissionStatus.WITHDRAWN, SubmissionStatus.REJECTED])
    ).scalar()
    result.linked_research_submissions = research_count
    if research_count > 0:
        result.add_blocker(
            f"Patient has {research_count} active research submissions. "
            "Research submissions must be withdrawn or reviewed before patient deletion. "
            "Consider anonymisation instead of deletion."
        )

    # Check active consents
    active_consent_count = db.query(func.count(ConsentRecord.id)).filter(
        ConsentRecord.patient_id == patient_id,
        ConsentRecord.consent_given == True,
        ConsentRecord.withdrawn_at.is_(None)
    ).scalar()
    result.active_consents = active_consent_count
    if active_consent_count > 0:
        result.add_warning(
            f"Patient has {active_consent_count} active consent records. "
            "These will be withdrawn as part of deletion."
        )

    return result


def anonymise_patient(
    db: Session,
    patient_id: uuid.UUID,
    admin_user_id: uuid.UUID,
) -> Patient:
    """
    Irreversibly anonymises patient data as an alternative to deletion.
    - Clears demographics, clinical_history
    - Preserves the pseudonymised record for research integrity
    - Does NOT delete linked X-rays or research submissions
    - Preserves audit trail
    """
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        raise ValueError(f"Patient {patient_id} not found.")

    if patient.is_anonymised:
        raise ValueError("Patient data has already been anonymised.")

    # Clear identifiable fields
    patient.demographics = None
    patient.clinical_history = None
    patient.age_group = None
    patient.is_anonymised = True

    # Withdraw all active consents
    active_consents = db.query(ConsentRecord).filter(
        ConsentRecord.patient_id == patient_id,
        ConsentRecord.consent_given == True,
        ConsentRecord.withdrawn_at.is_(None)
    ).all()
    for consent in active_consents:
        consent.withdrawn_at = datetime.now(timezone.utc)

    db.add(patient)
    db.commit()
    db.refresh(patient)

    # Record audit event
    record_audit_event(
        db=db,
        user_id=admin_user_id,
        action=AuditAction.PATIENT_ANONYMISED,
        resource_type="patients",
        resource_id=patient_id,
        details={
            "fields_cleared": ["demographics", "clinical_history", "age_group"],
            "consents_withdrawn": len(active_consents),
        },
    )
    db.commit()

    return patient


def execute_patient_deletion(
    db: Session,
    patient_id: uuid.UUID,
    admin_user_id: uuid.UUID,
    force: bool = False,
) -> Dict[str, Any]:
    """
    Executes controlled patient data deletion after retention review.
    
    Steps:
    1. Run retention review
    2. If blockers exist and force=False, return review result
    3. Withdraw all active consents
    4. SET NULL on linked X-ray patient_id references
    5. Delete consent records (cascade from patient)
    6. Delete patient record
    7. Record comprehensive audit trail
    
    NEVER deletes:
    - Audit log entries
    - Research submissions (must be explicitly withdrawn first)
    - X-ray image files or metadata (patient_id set to NULL)
    """
    review = review_patient_deletion(db, patient_id)
    
    if not force and not review.can_delete:
        return {
            "status": "blocked",
            "review": review.to_dict(),
            "message": "Deletion blocked. Review blockers before proceeding."
        }

    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        raise ValueError(f"Patient {patient_id} not found.")

    # Step 1: Withdraw all active consents
    db.query(ConsentRecord).filter(
        ConsentRecord.patient_id == patient_id,
        ConsentRecord.withdrawn_at.is_(None)
    ).update({"withdrawn_at": datetime.now(timezone.utc)}, synchronize_session=False)

    # Step 2: Unlink X-rays (SET NULL, preserving the image records)
    nullified_xrays = db.query(Xray).filter(Xray.patient_id == patient_id).update(
        {"patient_id": None}, synchronize_session=False
    )

    # Step 3: Record the deletion audit BEFORE deleting
    record_audit_event(
        db=db,
        user_id=admin_user_id,
        action=AuditAction.DATA_DELETION_EXECUTED,
        resource_type="patients",
        resource_id=patient_id,
        details={
            "pseudonym_id": patient.pseudonym_id,
            "xrays_unlinked": nullified_xrays,
            "review_result": review.to_dict(),
            "forced": force,
        },
    )

    # Step 4: Delete patient (cascades to consent_records)
    db.delete(patient)
    db.commit()

    return {
        "status": "deleted",
        "patient_id": str(patient_id),
        "xrays_unlinked": nullified_xrays,
        "message": "Patient data deleted. X-ray metadata preserved (patient_id nullified). Audit trail retained."
    }


def review_consent_withdrawal_impact(
    db: Session,
    patient_id: uuid.UUID,
    consent_type: str,
) -> Dict[str, Any]:
    """
    Assess the impact of withdrawing a specific consent type.
    Returns affected records and recommended actions.
    """
    impact: Dict[str, Any] = {
        "consent_type": consent_type,
        "affected_records": {},
        "recommended_actions": [],
    }

    if consent_type == "research_use":
        # Count research submissions that would need review
        affected_submissions = db.query(func.count(ResearchSubmission.id)).join(
            Xray, ResearchSubmission.xray_id == Xray.id
        ).filter(
            Xray.patient_id == patient_id,
            ResearchSubmission.status.notin_([SubmissionStatus.WITHDRAWN, SubmissionStatus.REJECTED])
        ).scalar()

        impact["affected_records"]["research_submissions"] = affected_submissions
        if affected_submissions > 0:
            impact["recommended_actions"].append(
                f"Review {affected_submissions} active research submission(s) for data usage compliance. "
                "Submissions will be flagged with retention_hold=true for manual review."
            )

    elif consent_type == "ai_analysis":
        impact["recommended_actions"].append(
            "Future AI analyses on this patient's X-rays will be blocked. "
            "Existing analysis results are preserved for clinical record integrity."
        )

    elif consent_type == "data_storage":
        impact["recommended_actions"].append(
            "Patient data retention must be reviewed. "
            "If no legal retention obligation exists, data should be anonymised or deleted."
        )

    elif consent_type == "educational_use":
        impact["recommended_actions"].append(
            "Patient's X-rays will no longer be eligible for educational case studies. "
            "Existing published case studies referencing this data should be reviewed."
        )

    return impact
