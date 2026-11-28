"""
Veyra Platform - User Model
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, DateTime, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.enums import UserRole, AccountStatus

class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    email = Column(String(255), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(SAEnum(UserRole, name="user_role", native_enum=True), nullable=False, index=True)
    status = Column(
        SAEnum(AccountStatus, name="account_status", native_enum=True), 
        nullable=False, 
        default=AccountStatus.PENDING_VERIFICATION,
        index=True
    )
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True), 
        nullable=False, 
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    patient_profile = relationship("Patient", back_populates="user", uselist=False, foreign_keys="Patient.user_id")
    research_submissions = relationship(
        "ResearchSubmission", 
        back_populates="contributor",
        foreign_keys="ResearchSubmission.contributor_id"
    )
    audit_logs = relationship("AuditLog", back_populates="user")
