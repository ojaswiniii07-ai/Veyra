"""
Veyra Platform - Medical Research Data Management Schemas
"""
import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field

from app.models.enums import SubmissionStatus, ConsentStatus, VerificationStatus, DatasetSplit

# -------------------------------------------------------------
# 1. Research Submission Schemas
# -------------------------------------------------------------

class ResearchSubmissionCreate(BaseModel):
    xray_id: uuid.UUID = Field(..., description="ID of the uploaded research X-ray")
    research_purpose: str = Field(..., example="Benchmarking AO/OTA 23-B radius split fractures against radiologist consensus")
    research_subject_id: Optional[str] = Field(None, example="VYR-SUBJ-202611-F8A2B9", description="De-identified subject ID")
    permitted_data_usage: Dict[str, Any] = Field(
        default_factory=lambda: {
            "purposes": ["academic_research", "model_development"],
            "commercial_use": False,
            "external_sharing": True
        },
        description="Consent and permitted usage restrictions"
    )
    anatomical_region: str = Field(..., example="upper_extremity")
    body_part: str = Field(..., example="wrist")
    fracture_type: str = Field("normal", example="Colles_fracture", description="Suspected fracture type or 'normal'")
    is_fracture_positive: bool = Field(False, description="True if fracture detected, False if normal/control")

class ResearchSubmissionReview(BaseModel):
    decision: SubmissionStatus = Field(..., description="under_review, approved, or rejected")
    review_notes: str = Field(..., example="Verified de-identification; landmarks clear; suitable for reference repository.")

class ResearchSubmissionResponse(BaseModel):
    id: uuid.UUID
    contributor_id: uuid.UUID
    xray_id: uuid.UUID
    research_subject_id: str
    status: SubmissionStatus
    research_purpose: str
    permitted_data_usage: Dict[str, Any]
    consent_status: ConsentStatus
    anatomical_region: str
    body_part: str
    fracture_type: str
    is_fracture_positive: bool
    reviewer_id: Optional[uuid.UUID] = None
    review_notes: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    submission_date: datetime
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# -------------------------------------------------------------
# 2. Curated Reference Dataset Schemas
# -------------------------------------------------------------

class ReferenceDatasetCreate(BaseModel):
    dataset_name: str = Field(..., example="Veyra-Ortho-Benchmark-v1.0")
    dataset_source: str = Field(..., example="Global Orthopaedic Research Consortium (GORC) - Multi-center Cohort")
    licensing: Dict[str, Any] = Field(
        ...,
        example={
            "license": "CC-BY-NC-4.0",
            "permitted_uses": ["academic_research", "model_evaluation", "model_training"],
            "commercial_allowed": False,
            "attribution": "Veyra Orthopaedic Research Consortium (2026)"
        }
    )

class ReferenceDatasetResponse(BaseModel):
    id: uuid.UUID
    dataset_name: str
    dataset_source: str
    licensing: Dict[str, Any]
    total_images: int = 0
    total_subjects: int = 0
    training_count: int = 0
    validation_count: int = 0
    testing_count: int = 0
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# -------------------------------------------------------------
# 3. Curated Dataset Entry Schemas
# -------------------------------------------------------------

class DatasetEntryPromote(BaseModel):
    """
    Explicit action to promote an APPROVED research submission into a dataset split.
    Guarantees no automatic promotion occurs.
    """
    submission_id: uuid.UUID = Field(..., description="ID of the approved research submission")
    dataset_split: DatasetSplit = Field(..., description="Target split: training, validation, or testing")
    expert_annotations: Optional[Dict[str, Any]] = Field(None, example={"bounding_boxes": [{"x": 120, "y": 340, "w": 80, "h": 60, "label": "fracture"}]})
    notes: Optional[str] = None

class DatasetEntryCreate(BaseModel):
    xray_id: uuid.UUID
    research_subject_id: str
    anatomical_region: str
    body_part: str = "unspecified"
    is_fracture_positive: bool = False
    fracture_classification: str = "normal"
    expert_annotations: Optional[Dict[str, Any]] = None
    dataset_split: DatasetSplit = DatasetSplit.TRAINING

class DatasetEntryResponse(BaseModel):
    id: uuid.UUID
    dataset_id: uuid.UUID
    research_subject_id: str
    storage_uri: str
    anatomical_region: str
    body_part: str
    is_fracture_positive: bool
    fracture_classification: Optional[str] = None
    expert_annotations: Optional[Dict[str, Any]] = None
    dataset_split: DatasetSplit
    source_submission_id: Optional[uuid.UUID] = None
    verification_status: VerificationStatus
    verified_by: Optional[uuid.UUID] = None
    verified_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# -------------------------------------------------------------
# 4. Annotation Corrections & Review
# -------------------------------------------------------------

class AnnotationCorrectionCreate(BaseModel):
    corrected_classification: str = Field(..., example="AO/OTA 23-B1.2 (partial articular radius fracture)")
    corrected_annotations: Dict[str, Any] = Field(..., example={"bounding_box": {"x": 420, "y": 580, "w": 160, "h": 110}, "confidence": 1.0})
    correction_reason: str = Field(..., example="Prior label misclassified intra-articular extension as simple extra-articular Colles.")

class AnnotationCorrectionResponse(BaseModel):
    id: uuid.UUID
    submission_id: Optional[uuid.UUID] = None
    reference_image_id: Optional[uuid.UUID] = None
    reviewer_id: uuid.UUID
    previous_classification: Optional[str] = None
    corrected_classification: str
    previous_annotations: Optional[Dict[str, Any]] = None
    corrected_annotations: Dict[str, Any]
    correction_reason: str
    created_at: datetime

    class Config:
        from_attributes = True

# -------------------------------------------------------------
# 5. Dataset Modification Audit History
# -------------------------------------------------------------

class DatasetModificationResponse(BaseModel):
    id: uuid.UUID
    dataset_id: uuid.UUID
    action: str
    actor_id: Optional[uuid.UUID] = None
    entry_id: Optional[uuid.UUID] = None
    details: Dict[str, Any]
    created_at: datetime

    class Config:
        from_attributes = True
