"""
Veyra Platform - Research Paper Model
Catalogue of supporting scientific and medical literature.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, SmallInteger, DateTime
from sqlalchemy.dialects.postgresql import UUID
from app.database import JSONDocument
from sqlalchemy.orm import relationship

from app.database import Base

class ResearchPaper(Base):
    __tablename__ = "research_papers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(500), nullable=False)
    authors = Column(JSONDocument, nullable=False, default=list)  # List of authors for cross-dialect compatibility
    doi = Column(String(100), unique=True, nullable=True, index=True)
    publication_year = Column(SmallInteger, nullable=True, index=True)
    journal = Column(String(255), nullable=True)
    source_url = Column(String(1000), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True), 
        nullable=False, 
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    case_study_associations = relationship("CaseStudyPaper", back_populates="paper", cascade="all, delete-orphan")
