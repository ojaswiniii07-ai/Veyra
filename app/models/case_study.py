"""
Veyra Platform - Veyra Academy Case Studies & Revisions Models
Strictly separates AI-generated draft content from expert-curated content.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, ForeignKey, DateTime, Text, Integer, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from app.database import JSONDocument
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.enums import ReviewStatus, PublicationStatus

DEFAULT_DISCLAIMER = (
    "Educational Medical Disclaimer: This case study is AI-synthesized and specialist-curated "
    "for medical student education and clinical research in Veyra Academy. It does not constitute "
    "a confirmed personal patient diagnosis, clinical prescription, or personalized medical advice."
)

class AICaseStudy(Base):
    """
    Veyra Academy Educational Case Study.
    Preserves original AI-generated sections and stores expert-reviewed modifications separately.
    """
    __tablename__ = "ai_case_studies"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(255), nullable=False, default="Orthopaedic Case Study")
    anatomical_region = Column(String(100), nullable=False, index=True)
    body_part = Column(String(100), nullable=False, default="unspecified", index=True)
    suspected_fracture_type = Column(String(100), nullable=False, index=True)
    is_fracture_positive = Column(Boolean, nullable=False, default=True)
    
    # Model provenance & generation
    model_name = Column(String(100), nullable=False, default="veyra-ortho-vision-llm")
    model_version = Column(String(50), nullable=False, default="2.1.0")
    analysis_id = Column(UUID(as_uuid=True), nullable=True, index=True)
    generated_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    # --- 1. AI-Generated Content (Preserved in original form) ---
    ai_case_description = Column(Text, nullable=False)
    ai_radiographic_observations = Column(JSONDocument, nullable=False, default=list)
    ai_clinical_context = Column(Text, nullable=True)  # Anonymised / de-identified scenario
    ai_anatomical_explanation = Column(Text, nullable=False)
    ai_treatment_education = Column(Text, nullable=False)
    ai_possible_complications = Column(JSONDocument, nullable=False, default=list)
    ai_rehabilitation_info = Column(Text, nullable=False)

    # --- 2. Expert-Reviewed Content (Stored separately) ---
    is_expert_reviewed = Column(Boolean, nullable=False, default=False)
    reviewed_case_description = Column(Text, nullable=True)
    reviewed_radiographic_observations = Column(JSONDocument, nullable=True)
    reviewed_anatomical_explanation = Column(Text, nullable=True)
    reviewed_treatment_education = Column(Text, nullable=True)
    reviewed_possible_complications = Column(JSONDocument, nullable=True)
    reviewed_rehabilitation_info = Column(Text, nullable=True)
    reviewer_comments = Column(Text, nullable=True)
    reviewer_corrections_summary = Column(Text, nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)

    # --- 3. Governance & Publication State ---
    review_status = Column(
        SAEnum(ReviewStatus, name="review_status", native_enum=True),
        nullable=False,
        default=ReviewStatus.PENDING,
        index=True
    )
    reviewer_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    publication_status = Column(
        SAEnum(PublicationStatus, name="publication_status", native_enum=True),
        nullable=False,
        default=PublicationStatus.DRAFT,
        index=True
    )
    published_at = Column(DateTime(timezone=True), nullable=True)
    disclaimer = Column(Text, nullable=False, default=DEFAULT_DISCLAIMER)

    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True), 
        nullable=False, 
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    reviewer = relationship("User", foreign_keys=[reviewer_id])
    xray_associations = relationship("CaseStudyXray", back_populates="case_study", cascade="all, delete-orphan")
    paper_associations = relationship("CaseStudyPaper", back_populates="case_study", cascade="all, delete-orphan")
    revisions = relationship("CaseStudyRevision", back_populates="case_study", cascade="all, delete-orphan", order_by="desc(CaseStudyRevision.revision_number)")


class CaseStudyXray(Base):
    """Many-to-many junction between Case Studies and referenced X-rays."""
    __tablename__ = "case_study_xrays"

    case_study_id = Column(UUID(as_uuid=True), ForeignKey("ai_case_studies.id", ondelete="CASCADE"), primary_key=True)
    xray_id = Column(UUID(as_uuid=True), ForeignKey("xrays.id", ondelete="CASCADE"), primary_key=True)
    is_primary_view = Column(Boolean, nullable=False, default=False)
    view_label = Column(String(100), default="Standard Radiograph")

    # Relationships
    case_study = relationship("AICaseStudy", back_populates="xray_associations")
    xray = relationship("Xray")


class CaseStudyPaper(Base):
    """Many-to-many junction between Case Studies and supporting medical research papers."""
    __tablename__ = "case_study_papers"

    case_study_id = Column(UUID(as_uuid=True), ForeignKey("ai_case_studies.id", ondelete="CASCADE"), primary_key=True)
    paper_id = Column(UUID(as_uuid=True), ForeignKey("research_papers.id", ondelete="RESTRICT"), primary_key=True)
    relevance_notes = Column(String(500), nullable=True)

    # Relationships
    case_study = relationship("AICaseStudy", back_populates="paper_associations")
    paper = relationship("ResearchPaper", back_populates="case_study_associations")


class CaseStudyRevision(Base):
    """Complete revision audit history for clinical edits, updates, and status changes."""
    __tablename__ = "case_study_revisions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_study_id = Column(UUID(as_uuid=True), ForeignKey("ai_case_studies.id", ondelete="CASCADE"), nullable=False, index=True)
    revision_number = Column(Integer, nullable=False)
    modified_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    change_summary = Column(Text, nullable=False)
    snapshot_content = Column(JSONDocument, nullable=False)  # Full snapshot of state at revision time
    review_status = Column(SAEnum(ReviewStatus, name="review_status", native_enum=True), nullable=False)
    publication_status = Column(SAEnum(PublicationStatus, name="publication_status", native_enum=True), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), index=True)

    # Relationships
    case_study = relationship("AICaseStudy", back_populates="revisions")
    editor = relationship("User")
