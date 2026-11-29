"""
Veyra Platform - Expert Review Model
Clinical feedback on AI analyses and/or educational case studies.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, ForeignKey, DateTime, Text, Enum as SAEnum, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID
from app.database import JSONDocument
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.enums import ReviewDecision

class ExpertReview(Base):
    __tablename__ = "expert_reviews"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    reviewer_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    analysis_id = Column(UUID(as_uuid=True), ForeignKey("ai_analyses.id", ondelete="RESTRICT"), nullable=True, index=True)
    case_study_id = Column(UUID(as_uuid=True), ForeignKey("ai_case_studies.id", ondelete="RESTRICT"), nullable=True, index=True)
    
    decision = Column(SAEnum(ReviewDecision, name="review_decision", native_enum=True), nullable=False, index=True)
    corrected_findings = Column(JSONDocument, nullable=True)
    comments = Column(Text, nullable=True)
    review_date = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), index=True)
    
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True), 
        nullable=False, 
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        CheckConstraint("analysis_id IS NOT NULL OR case_study_id IS NOT NULL", name="chk_expert_reviews_has_target"),
    )

    # Relationships
    reviewer = relationship("User", foreign_keys=[reviewer_id])
    analysis = relationship("AIAnalysis")
    case_study = relationship("AICaseStudy")
