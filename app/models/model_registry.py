"""
Veyra Platform - ML Model Registry Model
Tracks versions, training provenance, and deployment lifecycles for orthopaedic vision models.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, DateTime, Enum as SAEnum, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from app.database import JSONDocument
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.enums import DeploymentStatus

class MLModel(Base):
    __tablename__ = "ml_models"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    model_name = Column(String(100), nullable=False, index=True)
    model_version = Column(String(50), nullable=False, index=True)
    training_dataset = Column(String(255), nullable=True)
    trained_at = Column(DateTime(timezone=True), nullable=True)
    evaluation_metrics = Column(JSONDocument, nullable=True)
    deployment_status = Column(
        SAEnum(DeploymentStatus, name="deployment_status", native_enum=True),
        nullable=False,
        default=DeploymentStatus.STAGING,
        index=True
    )
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True), 
        nullable=False, 
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        UniqueConstraint("model_name", "model_version", name="uq_ml_models_name_version"),
    )

    # Relationships
    analyses = relationship("AIAnalysis", back_populates="model", foreign_keys="AIAnalysis.model_id")
