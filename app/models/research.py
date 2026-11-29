"""
Veyra Platform - Research Submission & Annotation Correction Models
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, ForeignKey, DateTime, Text, Enum as SAEnum, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID
from app.database import JSONDocument
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.enums import SubmissionStatus, ConsentStatus, ReviewStatus, ApprovalStatus

class ResearchSubmission(Base):
    __tablename__ = "research_submissions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contributor_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    xray_id = Column(UUID(as_uuid=True), ForeignKey("xrays.id", ondelete="RESTRICT"), nullable=False, index=True)
    
    # Pseudonymous Subject ID (Crucial for preventing patient-level leakage across dataset splits)
    research_subject_id = Column(String(100), nullable=False, index=True)
    
    # 5-State Submission Lifecycle
    status = Column(
        SAEnum(SubmissionStatus, name="submission_status", native_enum=True),
        nullable=False,
        default=SubmissionStatus.PENDING,
        index=True
    )
    
    # Study details and permitted data usage scope
    research_purpose = Column(String(500), nullable=False)
    permitted_data_usage = Column(JSONDocument, nullable=False, default=dict)
    consent_status = Column(
        SAEnum(ConsentStatus, name="consent_status", native_enum=True), 
        nullable=False, 
        default=ConsentStatus.PENDING
    )
    
    # Anatomical region & Pathology characterisation
    anatomical_region = Column(String(100), nullable=False, index=True)
    body_part = Column(String(100), nullable=False, index=True)
    fracture_type = Column(String(100), nullable=False, default="normal")
    is_fracture_positive = Column(Boolean, nullable=False, default=False, index=True)
    
    # Reviewer Evaluation & Feedback
    reviewer_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    review_notes = Column(Text, nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    
    # Data Retention & Consent Withdrawal Governance
    retention_hold = Column(Boolean, nullable=False, default=False, index=True)
    retention_reason = Column(Text, nullable=True)
    
    submission_date = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True), 
        nullable=False, 
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    contributor = relationship("User", foreign_keys=[contributor_id], back_populates="research_submissions")
    reviewer = relationship("User", foreign_keys=[reviewer_id])
    xray = relationship("Xray", back_populates="research_submissions")
    corrections = relationship("AnnotationCorrection", back_populates="submission", cascade="all, delete-orphan")


class AnnotationCorrection(Base):
    """
    Audit log of expert reviewer adjustments to labels and bounding boxes.
    """
    __tablename__ = "annotation_corrections"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    submission_id = Column(UUID(as_uuid=True), ForeignKey("research_submissions.id", ondelete="CASCADE"), nullable=True, index=True)
    reference_image_id = Column(UUID(as_uuid=True), ForeignKey("reference_images.id", ondelete="CASCADE"), nullable=True, index=True)
    reviewer_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    
    previous_classification = Column(String(100), nullable=True)
    corrected_classification = Column(String(100), nullable=False)
    previous_annotations = Column(JSONDocument, nullable=True)
    corrected_annotations = Column(JSONDocument, nullable=False)
    correction_reason = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        CheckConstraint("submission_id IS NOT NULL OR reference_image_id IS NOT NULL", name="chk_annotation_corrections_target"),
    )

    # Relationships
    submission = relationship("ResearchSubmission", back_populates="corrections")
    reference_image = relationship("ReferenceImage", back_populates="corrections")
    reviewer = relationship("User")
