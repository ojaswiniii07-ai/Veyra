"""
Veyra Platform - FastAPI Application Entrypoint
AI-powered Orthopaedic Intelligence Platform
"""
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import check_database_health
from app.routers import (
    patients_router,
    xrays_router,
    research_router,
    case_study_router,
    analyses_router,
    clinical_router,
    models_router,
    admin_router,
)

app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Backend API for Veyra: AI-powered Orthopaedic Intelligence Platform.\n\n"
        "API Groups:\n"
        "- `/api/v1/patients`: Patient registration & de-identified demographics\n"
        "- `/api/v1/xrays`: X-ray repository & signed URL media streaming\n"
        "- `/api/v1/research/submissions`: De-identified research submissions & peer review\n"
        "- `/api/v1/research/datasets`: Partitioned ML benchmark datasets & leakage audits\n"
        "- `/api/v1/analyses`: AI radiographic analysis runs & bounding boxes\n"
        "- `/api/v1/academy/cases`: Educational case studies with strict non-diagnostic framing\n"
        "- `/api/v1/academy/references`: Peer-reviewed scientific literature citations\n"
        "- `/api/v1/clinical/reviews`: Specialist confirmations & corrections\n"
        "- `/api/v1/models`: ML model registry & deployment lifecycle\n"
        "- `/api/v1/admin/audit-logs`: Append-only audit search for compliance & PHI access"
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Custom Global Exception Handler
@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"error": "Invalid Input or Integrity Violation", "detail": str(exc)},
    )

# Include All 10 API Groups
app.include_router(patients_router, prefix=settings.API_V1_PREFIX)
app.include_router(xrays_router, prefix=settings.API_V1_PREFIX)
app.include_router(research_router, prefix=settings.API_V1_PREFIX)
app.include_router(case_study_router, prefix=settings.API_V1_PREFIX)
app.include_router(analyses_router, prefix=settings.API_V1_PREFIX)
app.include_router(clinical_router, prefix=settings.API_V1_PREFIX)
app.include_router(models_router, prefix=settings.API_V1_PREFIX)
app.include_router(admin_router, prefix=settings.API_V1_PREFIX)

@app.get("/health", tags=["Health"])
def health_check():
    """Service health and database readiness probe."""
    db_status = check_database_health()
    overall_status = "healthy" if db_status.get("status") == "healthy" else "degraded"
    return {
        "status": overall_status,
        "service": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database": db_status,
        "storage_provider": settings.STORAGE_PROVIDER,
        "signed_url_ttl_seconds": settings.SIGNED_URL_EXPIRATION_SECONDS
    }

@app.get("/", include_in_schema=False)
def root():
    return {
        "service": settings.APP_NAME,
        "version": "1.0.0",
        "docs": "/docs",
        "api_v1": settings.API_V1_PREFIX,
        "api_groups": [
            f"{settings.API_V1_PREFIX}/patients",
            f"{settings.API_V1_PREFIX}/xrays",
            f"{settings.API_V1_PREFIX}/research/submissions",
            f"{settings.API_V1_PREFIX}/research/datasets",
            f"{settings.API_V1_PREFIX}/analyses",
            f"{settings.API_V1_PREFIX}/academy/cases",
            f"{settings.API_V1_PREFIX}/academy/references",
            f"{settings.API_V1_PREFIX}/clinical/reviews",
            f"{settings.API_V1_PREFIX}/models",
            f"{settings.API_V1_PREFIX}/admin/audit-logs",
        ]
    }
