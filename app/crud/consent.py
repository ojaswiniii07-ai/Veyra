"""
Veyra Platform - Consent CRUD Operations
"""
import uuid
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.consent import ConsentRecord
from app.models.enums import ConsentType
from app.schemas.consent import ConsentRecordCreate

def create_consent_record(
    db: Session, 
    patient_id: uuid.UUID, 
    consent_in: ConsentRecordCreate
) -> ConsentRecord:
    """Records a new consent decision."""
    consent = ConsentRecord(
        patient_id=patient_id,
        consent_type=consent_in.consent_type,
        consent_given=consent_in.consent_given,
        consent_date=datetime.now(timezone.utc),
        expiry_date=consent_in.expiry_date,
        document_storage_ref=consent_in.document_storage_ref,
    )
    db.add(consent)
    db.commit()
    db.refresh(consent)
    return consent

def get_active_consents(db: Session, patient_id: uuid.UUID) -> List[ConsentRecord]:
    """
    Returns currently active, non-withdrawn, non-expired consents for a patient.
    """
    now = datetime.now(timezone.utc)
    return db.query(ConsentRecord).filter(
        ConsentRecord.patient_id == patient_id,
        ConsentRecord.consent_given == True,
        ConsentRecord.withdrawn_at.is_(None),
        (ConsentRecord.expiry_date.is_(None) | (ConsentRecord.expiry_date > now))
    ).all()

def has_active_consent(db: Session, patient_id: uuid.UUID, consent_type: ConsentType) -> bool:
    """Checks if a patient currently has active consent for a specific action."""
    now = datetime.now(timezone.utc)
    record = db.query(ConsentRecord).filter(
        ConsentRecord.patient_id == patient_id,
        ConsentRecord.consent_type == consent_type,
        ConsentRecord.consent_given == True,
        ConsentRecord.withdrawn_at.is_(None),
        (ConsentRecord.expiry_date.is_(None) | (ConsentRecord.expiry_date > now))
    ).first()
    return record is not None

def withdraw_consent(
    db: Session, 
    consent_id: uuid.UUID, 
    patient_id: Optional[uuid.UUID] = None
) -> Optional[ConsentRecord]:
    """
    Withdraws consent by stamping withdrawn_at timestamp.
    Does not delete the row to preserve medical audit trail.
    """
    query = db.query(ConsentRecord).filter(ConsentRecord.id == consent_id)
    if patient_id:
        query = query.filter(ConsentRecord.patient_id == patient_id)
        
    consent = query.first()
    if not consent:
        return None

    consent.withdrawn_at = datetime.now(timezone.utc)
    db.add(consent)
    db.commit()
    db.refresh(consent)
    return consent
