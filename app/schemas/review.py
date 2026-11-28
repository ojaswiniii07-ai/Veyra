"""
Veyra Platform - Clinical Review Schemas
"""
import uuid
from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, root_validator, model_validator

from app.models.enums import ReviewDecision

class ExpertReviewCreate(BaseModel):
    analysis_id: Optional[uuid.UUID] = Field(None, description="Target AI analysis ID to review")
    case_study_id: Optional[uuid.UUID] = Field(None, description="Target Case Study ID to review")
    decision: ReviewDecision = Field(..., description="confirmed, corrected, rejected, inconclusive")
    corrected_findings: Optional[Dict[str, Any]] = Field(None, example={"displacement_mm": 2.8, "correction_note": "Adjusted magnification factor"})
    comments: Optional[str] = Field(None, example="Sub-millimeter volar displacement confirmed on lateral view.")

    @model_validator(mode="after")
    def check_at_least_one_target(self):
        if not self.analysis_id and not self.case_study_id:
            raise ValueError("Expert review must reference at least one target: analysis_id or case_study_id.")
        return self

class ExpertReviewResponse(BaseModel):
    id: uuid.UUID
    reviewer_id: uuid.UUID
    analysis_id: Optional[uuid.UUID] = None
    case_study_id: Optional[uuid.UUID] = None
    decision: ReviewDecision
    corrected_findings: Optional[Dict[str, Any]] = None
    comments: Optional[str] = None
    review_date: datetime
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
