"""
Veyra Platform - AI Analysis Schemas
"""
import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

from app.models.enums import ProcessingStatus

class AIAnalysisCreate(BaseModel):
    xray_id: uuid.UUID = Field(..., description="Target X-ray image ID")
    model_id: Optional[uuid.UUID] = Field(None, description="Optional registered model ID")
    model_name: str = Field(default="veyra-fracture-detector", example="veyra-fracture-detector")
    model_version: str = Field(default="2.1.0", example="2.1.0")
    predicted_fracture_class: Optional[str] = Field(None, example="distal_radius_fracture")
    anatomical_localisation: Optional[str] = Field(None, example="distal radial metaphysis")
    bounding_boxes: List[Dict[str, Any]] = Field(default_factory=list, example=[{"box_2d": [120, 140, 280, 310], "label": "cortical step-off", "confidence": 0.94}])
    findings: Dict[str, Any] = Field(default_factory=dict, example={"displacement_mm": 3.4, "dorsal_tilt_degrees": 18})

class AIAnalysisResponse(BaseModel):
    id: uuid.UUID
    xray_id: uuid.UUID
    model_id: Optional[uuid.UUID] = None
    model_name: str
    model_version: str
    predicted_fracture_class: Optional[str] = None
    anatomical_localisation: Optional[str] = None
    bounding_boxes: List[Dict[str, Any]] = []
    findings: Dict[str, Any] = {}
    status: ProcessingStatus
    analysed_at: datetime
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
