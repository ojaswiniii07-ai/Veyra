"""
Veyra Platform - X-ray Repository Model
Central metadata repository for X-ray images.
Never stores image binary data; references private object storage.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, BigInteger, ForeignKey, DateTime, Enum as SAEnum, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from app.database import JSONDocument
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.enums import ImageFormat, ImageSource, ImageCategory, VerificationStatus

class Xray(Base):
    __tablename__ = "xrays"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id = Column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="SET NULL"), nullable=True, index=True)
    
    # Private Object Storage Reference
    storage_provider = Column(String(50), nullable=False, default="s3")
    storage_bucket = Column(String(255), nullable=False)
    object_key = Column(String(1000), nullable=False)
    storage_uri = Column(String(1000), nullable=False)
    
    # File Attributes & Integrity
    format = Column(SAEnum(ImageFormat, name="image_format", native_enum=True), nullable=False)
    file_size_bytes = Column(BigInteger, nullable=False, default=0)
    checksum_sha256 = Column(String(64), nullable=False, index=True)
    
    # Anatomy & Classification
    anatomical_region = Column(String(100), nullable=False, index=True)
    body_part = Column(String(100), nullable=False, index=True)
    upload_date = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), index=True)
    source = Column(SAEnum(ImageSource, name="image_source", native_enum=True), nullable=False, index=True)
    category = Column(SAEnum(ImageCategory, name="image_category", native_enum=True), nullable=False, index=True)
    
    # Governance & Verification
    deidentified = Column(Boolean, nullable=False, default=False, index=True)
    verification_status = Column(
        SAEnum(VerificationStatus, name="verification_status", native_enum=True), 
        nullable=False, 
        default=VerificationStatus.PENDING,
        index=True
    )
    
    # Technical & Pipeline Metadata
    image_metadata = Column(JSONDocument, nullable=False, default=dict)
    processing_history = Column(JSONDocument, nullable=False, default=list)
    
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True), 
        nullable=False, 
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        UniqueConstraint("storage_bucket", "object_key", name="uq_xrays_object_key"),
    )

    # Relationships
    patient = relationship("Patient", back_populates="xrays")
    research_submissions = relationship("ResearchSubmission", back_populates="xray")
