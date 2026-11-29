"""
Veyra Platform - AI Analysis Model
Captures AI inference results and bounding box localisations.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Index, Column, String, ForeignKey, DateTime, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from app.database import JSONDocument
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.enums import ProcessingStatus

class AIAnalysis(Base):
    __tablename__ = "ai_analyses"
    __table_args__ = (Index("ix_ai_analyses_recent_model", "model_name", "created_at", "id"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    xray_id = Column(UUID(as_uuid=True), ForeignKey("xrays.id", ondelete="RESTRICT"), nullable=False, index=True)
    model_id = Column(UUID(as_uuid=True), ForeignKey("ml_models.id", ondelete="RESTRICT"), nullable=True, index=True)
    model_name = Column(String(100), nullable=False, default="veyra-fracture-detector")
    model_version = Column(String(50), nullable=False, default="2.1.0")
    
    predicted_fracture_class = Column(String(100), nullable=True, index=True)
    anatomical_localisation = Column(String(100), nullable=True)
    bounding_boxes = Column(JSONDocument, nullable=True, default=list)
    findings = Column(JSONDocument, nullable=True, default=dict)
    
    status = Column(
        SAEnum(ProcessingStatus, name="processing_status", native_enum=True),
        nullable=False,
        default=ProcessingStatus.PENDING,
        index=True
    )
    analysed_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True), 
        nullable=False, 
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    xray = relationship("Xray")
    model = relationship("MLModel", back_populates="analyses", foreign_keys=[model_id])
