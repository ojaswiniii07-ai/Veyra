"""
Veyra Platform - RBAC Permission Matrix & Security Guards
Implements granular, table-level and action-level permission checks
that complement PostgreSQL RLS policies at the application layer.

Defence-in-depth: Database RLS alone does NOT guarantee medical data privacy.
Application-level checks are essential for:
  - Consent verification before data access
  - De-identification enforcement
  - Audit trail enrichment
  - Parameterised query enforcement (ORM handles this)
  - Business logic constraints (e.g. no publishing unapproved cases)
"""
import uuid
from enum import Enum
from typing import List, Optional, Set
from fastapi import HTTPException, status

from app.models.enums import UserRole, ConsentType, ImageCategory


# ============================================================
# 1. Permission Matrix
# ============================================================
# Defines which roles can perform which actions on which resources.

class Action(str, Enum):
    # Patient records
    VIEW_PATIENT = "view_patient"
    CREATE_PATIENT = "create_patient"
    UPDATE_PATIENT = "update_patient"
    DELETE_PATIENT = "delete_patient"

    # Consent
    VIEW_CONSENT = "view_consent"
    MANAGE_CONSENT = "manage_consent"

    # X-ray operations
    UPLOAD_CLINICAL_XRAY = "upload_clinical_xray"
    UPLOAD_RESEARCH_XRAY = "upload_research_xray"
    VIEW_CLINICAL_XRAY = "view_clinical_xray"
    VIEW_RESEARCH_XRAY = "view_research_xray"
    VIEW_REFERENCE_XRAY = "view_reference_xray"
    VIEW_EDUCATIONAL_XRAY = "view_educational_xray"
    VERIFY_XRAY = "verify_xray"

    # Research
    SUBMIT_RESEARCH = "submit_research"
    REVIEW_RESEARCH = "review_research"
    MANAGE_DATASETS = "manage_datasets"

    # AI Analysis
    RUN_AI_ANALYSIS = "run_ai_analysis"
    VIEW_AI_ANALYSIS = "view_ai_analysis"

    # Case Studies
    GENERATE_CASE_STUDY = "generate_case_study"
    REVIEW_CASE_STUDY = "review_case_study"
    PUBLISH_CASE_STUDY = "publish_case_study"
    VIEW_PUBLISHED_CASE = "view_published_case"
    VIEW_DRAFT_CASE = "view_draft_case"

    # Audit
    VIEW_AUDIT_LOGS = "view_audit_logs"

    # Admin
    MANAGE_USERS = "manage_users"
    MANAGE_RETENTION = "manage_retention"


# Permission matrix: role → set of allowed actions
_PERMISSION_MATRIX: dict[UserRole, Set[Action]] = {
    UserRole.PATIENT: {
        Action.VIEW_PATIENT,       # Own record only
        Action.VIEW_CONSENT,       # Own consents only
        Action.MANAGE_CONSENT,     # Own consents only
        Action.VIEW_CLINICAL_XRAY, # Own xrays only
        Action.VIEW_PUBLISHED_CASE,
    },

    UserRole.MEDICAL_STUDENT: {
        Action.VIEW_PUBLISHED_CASE,
        Action.VIEW_EDUCATIONAL_XRAY,
        Action.VIEW_REFERENCE_XRAY,
    },

    UserRole.RESEARCHER: {
        Action.UPLOAD_RESEARCH_XRAY,
        Action.VIEW_RESEARCH_XRAY,
        Action.VIEW_REFERENCE_XRAY,
        Action.VIEW_EDUCATIONAL_XRAY,
        Action.SUBMIT_RESEARCH,
        Action.VIEW_AI_ANALYSIS,
        Action.GENERATE_CASE_STUDY,
        Action.VIEW_PUBLISHED_CASE,
        Action.VIEW_DRAFT_CASE,
    },

    UserRole.DOCTOR: {
        Action.VIEW_PATIENT,
        Action.CREATE_PATIENT,
        Action.UPDATE_PATIENT,
        Action.VIEW_CONSENT,
        Action.UPLOAD_CLINICAL_XRAY,
        Action.UPLOAD_RESEARCH_XRAY,
        Action.VIEW_CLINICAL_XRAY,
        Action.VIEW_RESEARCH_XRAY,
        Action.VIEW_REFERENCE_XRAY,
        Action.VIEW_EDUCATIONAL_XRAY,
        Action.VERIFY_XRAY,
        Action.SUBMIT_RESEARCH,
        Action.REVIEW_RESEARCH,
        Action.MANAGE_DATASETS,
        Action.RUN_AI_ANALYSIS,
        Action.VIEW_AI_ANALYSIS,
        Action.GENERATE_CASE_STUDY,
        Action.REVIEW_CASE_STUDY,
        Action.PUBLISH_CASE_STUDY,
        Action.VIEW_PUBLISHED_CASE,
        Action.VIEW_DRAFT_CASE,
    },

    UserRole.RADIOLOGIST: {
        Action.VIEW_PATIENT,
        Action.VIEW_CONSENT,
        Action.UPLOAD_CLINICAL_XRAY,
        Action.UPLOAD_RESEARCH_XRAY,
        Action.VIEW_CLINICAL_XRAY,
        Action.VIEW_RESEARCH_XRAY,
        Action.VIEW_REFERENCE_XRAY,
        Action.VIEW_EDUCATIONAL_XRAY,
        Action.VERIFY_XRAY,
        Action.REVIEW_RESEARCH,
        Action.MANAGE_DATASETS,
        Action.RUN_AI_ANALYSIS,
        Action.VIEW_AI_ANALYSIS,
        Action.GENERATE_CASE_STUDY,
        Action.REVIEW_CASE_STUDY,
        Action.PUBLISH_CASE_STUDY,
        Action.VIEW_PUBLISHED_CASE,
        Action.VIEW_DRAFT_CASE,
    },

    UserRole.ADMIN: set(Action),  # Admins can do everything
}


