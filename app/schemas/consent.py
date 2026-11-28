"""
Veyra Platform - Consent Schemas
"""
import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

from app.models.enums import ConsentType

class ConsentRecordCreate(BaseModel):
    consent_type: ConsentType
    consent_given: bool = True
    expiry_date: Optional[datetime] = None
    document_storage_ref: Optional[str] = None

class ConsentWithdrawRequest(BaseModel):
    reason: Optional[str] = Field(None, description="Optional reason for withdrawing consent")

class ConsentRecordResponse(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    consent_type: ConsentType
    consent_given: bool
    consent_date: datetime
    expiry_date: Optional[datetime] = None
    document_storage_ref: Optional[str] = None
    withdrawn_at: Optional[datetime] = None
    is_active: bool

    class Config:
        from_attributes = True
