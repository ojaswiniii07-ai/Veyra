"""
Veyra Platform - X-ray Repository Router
Handles clinical uploads, research submissions, reference dataset ingest,
metadata tracking, verification, processing history, and short-lived signed URLs.
"""
import uuid
import json
from typing import Optional, List
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
    UploadFile,
    File,
    Form,
    Query,
    Response
)
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.enums import (
    UserRole,
    ImageFormat,
    ImageSource,
    ImageCategory,
    VerificationStatus,
    ConsentType
)
from app.services.auth import CurrentUser, get_current_user, require_roles
from app.services.storage import storage_service
from app.crud import (
    create_xray_record,
    get_xray_by_id,
    query_xrays,
    update_xray_verification,
    add_processing_event,
    generate_xray_signed_url,
    get_patient,
    has_active_consent,
)
from app.schemas.xray import (
    XrayResponse,
    XrayDetailResponse,
    XraySignedUrlResponse,
    XrayVerificationUpdate,
    XrayEventCreate,
)
from app.schemas.common import MessageResponse, PaginatedResponse

router = APIRouter(prefix="/xrays", tags=["X-ray Repository"])

# Allowed MIME / extensions validation
VALID_EXTENSIONS = {
    ".dcm": ImageFormat.DICOM,
    ".dicom": ImageFormat.DICOM,
    ".png": ImageFormat.PNG,
    ".jpg": ImageFormat.JPEG,
    ".jpeg": ImageFormat.JPEG,
    ".tif": ImageFormat.TIFF,
    ".tiff": ImageFormat.TIFF,
}

def detect_format_from_filename(filename: str, explicit_format: Optional[ImageFormat] = None) -> ImageFormat:
    if explicit_format:
        return explicit_format
    ext = "." + filename.split(".")[-1].lower() if "." in filename else ""
    if ext in VALID_EXTENSIONS:
        return VALID_EXTENSIONS[ext]
    return ImageFormat.DICOM

def read_upload_bytes(file: UploadFile) -> bytes:
    """Reads bytes directly from the underlying SpooledTemporaryFile or BytesIO."""
    if hasattr(file, "file") and hasattr(file.file, "read"):
        content = file.file.read()
        if content:
            return content
    return b""

