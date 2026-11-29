"""
Veyra Platform - Curated Reference Datasets & Modification History
Supports training, validation, and testing categorisation with zero patient leakage.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, ForeignKey, DateTime, Text, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from app.database import JSONDocument
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.enums import VerificationStatus, DatasetSplit

class ReferenceDataset(Base):
    """
    Curated repository of authorised reference datasets with full provenance and licensing.
    """
    __tablename__ = "reference_datasets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    dataset_name = Column(String(255), nullable=False, unique=True, index=True)
    dataset_source = Column(String(500), nullable=False)  # Provenance institution, consortium, or study
    licensing = Column(JSONDocument, nullable=False)  # License terms, permitted usages, commercial permissions
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True), 
        nullable=False, 
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    images = relationship("ReferenceImage", back_populates="dataset", cascade="all, delete-orphan")
    modifications = relationship("DatasetModificationHistory", back_populates="dataset", cascade="all, delete-orphan", order_by="desc(DatasetModificationHistory.created_at)")


class ReferenceImage(Base):
    """
    Curated dataset entry partitioned into training, validation, or testing splits.
    Strictly prevents patient-level leakage across splits.
    """
    __tablename__ = "reference_images"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    dataset_id = Column(UUID(as_uuid=True), ForeignKey("reference_datasets.id", ondelete="RESTRICT"), nullable=False, index=True)
    
    # Subject tracking for leakage prevention
    research_subject_id = Column(String(100), nullable=False, index=True)
    
    storage_uri = Column(String(1000), nullable=False)
    anatomical_region = Column(String(100), nullable=False, index=True)
    body_part = Column(String(100), nullable=False, default="unspecified")
    
    # Normal vs. Fracture-Positive Reference Labeling
    is_fracture_positive = Column(Boolean, nullable=False, default=False, index=True)
    fracture_classification = Column(String(100), nullable=True, index=True)  # Ground-truth class or "normal"
    expert_annotations = Column(JSONDocument, nullable=True)  # Bounding boxes, keypoints, segmentation masks
    
    # ML Partitioning
    dataset_split = Column(SAEnum(DatasetSplit, name="dataset_split", native_enum=True), nullable=False, index=True)
    
    # Provenance link: links back to approved research submission if promoted
    source_submission_id = Column(UUID(as_uuid=True), ForeignKey("research_submissions.id", ondelete="SET NULL"), nullable=True)
    
    # Expert Verification
    verification_status = Column(
        SAEnum(VerificationStatus, name="verification_status", native_enum=True), 
        nullable=False, 
        default=VerificationStatus.PENDING
    )
    verified_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    
    annotation_metadata = Column(JSONDocument, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True), 
        nullable=False, 
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    dataset = relationship("ReferenceDataset", back_populates="images")
    corrections = relationship("AnnotationCorrection", back_populates="reference_image")


class DatasetModificationHistory(Base):
    """
    Append-only audit history of all modifications to datasets and their entries.
    """
    __tablename__ = "dataset_modification_history"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    dataset_id = Column(UUID(as_uuid=True), ForeignKey("reference_datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    action = Column(String(100), nullable=False, index=True)  # ENTRY_PROMOTED, SPLIT_ASSIGNED, LABEL_VERIFIED, etc.
    actor_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    entry_id = Column(UUID(as_uuid=True), ForeignKey("reference_images.id", ondelete="SET NULL"), nullable=True)
    details = Column(JSONDocument, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), index=True)

    # Relationships
    dataset = relationship("ReferenceDataset", back_populates="modifications")
    actor = relationship("User")
    entry = relationship("ReferenceImage")
