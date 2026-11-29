"""
Veyra Platform - Comprehensive Audit Logging Service
Provides append-only, immutable audit records for all sensitive
medical data access and modification events.

Every audit entry captures: WHO did WHAT to WHICH resource, WHEN, and HOW.
"""
import uuid
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

from app.models.audit import AuditLog


class AuditAction:
    """Standard audit action constants for consistent logging."""
    # Authentication
    LOGIN_SUCCESS = "auth.login_success"
    LOGIN_FAILED = "auth.login_failed"
    PASSWORD_CHANGED = "auth.password_changed"

    # Patient Records
    PATIENT_VIEWED = "patient.viewed"
    PATIENT_CREATED = "patient.created"
    PATIENT_UPDATED = "patient.updated"
    PATIENT_DELETION_REQUESTED = "patient.deletion_requested"
    PATIENT_ANONYMISED = "patient.anonymised"

    # Consent
    CONSENT_GRANTED = "consent.granted"
    CONSENT_DENIED = "consent.denied"
    CONSENT_WITHDRAWN = "consent.withdrawn"
    CONSENT_EXPIRED = "consent.expired"

    # X-rays
    XRAY_UPLOADED = "xray.uploaded"
    XRAY_VIEWED = "xray.viewed"
    XRAY_SIGNED_URL_GENERATED = "xray.signed_url_generated"
    XRAY_VERIFIED = "xray.verified"
    XRAY_DEIDENTIFIED = "xray.deidentified"

    # Research
    RESEARCH_SUBMITTED = "research.submitted"
    RESEARCH_REVIEWED = "research.reviewed"
    RESEARCH_WITHDRAWN = "research.withdrawn"
    RESEARCH_RETENTION_FLAGGED = "research.retention_flagged"

    # AI Analysis
    AI_ANALYSIS_STARTED = "ai.analysis_started"
    AI_ANALYSIS_COMPLETED = "ai.analysis_completed"

    # Case Studies
    CASE_STUDY_GENERATED = "case_study.generated"
    CASE_STUDY_REVIEWED = "case_study.reviewed"
    CASE_STUDY_PUBLISHED = "case_study.published"

    # Admin
    USER_ROLE_CHANGED = "admin.user_role_changed"
    USER_STATUS_CHANGED = "admin.user_status_changed"
    RETENTION_REVIEW_COMPLETED = "admin.retention_review_completed"
    DATA_DELETION_EXECUTED = "admin.data_deletion_executed"

    # Security Events
    ACCESS_DENIED = "security.access_denied"
    SUSPICIOUS_ACTIVITY = "security.suspicious_activity"


def record_audit_event(
    db: Session,
    user_id: Optional[uuid.UUID],
    action: str,
    resource_type: Optional[str] = None,
    resource_id: Optional[uuid.UUID] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> AuditLog:
    """
    Records an immutable audit log entry.

    Parameters:
        db: Database session
        user_id: UUID of the acting user (None for system events)
        action: Standardised action string from AuditAction
        resource_type: Table/entity name being accessed
        resource_id: UUID of the specific record
        details: Additional JSONB context (never include passwords or PHI)
        ip_address: Client IP for security analysis
        user_agent: Client user-agent string
    """
    enriched_details = details or {}
    if ip_address:
        enriched_details["ip_address"] = ip_address
    if user_agent:
        enriched_details["user_agent"] = user_agent

    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        timestamp=datetime.now(timezone.utc),
        details=enriched_details if enriched_details else None,
    )
    db.add(entry)
    db.flush([entry])  # Allocate the ID without committing the caller's transaction.
    # Audit logs are committed as part of the calling transaction
    # to ensure atomicity with the operation they're recording.
    return entry


def record_access_denied(
    db: Session,
    user_id: Optional[uuid.UUID],
    attempted_action: str,
    resource_type: str,
    resource_id: Optional[uuid.UUID] = None,
    reason: str = "Insufficient permissions",
) -> AuditLog:
    """Log a denied access attempt for security monitoring."""
    return record_audit_event(
        db=db,
        user_id=user_id,
        action=AuditAction.ACCESS_DENIED,
        resource_type=resource_type,
        resource_id=resource_id,
        details={
            "attempted_action": attempted_action,
            "denial_reason": reason,
        },
    )
