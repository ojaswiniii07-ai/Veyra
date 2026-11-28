"""
Veyra Platform - Enumerations
Matches PostgreSQL ENUM types defined in migrations.
"""
from enum import Enum

class UserRole(str, Enum):
    PATIENT = "patient"
    RESEARCHER = "researcher"
    MEDICAL_STUDENT = "medical_student"
    DOCTOR = "doctor"
    RADIOLOGIST = "radiologist"
    ADMIN = "admin"

class AccountStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    DEACTIVATED = "deactivated"
    PENDING_VERIFICATION = "pending_verification"

class ConsentType(str, Enum):
    DATA_STORAGE = "data_storage"
    AI_ANALYSIS = "ai_analysis"
    RESEARCH_USE = "research_use"
    DATA_SHARING = "data_sharing"
    EDUCATIONAL_USE = "educational_use"

class ConsentStatus(str, Enum):
    PENDING = "pending"
    GRANTED = "granted"
    DENIED = "denied"
    WITHDRAWN = "withdrawn"

class SubmissionStatus(str, Enum):
    """5-State Lifecycle for Medical Research Submissions"""
    PENDING = "pending"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"

class ImageFormat(str, Enum):
    DICOM = "dicom"
    PNG = "png"
    JPEG = "jpeg"
    TIFF = "tiff"

class ImageSource(str, Enum):
    PATIENT_UPLOAD = "patient_upload"
    CLINICAL_CAPTURE = "clinical_capture"
    RESEARCH_DATASET = "research_dataset"
    EXTERNAL_IMPORT = "external_import"

class ImageCategory(str, Enum):
    CLINICAL = "clinical"
    RESEARCH = "research"
    EDUCATIONAL = "educational"
    REFERENCE = "reference"

class VerificationStatus(str, Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"

class ProcessingStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class ReviewStatus(str, Enum):
    PENDING = "pending"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    REVISION_REQUESTED = "revision_requested"

class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"

class ReviewDecision(str, Enum):
    CONFIRMED = "confirmed"
    CORRECTED = "corrected"
    REJECTED = "rejected"
    INCONCLUSIVE = "inconclusive"

class PublicationStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"

class DeploymentStatus(str, Enum):
    STAGING = "staging"
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    ARCHIVED = "archived"

class DatasetSplit(str, Enum):
    TRAINING = "training"
    VALIDATION = "validation"
    TESTING = "testing"
