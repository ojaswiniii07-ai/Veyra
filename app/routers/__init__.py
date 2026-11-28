"""
Veyra Platform - Routers Export
Central export of all 10 API route groups.
"""
from app.routers.patients import router as patients_router
from app.routers.xrays import router as xrays_router
from app.routers.research import router as research_router
from app.routers.case_study import router as case_study_router
from app.routers.analyses import router as analyses_router
from app.routers.clinical import router as clinical_router
from app.routers.models import router as models_router
from app.routers.admin import router as admin_router

__all__ = [
    "patients_router",
    "xrays_router",
    "research_router",
    "case_study_router",
    "analyses_router",
    "clinical_router",
    "models_router",
    "admin_router",
]
