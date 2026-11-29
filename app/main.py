"""
Veyra Platform - FastAPI Application Entrypoint
AI-powered Orthopaedic Intelligence Platform
"""
from fastapi import Depends, FastAPI, Request, HTTPException, status
from fastapi.encoders import jsonable_encoder
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from pathlib import Path
from app.routers.workspace import router as workspace_router

from app.services.auth import CurrentUser, get_current_user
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

# Frontend and API have one origin. Do not allow credentialed requests from arbitrary other sites.
app.mount('/ui', StaticFiles(directory=Path(__file__).resolve().parents[1] / 'app' / 'workspace_ui', html=True), name='workspace-ui')

# Only serve the connected build: a stale pre-integration dist contained simulated clinical findings.
DIST = Path(__file__).resolve().parents[1] / 'frontend' / 'dist'
SPA_PATHS = ('/clinical', '/patient', '/academy', '/signin', '/about')
INDEX = DIST / 'index.html'
try:
    app.state.react_ready = (settings.API_V1_PREFIX == '/api/v1' and (DIST / 'assets').is_dir() and
                             'name="veyra-api-contract" content="research-v3-provenance"' in INDEX.read_text(encoding='utf-8'))
except OSError:
    app.state.react_ready = False
if app.state.react_ready:
    app.mount('/assets', StaticFiles(directory=DIST / 'assets'), name='react-assets')
    if (DIST / 'cases').is_dir():  # explicitly packaged educational illustrations, not private storage
        app.mount('/cases', StaticFiles(directory=DIST / 'cases'), name='academy-illustrations')


def react_page():
    return FileResponse(INDEX) if app.state.react_ready else RedirectResponse('/ui/')


for path in SPA_PATHS:
    app.add_api_route(path, react_page, methods=['GET'], include_in_schema=False)


@app.get('/hero-xray.jpg', include_in_schema=False)
@app.get('/favicon.svg', include_in_schema=False)
def public_asset(request: Request):
    if not app.state.react_ready:
        raise HTTPException(404)
    return FileResponse(DIST / request.url.path[1:])  # routes above are two literal filenames


def analysis_path(request: Request) -> bool:
    prefix = settings.API_V1_PREFIX + '/analyze'
    path = request.url.path
    return path == prefix or path.startswith(prefix + '/')


@app.middleware('http')
async def workspace_headers(request: Request, call_next):
    try:
        response = await call_next(request)
    except Exception:
        if not analysis_path(request):
            raise
        response = JSONResponse({'detail': 'Research workspace unavailable.',
                                 'model_version': getattr(request.state, 'model_version', None)}, status_code=500)
    path = request.url.path
    if analysis_path(request):
        # History is a list, possibly empty or mixed-version. Provenance is per row there.
        response.headers.setdefault('X-Model-Version', getattr(request.state, 'model_version', None) or 'null')
    if path.startswith(('/ui', settings.API_V1_PREFIX + '/')) or path in ('/', *SPA_PATHS) or (response.status_code == 404 and response.headers.get('content-type', '').startswith('text/html')):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['Content-Security-Policy'] = "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'; form-action 'self'"
        if path == '/':
            response.headers['Vary'] = 'Accept'
    elif path.startswith('/assets/') and response.status_code in (200, 304):
        # Vite's generated filenames are content-hashed. Never cache an API response or HTML here.
        response.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
        response.headers['X-Content-Type-Options'] = 'nosniff'
    return response


@app.get(settings.API_V1_PREFIX + '/session', tags=['Workspace access'])
def session_summary(user: CurrentUser = Depends(get_current_user)):
    return {'role': user.role.value, 'mode': settings.AUTH_MODE}

@app.exception_handler(StarletteHTTPException)
async def analysis_http_error(request: Request, exc: StarletteHTTPException):
    if not analysis_path(request):
        return await http_exception_handler(request, exc)
    version = (exc.headers or {}).get('X-Model-Version', getattr(request.state, 'model_version', None))
    return JSONResponse({'detail': exc.detail, 'model_version': version}, status_code=exc.status_code, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def analysis_validation_error(request: Request, exc: RequestValidationError):
    if not analysis_path(request):
        return await request_validation_exception_handler(request, exc)
    return JSONResponse({'detail': jsonable_encoder(exc.errors()), 'model_version': None}, status_code=422)


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    version = {'model_version': getattr(request.state, 'model_version', None)} if analysis_path(request) else {}
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"error": "Invalid Input or Integrity Violation", "detail": str(exc), **version},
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
app.include_router(workspace_router, prefix=settings.API_V1_PREFIX)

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
def root(request: Request):
    if 'text/html' in request.headers.get('accept', ''):
        return react_page()
    return {
        "service": settings.APP_NAME,
        "version": "1.0.0",
        "docs": "/docs",
        "api_v1": settings.API_V1_PREFIX,
        "workspace": "/clinical" if app.state.react_ready else "/ui/",
        "lightweight_workspace": "/ui/",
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


@app.get('/{unknown_page:path}', include_in_schema=False)
def unknown_frontend_page(unknown_page: str, request: Request):
    # Unknown UI addresses get useful browser navigation AND a genuine HTTP 404.
    # Never swallow API, asset, hidden-file, or JSON requests with the SPA.
    parts = unknown_page.strip('/').split('/')
    if (app.state.react_ready and 'text/html' in request.headers.get('accept', '')
            and parts[0] not in ('api', 'assets', 'ui', 'cases', 'docs', 'redoc', 'health')
            and all(p.isascii() and p.replace('-', '').replace('_', '').isalnum() for p in parts)):
        return FileResponse(INDEX, status_code=404)
    raise HTTPException(404)
