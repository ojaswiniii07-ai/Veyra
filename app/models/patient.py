"""
Veyra Platform - Patient Model
Enforces pseudonymisation and privacy boundaries.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, ForeignKey, DateTime
from sqlalchemy.dialects.postgresql import UUID
from app.database import JSONDocument
from sqlalchemy.orm import relationship

from app.database import Base

class Patient(Base):
    __tablename__ = "patients"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True)
    pseudonym_id = Column(String(100), nullable=False, unique=True, index=True)
    age_group = Column(String(20), nullable=True)
    demographics = Column(JSONDocument, nullable=True)
    clinical_history = Column(JSONDocument, nullable=True)
    
    # Data Retention & Deletion Governance
    data_retention_until = Column(DateTime(timezone=True), nullable=True)
    deletion_requested_at = Column(DateTime(timezone=True), nullable=True)
    deletion_reviewed_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    deletion_reviewed_at = Column(DateTime(timezone=True), nullable=True)
    is_anonymised = Column(Boolean, nullable=False, default=False, index=True)
    
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True), 
        nullable=False, 
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    user = relationship("User", back_populates="patient_profile", foreign_keys=[user_id])
    deletion_reviewer = relationship("User", foreign_keys=[deletion_reviewed_by])
    consent_records = relationship(
        "ConsentRecord", 
        back_populates="patient", 
        cascade="all, delete-orphan",
        order_by="desc(ConsentRecord.consent_date)"
    )
    xrays = relationship(
        "Xray", 
        back_populates="patient", 
        order_by="desc(Xray.upload_date)"
    )
