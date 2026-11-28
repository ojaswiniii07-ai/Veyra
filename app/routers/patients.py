"""
Veyra Platform - Patients & Consent Router
Manages patient registration, pseudonymisation, metadata, and consent lifecycles.
"""
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.enums import UserRole, ConsentType, ImageCategory
from app.services.auth import CurrentUser, get_current_user, require_roles
from app.crud import (
    create_patient,
    get_patient,
    get_patient_by_pseudonym,
    get_patient_by_user_id,
    list_patients,
    update_patient,
    create_consent_record,
    get_active_consents,
    withdraw_consent,
    list_xrays_for_patient,
    generate_xray_signed_url,
)
from app.schemas.patient import (
    PatientCreate,
    PatientUpdate,
    PatientResponse,
    PatientDetailResponse,
)
from app.schemas.consent import (
    ConsentRecordCreate,
    ConsentRecordResponse,
    ConsentWithdrawRequest,
)
from app.schemas.xray import XrayDetailResponse
from app.schemas.common import MessageResponse, PaginatedResponse

router = APIRouter(prefix="/patients", tags=["Patients"])

@router.post(
    "",
    response_model=PatientResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new patient and assign unique pseudonymous identifier"
)
def register_patient(
    patient_in: PatientCreate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Registers a new patient:
    - Generates a cryptographically random, collision-resistant pseudonym (e.g. VYR-PT-202611-A8F92D).
    - Decouples medical records from direct user PII.
    - Stores consented demographics and clinical history.
    """
    # If a user is registering their own patient profile, enforce matching ID
    if current_user.role == UserRole.PATIENT and patient_in.user_id:
        if patient_in.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot register a patient profile for another user."
            )
    elif current_user.role == UserRole.PATIENT and not patient_in.user_id:
        patient_in.user_id = current_user.id

    patient = create_patient(db, patient_in)
    return patient

@router.get(
    "/{patient_id}",
    response_model=PatientDetailResponse,
    summary="Retrieve patient metadata, active consents, and X-ray count"
)
def get_patient_metadata(
    patient_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Retrieves complete patient metadata.
    Enforces privacy boundaries:
    - Patients may only access their own profile.
    - Doctors, radiologists, and admins can view patient profiles.
    """
    patient = get_patient(db, patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")

    # Access control
    if current_user.role == UserRole.PATIENT and patient.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to patient profile")

    active_consents = get_active_consents(db, patient.id)
    xray_count = len(patient.xrays)

    response = PatientDetailResponse.from_orm(patient)
    response.active_consents = [
        ConsentRecordResponse(
            id=c.id,
            patient_id=c.patient_id,
            consent_type=c.consent_type,
            consent_given=c.consent_given,
            consent_date=c.consent_date,
            expiry_date=c.expiry_date,
            document_storage_ref=c.document_storage_ref,
            withdrawn_at=c.withdrawn_at,
            is_active=True
        ) for c in active_consents
    ]
    response.xray_count = xray_count
    return response

@router.patch(
    "/{patient_id}",
    response_model=PatientResponse,
    summary="Update patient metadata and clinical history"
)
def update_patient_metadata(
    patient_id: uuid.UUID,
    patient_in: PatientUpdate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user)
):
    """Updates consented demographic details and clinical history."""
    patient = get_patient(db, patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")

    if current_user.role == UserRole.PATIENT and patient.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    return update_patient(db, patient, patient_in)

@router.get(
    "/{patient_id}/xrays",
    response_model=List[XrayDetailResponse],
    summary="Retrieve all X-rays associated with a patient"
)
def get_patient_xrays(
    patient_id: uuid.UUID,
    category: Optional[ImageCategory] = Query(None, description="Filter by category (e.g. clinical, research)"),
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Returns all X-rays associated with a patient.
    Generates time-limited signed URLs for each image record for authorised viewers.
    """
    patient = get_patient(db, patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")

    if current_user.role == UserRole.PATIENT and patient.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to patient X-rays")

    xrays = list_xrays_for_patient(db, patient_id, category=category)
    
    results = []
    for x in xrays:
        detail = XrayDetailResponse.from_orm(x)
        # Generate short-lived signed access URL
        signed = generate_xray_signed_url(x)
        detail.signed_url = signed["signed_url"]
        detail.signed_url_expires_at = signed["expires_at_timestamp"]
        detail.signed_url_ttl_seconds = signed["expires_in_seconds"]
        results.append(detail)
        
    return results

# -------------------------------------------------------------
# Consents Endpoints
# -------------------------------------------------------------

@router.post(
    "/{patient_id}/consents",
    response_model=ConsentRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a patient consent decision"
)
def record_consent(
    patient_id: uuid.UUID,
    consent_in: ConsentRecordCreate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Records a versioned, granular consent entry for data storage,
    AI analysis, research use, or data sharing.
    """
    patient = get_patient(db, patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")

    if current_user.role == UserRole.PATIENT and patient.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot record consent for another patient")

    consent = create_consent_record(db, patient_id, consent_in)
    return ConsentRecordResponse(
        id=consent.id,
        patient_id=consent.patient_id,
        consent_type=consent.consent_type,
        consent_given=consent.consent_given,
        consent_date=consent.consent_date,
        expiry_date=consent.expiry_date,
        document_storage_ref=consent.document_storage_ref,
        withdrawn_at=consent.withdrawn_at,
        is_active=consent.consent_given and consent.withdrawn_at is None
    )

@router.post(
    "/{patient_id}/consents/{consent_id}/withdraw",
    response_model=MessageResponse,
    summary="Withdraw a previously granted consent"
)
def revoke_consent(
    patient_id: uuid.UUID,
    consent_id: uuid.UUID,
    request: Optional[ConsentWithdrawRequest] = None,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Withdraws a consent record by stamping withdrawn_at.
    Retains record for regulatory and medical audit compliance.
    """
    patient = get_patient(db, patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")

    if current_user.role == UserRole.PATIENT and patient.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    consent = withdraw_consent(db, consent_id=consent_id, patient_id=patient_id)
    if not consent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consent record not found")

    return MessageResponse(message=f"Consent for {consent.consent_type.value} has been successfully withdrawn.")