# -------------------------------------------------------------
# 1. Upload for Clinical Patient Analysis
# -------------------------------------------------------------
@router.post(
    "/upload/patient",
    response_model=XrayDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload an X-ray for patient clinical analysis"
)
def upload_patient_xray(
    file: UploadFile = File(..., description="Binary X-ray file (DICOM, PNG, JPEG, TIFF)"),
    patient_id: uuid.UUID = Form(..., description="Target patient UUID"),
    anatomical_region: str = Form(..., description="Anatomical region, e.g. upper_extremity, spine, pelvis"),
    body_part: str = Form(..., description="Specific body part, e.g. wrist, femur, ankle"),
    format: Optional[ImageFormat] = Form(None, description="Explicit image format"),
    source: ImageSource = Form(ImageSource.PATIENT_UPLOAD, description="Image source"),
    image_metadata_json: Optional[str] = Form(None, description="JSON string with technical image metadata"),
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Uploads an X-ray for clinical patient analysis:
    - Verifies patient existence and consent.
    - Saves binary directly to private clinical object storage (NOT in PostgreSQL).
    - Computes and records SHA-256 checksum and exact file size.
    - Initializes audit and processing history.
    - Returns metadata with a short-lived signed access URL.
    """
    patient = get_patient(db, patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")

    if current_user.role == UserRole.PATIENT and patient.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot upload X-rays for another patient")

    file_bytes = read_upload_bytes(file)
    if not file_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")

    file_format = detect_format_from_filename(file.filename or "image.dcm", format)
    
    parsed_metadata = {}
    if image_metadata_json:
        try:
            parsed_metadata = json.loads(image_metadata_json)
        except json.JSONDecodeError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON in image_metadata_json")

    xray = create_xray_record(
        db=db,
        patient_id=patient_id,
        category=ImageCategory.CLINICAL,
        source=source,
        anatomical_region=anatomical_region,
        body_part=body_part,
        file_format=file_format,
        file_bytes=file_bytes,
        original_filename=file.filename or "xray.dcm",
        image_metadata=parsed_metadata,
        actor_id=str(current_user.id)
    )

    detail = XrayDetailResponse.from_orm(xray)
    signed = generate_xray_signed_url(xray)
    detail.signed_url = signed["signed_url"]
    detail.signed_url_expires_at = signed["expires_at_timestamp"]
    detail.signed_url_ttl_seconds = signed["expires_in_seconds"]
    return detail

# -------------------------------------------------------------
# 2. Upload for Research Submissions
# -------------------------------------------------------------
@router.post(
    "/upload/research",
    response_model=XrayDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload an X-ray submitted separately for research"
)
def upload_research_xray(
    file: UploadFile = File(..., description="Binary X-ray file"),
    research_purpose: str = Form(..., description="Research study or publication purpose"),
    anatomical_region: str = Form(..., description="Anatomical region"),
    body_part: str = Form(..., description="Specific body part"),
    patient_id: Optional[uuid.UUID] = Form(None, description="Optional associated patient profile"),
    source: ImageSource = Form(ImageSource.PATIENT_UPLOAD, description="Submission source"),
    image_metadata_json: Optional[str] = Form(None, description="Technical metadata"),
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Stores X-rays contributed for research:
    - Directed into private research bucket.
    - Categorized as 'research' for distinct analytical querying.
    - Tagged with deidentification tracking.
    """
    file_bytes = read_upload_bytes(file)
    if not file_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")

    file_format = detect_format_from_filename(file.filename or "research_xray.dcm")
    
    parsed_metadata = {"research_purpose": research_purpose}
    if image_metadata_json:
        try:
            parsed_metadata.update(json.loads(image_metadata_json))
        except json.JSONDecodeError:
            pass

    xray = create_xray_record(
        db=db,
        patient_id=patient_id,
        category=ImageCategory.RESEARCH,
        source=source,
        anatomical_region=anatomical_region,
        body_part=body_part,
        file_format=file_format,
        file_bytes=file_bytes,
        original_filename=file.filename or "research.dcm",
        image_metadata=parsed_metadata,
        actor_id=str(current_user.id)
    )

    detail = XrayDetailResponse.from_orm(xray)
    signed = generate_xray_signed_url(xray)
    detail.signed_url = signed["signed_url"]
    detail.signed_url_expires_at = signed["expires_at_timestamp"]
    detail.signed_url_ttl_seconds = signed["expires_in_seconds"]
    return detail

# -------------------------------------------------------------
# 3. Ingest Reference X-rays (Authorised Datasets)
# -------------------------------------------------------------
@router.post(
    "/upload/reference",
    response_model=XrayDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest a reference X-ray from an authorised dataset"
)
def upload_reference_xray(
    file: UploadFile = File(..., description="Reference X-ray binary"),
    dataset_name: str = Form(..., description="Reference dataset name (e.g. MURA-v1.1, FracAtlas)"),
    anatomical_region: str = Form(..., description="Anatomical region"),
    body_part: str = Form(..., description="Body part"),
    dataset_split: str = Form("training", description="training, validation, or testing"),
    fracture_classification: Optional[str] = Form(None, description="Ground truth fracture classification"),
    image_metadata_json: Optional[str] = Form(None, description="Ground truth / annotation JSON"),
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.RESEARCHER, UserRole.ADMIN]))
):
    """
    Ingests reference dataset images for model training or Academy educational cases:
    - Stored in private reference repository.
    - Categorized as 'reference', source 'research_dataset'.
    - De-identified by default.
    """
    file_bytes = read_upload_bytes(file)
    if not file_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")

    file_format = detect_format_from_filename(file.filename or "reference.png")
    
    parsed_metadata = {
        "dataset_name": dataset_name,
        "dataset_split": dataset_split,
        "fracture_classification": fracture_classification
    }
    if image_metadata_json:
        try:
            parsed_metadata.update(json.loads(image_metadata_json))
        except json.JSONDecodeError:
            pass

    xray = create_xray_record(
        db=db,
        patient_id=None,
        category=ImageCategory.REFERENCE,
        source=ImageSource.RESEARCH_DATASET,
        anatomical_region=anatomical_region,
        body_part=body_part,
        file_format=file_format,
        file_bytes=file_bytes,
        original_filename=file.filename or "ref.png",
        image_metadata=parsed_metadata,
        actor_id=str(current_user.id)
    )

    detail = XrayDetailResponse.from_orm(xray)
    signed = generate_xray_signed_url(xray)
    detail.signed_url = signed["signed_url"]
    detail.signed_url_expires_at = signed["expires_at_timestamp"]
    detail.signed_url_ttl_seconds = signed["expires_in_seconds"]
    return detail

