"""
Veyra Platform - Veyra Academy Case Study Schemas
Supports AI-generated draft sections, expert clinical reviews, revision history, and linked literature.
"""
import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field

from app.models.enums import ReviewStatus, PublicationStatus

# -------------------------------------------------------------
# Research Paper Schemas
# -------------------------------------------------------------

class ResearchPaperCreate(BaseModel):
    title: str = Field(..., example="Classification and Treatment of Distal Radius Fractures")
    authors: List[str] = Field(..., example=["Rajpurkar P", "Lozano-Calderon S", "Jupiter JB"])
    doi: Optional[str] = Field(None, example="10.2106/JBJS.M.00892")
    publication_year: Optional[int] = Field(None, example=2024)
    journal: Optional[str] = Field(None, example="Journal of Bone and Joint Surgery")
    source_url: Optional[str] = Field(None, example="https://doi.org/10.2106/JBJS.M.00892")

class ResearchPaperResponse(BaseModel):
    id: uuid.UUID
    title: str
    authors: List[str]
    doi: Optional[str] = None
    publication_year: Optional[int] = None
    journal: Optional[str] = None
    source_url: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

# -------------------------------------------------------------
# Case Study Associated Entities
# -------------------------------------------------------------

class AssociatedXrayItem(BaseModel):
    xray_id: uuid.UUID
    is_primary_view: bool
    view_label: str
    storage_uri: str
    format: str
    signed_url: Optional[str] = None

class AssociatedPaperItem(BaseModel):
    paper_id: uuid.UUID
    title: str
    authors: List[str]
    doi: Optional[str] = None
    relevance_notes: Optional[str] = None

# -------------------------------------------------------------
# Case Study Requests
# -------------------------------------------------------------

class CaseStudyGenerateRequest(BaseModel):
    xray_id: uuid.UUID = Field(..., description="Target X-ray ID to analyze and synthesize into a case study")
    analysis_id: Optional[uuid.UUID] = Field(None, description="Optional existing AI analysis run ID")
    custom_title: Optional[str] = Field(None, example="Bilateral Distal Radius Intra-articular Shear Injury")

class CaseStudyReviewRequest(BaseModel):
    """
    Expert clinical review:
    - Approves, rejects, or requests revision.
    - Edits and refines educational sections without overwriting the original AI draft.
    """
    decision: ReviewStatus = Field(..., description="approved, rejected, revision_requested, or in_review")
    reviewer_comments: str = Field(..., example="Accurate AI synthesis. Clarified volar locking plate indications.")
    reviewer_corrections_summary: Optional[str] = Field(None, example="Updated complication frequencies and refined radiographic landmarks.")
    reviewed_case_description: Optional[str] = None
    reviewed_radiographic_observations: Optional[List[Dict[str, Any]]] = None
    reviewed_anatomical_explanation: Optional[str] = None
    reviewed_treatment_education: Optional[str] = None
    reviewed_possible_complications: Optional[List[Dict[str, Any]]] = None
    reviewed_rehabilitation_info: Optional[str] = None
    publish_immediately: bool = Field(False, description="If True and approved, immediately publishes to Veyra Academy")

class CaseStudyPublishRequest(BaseModel):
    publication_status: PublicationStatus = Field(..., description="published, draft, or archived")

class CaseStudyLinkXrayRequest(BaseModel):
    xray_id: uuid.UUID
    is_primary_view: bool = False
    view_label: str = "Supplementary Radiograph"

class CaseStudyLinkPaperRequest(BaseModel):
    paper_id: uuid.UUID
    relevance_notes: Optional[str] = Field(None, example="Foundational biomechanical evaluation of wrist load transfer.")

# -------------------------------------------------------------
# Case Study Responses
# -------------------------------------------------------------

class PublishedCaseCard(BaseModel):
    id: uuid.UUID
    title: str
    anatomical_region: str
    reviewed_case_description: Optional[str] = None


class CaseStudyResponse(BaseModel):
    """
    Complete Veyra Academy Educational Case Study Response.
    Covers all 17 requirements with strict non-diagnostic disclaimer.
    """
    id: uuid.UUID
    title: str
    anatomical_region: str
    body_part: str
    suspected_fracture_type: str
    is_fracture_positive: bool
    model_name: str
    model_version: str
    analysis_id: Optional[uuid.UUID] = None
    generated_at: datetime
    
    # AI Content
    ai_case_description: str
    ai_radiographic_observations: List[Dict[str, Any]]
    ai_clinical_context: Optional[str] = None
    ai_anatomical_explanation: str
    ai_treatment_education: str
    ai_possible_complications: List[Dict[str, Any]]
    ai_rehabilitation_info: str

    # Expert Reviewed Content
    is_expert_reviewed: bool
    reviewed_case_description: Optional[str] = None
    reviewed_radiographic_observations: Optional[List[Dict[str, Any]]] = None
    reviewed_anatomical_explanation: Optional[str] = None
    reviewed_treatment_education: Optional[str] = None
    reviewed_possible_complications: Optional[List[Dict[str, Any]]] = None
    reviewed_rehabilitation_info: Optional[str] = None
    reviewer_comments: Optional[str] = None
    reviewer_corrections_summary: Optional[str] = None
    reviewed_at: Optional[datetime] = None

    # Review & Publication State
    review_status: ReviewStatus
    reviewer_id: Optional[uuid.UUID] = None
    publication_status: PublicationStatus
    published_at: Optional[datetime] = None
    disclaimer: str

    # Associated entities
    associated_xrays: List[AssociatedXrayItem] = []
    supporting_research_papers: List[AssociatedPaperItem] = []
    
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class CaseStudyRevisionResponse(BaseModel):
    id: uuid.UUID
    case_study_id: uuid.UUID
    revision_number: int
    modified_by: Optional[uuid.UUID] = None
    change_summary: str
    snapshot_content: Dict[str, Any]
    review_status: ReviewStatus
    publication_status: PublicationStatus
    created_at: datetime

    class Config:
        from_attributes = True
