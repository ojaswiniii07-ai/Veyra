"""
Veyra Platform - Patient Schemas
"""
import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field

from app.schemas.consent import ConsentRecordResponse

class PatientCreate(BaseModel):
    user_id: Optional[uuid.UUID] = Field(None, description="Associated user ID if registered directly")
    age_group: Optional[str] = Field(None, description="Age group (e.g. 18-25, 26-35, 65+)")
    demographics: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Consented demographic details")
    clinical_history: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Consented clinical history")

class PatientUpdate(BaseModel):
    age_group: Optional[str] = None
    demographics: Optional[Dict[str, Any]] = None
    clinical_history: Optional[Dict[str, Any]] = None

class PatientResponse(BaseModel):
    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    pseudonym_id: str
    age_group: Optional[str] = None
    demographics: Optional[Dict[str, Any]] = None
    clinical_history: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class PatientDetailResponse(PatientResponse):
    active_consents: List[ConsentRecordResponse] = []
    xray_count: int = 0
