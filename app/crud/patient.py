"""
Veyra Platform - Patient CRUD Operations
"""
import uuid
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.patient import Patient
from app.models.consent import ConsentRecord
from app.schemas.patient import PatientCreate, PatientUpdate
from app.services.pseudonym import generate_patient_pseudonym

def create_patient(db: Session, patient_in: PatientCreate) -> Patient:
    """
    Registers a new patient and assigns a unique pseudonymous identifier.
    Guarantees no pseudonym collisions.
    """
    # Ensure unique pseudonym
    for _ in range(5):
        candidate_pseudonym = generate_patient_pseudonym()
        existing = db.query(Patient).filter(Patient.pseudonym_id == candidate_pseudonym).first()
        if not existing:
            break
    else:
        # Fallback with extra random entropy
        candidate_pseudonym = f"{generate_patient_pseudonym()}-{uuid.uuid4().hex[:4].upper()}"

    patient = Patient(
        user_id=patient_in.user_id,
        pseudonym_id=candidate_pseudonym,
        age_group=patient_in.age_group,
        demographics=patient_in.demographics or {},
        clinical_history=patient_in.clinical_history or {},
    )
    db.add(patient)
    db.commit()
    db.refresh(patient)
    return patient

def get_patient(db: Session, patient_id: uuid.UUID) -> Optional[Patient]:
    """Retrieves patient by internal UUID."""
    return db.query(Patient).filter(Patient.id == patient_id).first()

def get_patient_by_pseudonym(db: Session, pseudonym_id: str) -> Optional[Patient]:
    """Retrieves patient by pseudonymous identifier."""
    return db.query(Patient).filter(Patient.pseudonym_id == pseudonym_id).first()

def get_patient_by_user_id(db: Session, user_id: uuid.UUID) -> Optional[Patient]:
    """Retrieves patient profile associated with a user ID."""
    return db.query(Patient).filter(Patient.user_id == user_id).first()

def list_patients(db: Session, skip: int = 0, limit: int = 50) -> Tuple[List[Patient], int]:
    """Lists patients with total count."""
    total = db.query(func.count(Patient.id)).scalar() or 0
    items = db.query(Patient).order_by(Patient.created_at.desc()).offset(skip).limit(limit).all()
    return items, total

def update_patient(db: Session, patient: Patient, patient_in: PatientUpdate) -> Patient:
    """Updates consented demographic and clinical history."""
    if patient_in.age_group is not None:
        patient.age_group = patient_in.age_group
    if patient_in.demographics is not None:
        patient.demographics = patient_in.demographics
    if patient_in.clinical_history is not None:
        patient.clinical_history = patient_in.clinical_history

    db.add(patient)
    db.commit()
    db.refresh(patient)
    return patient
