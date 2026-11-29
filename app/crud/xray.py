"""
Veyra Platform - X-ray Repository CRUD Operations
Handles X-ray record creation, storage references, verification, and signed URL generation.
"""
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Tuple, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.xray import Xray
from app.models.enums import ImageFormat, ImageSource, ImageCategory, VerificationStatus
from app.services.storage import storage_service

def create_xray_record(
    db: Session,
    patient_id: Optional[uuid.UUID],
    category: ImageCategory,
    source: ImageSource,
    anatomical_region: str,
    body_part: str,
    file_format: ImageFormat,
    file_bytes: bytes,
    original_filename: str,
    image_metadata: Optional[Dict[str, Any]] = None,
    actor_id: Optional[str] = None,
    *, commit: bool = True,
) -> Xray:
    """
    Uploads raw X-ray binary data to private object storage,
    computes SHA-256 checksum, generates storage references,
    and creates the database record with initial processing history.
    
    Actual binary is NEVER written to the database.
    """
    xray_id = uuid.uuid4()
    bucket = storage_service.determine_bucket_for_category(category.value)
    
    # Secure, partitioned object key
    suffix = original_filename.replace('\\', '/').rsplit('/', 1)[-1].replace(' ', '_')
    sanitized_filename = f"{xray_id}_{suffix}"
    object_key = storage_service.build_object_key(
        category=category.value,
        subfolder=str(patient_id or "unassigned"),
        filename=sanitized_filename
    )

    # Persist to private object storage
    file_size_bytes, checksum_sha256, storage_uri = storage_service.upload_file_bytes(
        bucket=bucket,
        object_key=object_key,
        data=file_bytes
    )

    now_iso = datetime.now(timezone.utc).isoformat()
    initial_history = [
        {
            "timestamp": now_iso,
            "event": "UPLOADED",
            "actor_id": actor_id,
            "status": "success",
            "details": {
                "file_size_bytes": file_size_bytes,
                "storage_provider": storage_service.provider,
                "storage_bucket": bucket,
                "format": file_format.value
            }
        },
        {
            "timestamp": now_iso,
            "event": "CHECKSUM_VERIFIED",
            "actor_id": "system",
            "status": "success",
            "details": {
                "algorithm": "SHA-256",
                "checksum": checksum_sha256
            }
        }
    ]

    xray = Xray(
        id=xray_id,
        patient_id=patient_id,
        storage_provider=storage_service.provider,
        storage_bucket=bucket,
        object_key=object_key,
        storage_uri=storage_uri,
        format=file_format,
        file_size_bytes=file_size_bytes,
        checksum_sha256=checksum_sha256,
        anatomical_region=anatomical_region,
        body_part=body_part,
        source=source,
        category=category,
        deidentified=False if category == ImageCategory.CLINICAL else True,
        verification_status=VerificationStatus.PENDING,
        image_metadata=image_metadata or {},
        processing_history=initial_history,
    )

    db.add(xray)
    if commit:
        db.commit()
        db.refresh(xray)
    return xray

def get_xray_by_id(db: Session, xray_id: uuid.UUID) -> Optional[Xray]:
    """Retrieves X-ray metadata by UUID."""
    return db.query(Xray).filter(Xray.id == xray_id).first()

def list_xrays_for_patient(
    db: Session, 
    patient_id: uuid.UUID,
    category: Optional[ImageCategory] = None
) -> List[Xray]:
    """Retrieves all X-rays linked to a given patient."""
    query = db.query(Xray).filter(Xray.patient_id == patient_id)
    if category:
        query = query.filter(Xray.category == category)
    return query.order_by(Xray.upload_date.desc()).all()

def query_xrays(
    db: Session,
    patient_id: Optional[uuid.UUID] = None,
    category: Optional[ImageCategory] = None,
    source: Optional[ImageSource] = None,
    verification_status: Optional[VerificationStatus] = None,
    deidentified: Optional[bool] = None,
    anatomical_region: Optional[str] = None,
    body_part: Optional[str] = None,
    skip: int = 0,
    limit: int = 50
) -> Tuple[List[Xray], int]:
    """
    Flexible filtering across clinical, research, and reference X-rays.
    Distinguishes patient uploads, research submissions, and reference images.
    """
    query = db.query(Xray)

    if patient_id:
        query = query.filter(Xray.patient_id == patient_id)
    if category:
        query = query.filter(Xray.category == category)
    if source:
        query = query.filter(Xray.source == source)
    if verification_status:
        query = query.filter(Xray.verification_status == verification_status)
    if deidentified is not None:
        query = query.filter(Xray.deidentified == deidentified)
    if anatomical_region:
        query = query.filter(Xray.anatomical_region.ilike(f"%{anatomical_region}%"))
    if body_part:
        query = query.filter(Xray.body_part.ilike(f"%{body_part}%"))

    total = query.count()
    items = query.order_by(Xray.upload_date.desc()).offset(skip).limit(limit).all()
    return items, total

def update_xray_verification(
    db: Session,
    xray: Xray,
    verification_status: Optional[VerificationStatus] = None,
    deidentified: Optional[bool] = None,
    notes: Optional[str] = None,
    actor_id: Optional[str] = None
) -> Xray:
    """Updates verification status and records an audit event in processing history."""
    changes = {}
    if verification_status is not None:
        changes["previous_verification"] = xray.verification_status.value
        xray.verification_status = verification_status
        changes["new_verification"] = verification_status.value

    if deidentified is not None:
        changes["previous_deidentified"] = xray.deidentified
        xray.deidentified = deidentified
        changes["new_deidentified"] = deidentified

    if notes:
        changes["notes"] = notes

    # Append to processing history
    history = list(xray.processing_history or [])
    history.append({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": "VERIFICATION_STATUS_UPDATED",
        "actor_id": actor_id,
        "status": "success",
        "details": changes
    })
    xray.processing_history = history

    db.add(xray)
    db.commit()
    db.refresh(xray)
    return xray

def add_processing_event(
    db: Session,
    xray: Xray,
    event: str,
    status: str = "success",
    details: Optional[Dict[str, Any]] = None,
    actor_id: Optional[str] = None
) -> Xray:
    """Appends an event to the image's processing history."""
    history = list(xray.processing_history or [])
    history.append({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "actor_id": actor_id,
        "status": status,
        "details": details or {}
    })
    xray.processing_history = history

    db.add(xray)
    db.commit()
    db.refresh(xray)
    return xray

def generate_xray_signed_url(xray: Xray, expires_in_seconds: Optional[int] = None) -> dict:
    """Generates a short-lived presigned URL for secure access."""
    return storage_service.generate_presigned_download_url(
        bucket=xray.storage_bucket,
        object_key=xray.object_key,
        expires_in_seconds=expires_in_seconds
    )
