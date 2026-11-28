"""
Veyra Platform - ML Model Registry Schemas
"""
import uuid
from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field

from app.models.enums import DeploymentStatus

class MLModelCreate(BaseModel):
    model_name: str = Field(..., example="veyra-fracture-detector")
    model_version: str = Field(..., example="2.3.1")
    training_dataset: Optional[str] = Field(None, example="Veyra-Global-Orthopaedic-Benchmark-v1.0")
    trained_at: Optional[datetime] = None
    evaluation_metrics: Optional[Dict[str, Any]] = Field(None, example={"accuracy": 0.94, "auc": 0.97, "sensitivity": 0.92, "specificity": 0.95})
    deployment_status: DeploymentStatus = Field(default=DeploymentStatus.STAGING)

class MLModelStatusUpdate(BaseModel):
    deployment_status: DeploymentStatus = Field(..., description="staging, active, deprecated, archived")

class MLModelResponse(BaseModel):
    id: uuid.UUID
    model_name: str
    model_version: str
    training_dataset: Optional[str] = None
    trained_at: Optional[datetime] = None
    evaluation_metrics: Optional[Dict[str, Any]] = None
    deployment_status: DeploymentStatus
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
