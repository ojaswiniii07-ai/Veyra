"""
Veyra Platform - X-ray Repository Schemas
Enforces strict storage metadata, checksums, and signed-URL access.
"""
import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field

from app.models.enums import ImageFormat, ImageSource, ImageCategory, VerificationStatus

class ProcessingHistoryItem(BaseModel):
    timestamp: datetime
    event: str = Field(..., description="Action performed, e.g. UPLOADED, CHECKSUM_VERIFIED, DICOM_DEIDENTIFIED")
    actor_id: Optional[str] = None
    status: str = "success"
    details: Optional[Dict[str, Any]] = None

class XrayBase(BaseModel):
    anatomical_region: str = Field(..., example="upper_extremity")
    body_part: str = Field(..., example="wrist")
    format: ImageFormat = ImageFormat.DICOM
    image_metadata: Dict[str, Any] = Field(default_factory=dict, example={"resolution": "2048x2048", "bits_stored": 16})

class XrayClinicalUploadMetadata(XrayBase):
    """Metadata provided when patient or clinician uploads an X-ray for diagnosis."""
    patient_id: uuid.UUID
    source: ImageSource = ImageSource.PATIENT_UPLOAD

class XrayResearchUploadMetadata(XrayBase):
    """Metadata provided when an X-ray is submitted for research purposes."""
    patient_id: Optional[uuid.UUID] = None
    research_purpose: str = Field(..., example="Benchmarking distal radius fracture detection")
    contributor_id: uuid.UUID
    source: ImageSource = ImageSource.PATIENT_UPLOAD

class XrayReferenceIngestMetadata(XrayBase):
    """Metadata provided when ingesting reference datasets (e.g. MURA)."""
    dataset_name: str = Field(..., example="MURA-v1.1")
    dataset_split: str = Field(..., example="training")
    fracture_classification: Optional[str] = Field(None, example="distal_radius_fracture")
    expert_annotations: Optional[Dict[str, Any]] = None

class XrayResponse(BaseModel):
    id: uuid.UUID
    patient_id: Optional[uuid.UUID] = None
    storage_provider: str
    storage_bucket: str
    object_key: str
    storage_uri: str
    format: ImageFormat
    file_size_bytes: int
    checksum_sha256: str
    anatomical_region: str
    body_part: str
    upload_date: datetime
    source: ImageSource
    category: ImageCategory
    deidentified: bool
    verification_status: VerificationStatus
    image_metadata: Dict[str, Any]
    processing_history: List[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class XrayDetailResponse(XrayResponse):
    """Includes a fresh, short-lived signed URL for authorised callers."""
    signed_url: Optional[str] = None
    signed_url_expires_at: Optional[int] = None
    signed_url_ttl_seconds: Optional[int] = None

class XraySignedUrlResponse(BaseModel):
    xray_id: uuid.UUID
    signed_url: str
    expires_in_seconds: int
    expires_at_timestamp: int
    http_method: str = "GET"

class XrayVerificationUpdate(BaseModel):
    verification_status: Optional[VerificationStatus] = None
    deidentified: Optional[bool] = None
    notes: Optional[str] = None

class XrayEventCreate(BaseModel):
    event: str
    status: str = "success"
    details: Optional[Dict[str, Any]] = None