def has_permission(role: UserRole, action: Action) -> bool:
    """Check if a role has permission to perform an action."""
    allowed = _PERMISSION_MATRIX.get(role, set())
    return action in allowed


def enforce_permission(role: UserRole, action: Action) -> None:
    """Raise 403 if the role lacks the required permission."""
    if not has_permission(role, action):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied. Role '{role.value}' does not have '{action.value}' permission."
        )


def get_allowed_xray_categories(role: UserRole) -> List[ImageCategory]:
    """Return the X-ray categories a role is authorised to access."""
    allowed = _PERMISSION_MATRIX.get(role, set())
    categories = []
    if Action.VIEW_CLINICAL_XRAY in allowed:
        categories.append(ImageCategory.CLINICAL)
    if Action.VIEW_RESEARCH_XRAY in allowed:
        categories.append(ImageCategory.RESEARCH)
    if Action.VIEW_REFERENCE_XRAY in allowed:
        categories.append(ImageCategory.REFERENCE)
    if Action.VIEW_EDUCATIONAL_XRAY in allowed:
        categories.append(ImageCategory.EDUCATIONAL)
    return categories


# ============================================================
# 2. Ownership Guards
# ============================================================
# Patients can only access their own data.

def enforce_patient_ownership(
    user_role: UserRole,
    user_id: uuid.UUID,
    record_owner_user_id: Optional[uuid.UUID]
) -> None:
    """
    For patient-role users, enforce that they can only access their own records.
    Clinical staff and admins bypass this check.
    """
    if user_role == UserRole.PATIENT:
        if record_owner_user_id is None or user_id != record_owner_user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients can only access their own records."
            )


# ============================================================
# 3. Consent Guards
# ============================================================

def enforce_consent_for_action(
    has_consent: bool,
    consent_type: ConsentType,
    action_description: str
) -> None:
    """
    Raise 403 if the required consent is not active.
    Application-level consent enforcement beyond database constraints.
    """
    if not has_consent:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Cannot proceed with '{action_description}'. "
                f"Required consent '{consent_type.value}' is not active or has been withdrawn."
            )
        )


# ============================================================
# 4. De-identification Guards
# ============================================================

def enforce_deidentification_for_research(
    is_deidentified: bool,
    xray_category: ImageCategory
) -> None:
    """
    Prevent non-de-identified images from being used in research or education.
    """
    restricted_categories = {ImageCategory.RESEARCH, ImageCategory.EDUCATIONAL, ImageCategory.REFERENCE}
    if xray_category in restricted_categories and not is_deidentified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"X-ray must be de-identified before it can be classified as '{xray_category.value}'. "
                "Remove all Protected Health Information (PHI) first."
            )
        )