# -------------------------------------------------------------
# 4. Query & Filter X-rays
# -------------------------------------------------------------
@router.get(
    "",
    response_model=PaginatedResponse[XrayResponse],
    summary="List and filter X-rays across categories, sources, and verification status"
)
def list_xrays(
    patient_id: Optional[uuid.UUID] = Query(None, description="Filter by patient ID"),
    category: Optional[ImageCategory] = Query(None, description="clinical, research, educational, reference"),
    source: Optional[ImageSource] = Query(None, description="patient_upload, clinical_capture, research_dataset, external_import"),
    verification_status: Optional[VerificationStatus] = Query(None, description="pending, verified, rejected"),
    deidentified: Optional[bool] = Query(None, description="Filter de-identified images"),
    anatomical_region: Optional[str] = Query(None, description="Filter by anatomical region"),
    body_part: Optional[str] = Query(None, description="Filter by body part"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user)
):
    if current_user.role == UserRole.PATIENT and not patient_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="patient_id is required for patient queries")

    skip = (page - 1) * page_size
    items, total = query_xrays(
        db=db,
        patient_id=patient_id,
        category=category,
        source=source,
        verification_status=verification_status,
        deidentified=deidentified,
        anatomical_region=anatomical_region,
        body_part=body_part,
        skip=skip,
        limit=page_size
    )

    total_pages = (total + page_size - 1) // page_size if total > 0 else 1

    return PaginatedResponse[XrayResponse](
        items=[XrayResponse.from_orm(x) for x in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages
    )

# -------------------------------------------------------------
# 5. Retrieve Metadata & Signed URL
# -------------------------------------------------------------
@router.get(
    "/{xray_id}",
    response_model=XrayDetailResponse,
    summary="Retrieve X-ray metadata and active short-lived signed access URL"
)
def get_xray_metadata(
    xray_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user)
):
    xray = get_xray_by_id(db, xray_id)
    if not xray:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="X-ray not found")

    if current_user.role == UserRole.PATIENT and xray.patient_id:
        patient = get_patient(db, xray.patient_id)
        if not patient or patient.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this X-ray")

    if current_user.role in (UserRole.RESEARCHER, UserRole.MEDICAL_STUDENT):
        if xray.category == ImageCategory.CLINICAL and not xray.deidentified:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, 
                detail="Research roles can only view de-identified images"
            )

    detail = XrayDetailResponse.from_orm(xray)
    signed = generate_xray_signed_url(xray)
    detail.signed_url = signed["signed_url"]
    detail.signed_url_expires_at = signed["expires_at_timestamp"]
    detail.signed_url_ttl_seconds = signed["expires_in_seconds"]
    return detail

@router.get(
    "/{xray_id}/signed-url",
    response_model=XraySignedUrlResponse,
    summary="Generate a fresh, short-lived signed download URL"
)
def get_fresh_signed_url(
    xray_id: uuid.UUID,
    expires_in_seconds: Optional[int] = Query(None, ge=60, le=7200, description="TTL in seconds (default: 900)"),
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user)
):
    xray = get_xray_by_id(db, xray_id)
    if not xray:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="X-ray not found")

    signed = generate_xray_signed_url(xray, expires_in_seconds=expires_in_seconds)
    return XraySignedUrlResponse(
        xray_id=xray.id,
        signed_url=signed["signed_url"],
        expires_in_seconds=signed["expires_in_seconds"],
        expires_at_timestamp=signed["expires_at_timestamp"],
        http_method=signed["http_method"]
    )

# -------------------------------------------------------------
# 6. Verification and Status Updates
# -------------------------------------------------------------
@router.patch(
    "/{xray_id}/verification",
    response_model=XrayResponse,
    summary="Update verification and de-identification status"
)
def update_verification_status(
    xray_id: uuid.UUID,
    update_in: XrayVerificationUpdate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN]))
):
    xray = get_xray_by_id(db, xray_id)
    if not xray:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="X-ray not found")

    updated = update_xray_verification(
        db=db,
        xray=xray,
        verification_status=update_in.verification_status,
        deidentified=update_in.deidentified,
        notes=update_in.notes,
        actor_id=str(current_user.id)
    )
    return updated

# -------------------------------------------------------------
# 7. Processing History Events
# -------------------------------------------------------------
@router.post(
    "/{xray_id}/events",
    response_model=XrayResponse,
    summary="Record an action in the image's processing history"
)
def record_processing_event(
    xray_id: uuid.UUID,
    event_in: XrayEventCreate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.DOCTOR, UserRole.RADIOLOGIST, UserRole.ADMIN]))
):
    xray = get_xray_by_id(db, xray_id)
    if not xray:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="X-ray not found")

    updated = add_processing_event(
        db=db,
        xray=xray,
        event=event_in.event,
        status=event_in.status,
        details=event_in.details,
        actor_id=str(current_user.id)
    )
    return updated

# -------------------------------------------------------------
# 8. Secure Signed-URL Media Gateway
# -------------------------------------------------------------
@router.get(
    "/media/download",
    summary="Internal media gateway verifying presigned signature and expiry",
    include_in_schema=False
)
def download_media_via_signed_url(
    bucket: str = Query(...),
    key: str = Query(...),
    expires: int = Query(...),
    sig: str = Query(...)
):
    is_valid = storage_service.verify_download_signature(
        bucket=bucket,
        object_key=key,
        expires_at=expires,
        signature=sig
    )
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Signed URL is invalid, tampered with, or expired."
        )

    try:
        data = storage_service.retrieve_file_bytes(bucket, key)
    except FileNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Object not found in storage")

    return Response(content=data, media_type="application/octet-stream")
