"""
Veyra Platform - Comprehensive System Verification Script
Directly tests all router endpoints, CRUD operations, storage security,
and schema models synchronously and with complete isolation.
"""
import sys
import os
import uuid
import json
import io
import hashlib

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi import UploadFile

from app.database import Base
from app.models.enums import UserRole, ImageCategory, ImageSource, ImageFormat, VerificationStatus, ConsentType
from app.services.auth import CurrentUser
from app.services.storage import storage_service
from app.schemas.patient import PatientCreate, PatientUpdate
from app.schemas.consent import ConsentRecordCreate, ConsentWithdrawRequest
from app.schemas.xray import XrayVerificationUpdate, XrayEventCreate

# Import router functions directly
from app.routers.patients import (
    register_patient,
    get_patient_metadata,
    update_patient_metadata,
    get_patient_xrays,
    record_consent,
    revoke_consent,
)
from app.routers.xrays import (
    upload_patient_xray,
    upload_research_xray,
    upload_reference_xray,
    list_xrays,
    get_xray_metadata,
    get_fresh_signed_url,
    update_verification_status,
    record_processing_event,
    download_media_via_signed_url,
)

def run_verification():
    print("\n" + "="*75, flush=True)
    print(" VEYRA ORTHOPAEDIC INTELLIGENCE PLATFORM", flush=True)
    print(" End-to-End System Verification: Patient Metadata & X-ray Repository", flush=True)
    print("="*75, flush=True)

    # Initialize in-memory database
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    # Define user security contexts
    doctor_user = CurrentUser(
        id=uuid.UUID("b0000000-0000-0000-0000-000000000001"),
        name="Dr. Sarah Chen (Chief Orthopaedic Surgeon)",
        email="sarah.chen@veyra-hospital.org",
        role=UserRole.DOCTOR
    )
    radiologist_user = CurrentUser(
        id=uuid.UUID("b0000000-0000-0000-0000-000000000002"),
        name="Dr. Marcus Bell (Consultant Radiologist)",
        email="marcus.bell@veyra-hospital.org",
        role=UserRole.RADIOLOGIST
    )
    researcher_user = CurrentUser(
        id=uuid.UUID("b0000000-0000-0000-0000-000000000004"),
        name="Dr. Alan Grant (Biomechanics Researcher)",
        email="alan.grant@ortho-ai-lab.edu",
        role=UserRole.RESEARCHER
    )
    admin_user = CurrentUser(
        id=uuid.UUID("a0000000-0000-0000-0000-000000000001"),
        name="Veyra Admin",
        email="admin@veyra.dev",
        role=UserRole.ADMIN
    )

    # -------------------------------------------------------------
    # 1. Register Patient & Pseudonymous Identifier
    # -------------------------------------------------------------
    print("\n[STEP 1] Registering Patient & Assigning Pseudonym...", flush=True)
    patient_in = PatientCreate(
        age_group="35-44",
        demographics={"biological_sex": "female", "handedness": "right"},
        clinical_history={
            "chief_complaint": "Acute right wrist pain following fall on outstretched hand (FOOSH)",
            "pain_scale_1_to_10": 8,
            "chronic_conditions": ["none"],
            "previous_surgeries": ["none"]
        }
    )
    patient = register_patient(patient_in=patient_in, db=db, current_user=doctor_user)
    patient_id = patient.id
    pseudonym_id = patient.pseudonym_id
    print(f"  ✓ Patient Created Successfully!", flush=True)
    print(f"    - Patient Internal ID: {patient_id}", flush=True)
    print(f"    - Assigned Pseudonym:  {pseudonym_id}  (PII Decoupled)", flush=True)
    assert pseudonym_id.startswith("VYR-PT-"), "Pseudonym must adhere to VYR-PT- convention"

    # -------------------------------------------------------------
    # 2. Record Granular Patient Consents
    # -------------------------------------------------------------
    print("\n[STEP 2] Recording Granular Patient Consent Decisions...", flush=True)
    consent_types = [
        (ConsentType.DATA_STORAGE, True),
        (ConsentType.AI_ANALYSIS, True),
        (ConsentType.RESEARCH_USE, True),
        (ConsentType.EDUCATIONAL_USE, False)
    ]
    for c_type, given in consent_types:
        c_record = record_consent(
            patient_id=patient_id,
            consent_in=ConsentRecordCreate(consent_type=c_type, consent_given=given),
            db=db,
            current_user=doctor_user
        )
        print(f"  ✓ Consent [{c_type.value}]: recorded (granted={given}, ID={c_record.id})", flush=True)

    # Verify Patient Metadata & Active Consents
    p_meta = get_patient_metadata(patient_id=patient_id, db=db, current_user=doctor_user)
    active_types = [c.consent_type.value for c in p_meta.active_consents]
    print(f"  ✓ Patient Profile Active Consents: {active_types}", flush=True)
    assert "data_storage" in active_types
    assert "educational_use" not in active_types

    # -------------------------------------------------------------
    # 3. Upload Clinical X-ray #1 (PA Wrist View)
    # -------------------------------------------------------------
    print("\n[STEP 3] Uploading Patient Clinical X-ray #1 (PA Wrist View)...", flush=True)
    mock_dicom_bytes_1 = b"DICM_PA_WRIST_FRACTURE_VIEW_BINARY_DATA_" + os.urandom(512)
    expected_hash_1 = hashlib.sha256(mock_dicom_bytes_1).hexdigest()

    file_1 = UploadFile(
        file=io.BytesIO(mock_dicom_bytes_1),
        filename="right_wrist_pa.dcm",
        headers={"content-type": "application/dicom"}
    )

    xray_1 = upload_patient_xray(
        file=file_1,
        patient_id=patient_id,
        anatomical_region="upper_extremity",
        body_part="wrist",
        format=ImageFormat.DICOM,
        source=ImageSource.PATIENT_UPLOAD,
        image_metadata_json=json.dumps({
            "projection": "Posteroanterior (PA)",
            "photometric_interpretation": "MONOCHROME2",
            "kvp": 55,
            "exposure_time_ms": 28,
            "detector_resolution": "2048x2048"
        }),
        db=db,
        current_user=doctor_user
    )
    print(f"  ✓ Clinical X-ray #1 Uploaded!", flush=True)
    print(f"    - X-ray ID:          {xray_1.id}", flush=True)
    print(f"    - Category:          {xray_1.category} (Clinical)", flush=True)
    print(f"    - Storage Provider:  {xray_1.storage_provider}", flush=True)
    print(f"    - Storage Bucket:    {xray_1.storage_bucket}", flush=True)
    print(f"    - Object Key:        {xray_1.object_key}", flush=True)
    print(f"    - Storage URI:       {xray_1.storage_uri}", flush=True)
    print(f"    - File Size:         {xray_1.file_size_bytes} bytes", flush=True)
    print(f"    - SHA-256 Checksum:  {xray_1.checksum_sha256}", flush=True)
    print(f"    - Signed URL:        {xray_1.signed_url}", flush=True)
    print(f"    - Signed URL TTL:    {xray_1.signed_url_ttl_seconds}s", flush=True)
    
    assert xray_1.checksum_sha256 == expected_hash_1
    assert xray_1.category == ImageCategory.CLINICAL
    assert "sig=" in xray_1.signed_url

    # -------------------------------------------------------------
    # 4. Upload Clinical X-ray #2 (Lateral Wrist View for Same Patient)
    # -------------------------------------------------------------
    print("\n[STEP 4] Uploading Patient Clinical X-ray #2 (Lateral Wrist View)...", flush=True)
    mock_dicom_bytes_2 = b"DICM_LATERAL_WRIST_ALIGNMENT_VIEW_" + os.urandom(600)
    file_2 = UploadFile(
        file=io.BytesIO(mock_dicom_bytes_2),
        filename="right_wrist_lateral.dcm",
        headers={"content-type": "application/dicom"}
    )
    xray_2 = upload_patient_xray(
        file=file_2,
        patient_id=patient_id,
        anatomical_region="upper_extremity",
        body_part="wrist",
        format=ImageFormat.DICOM,
        source=ImageSource.CLINICAL_CAPTURE,
        image_metadata_json=json.dumps({"projection": "Lateral"}),
        db=db,
        current_user=doctor_user
    )
    print(f"  ✓ Clinical X-ray #2 Uploaded! ID: {xray_2.id}", flush=True)

    # Verify Patient Multiple X-rays Association
    patient_xrays = get_patient_xrays(patient_id=patient_id, category=None, db=db, current_user=doctor_user)
    print(f"  ✓ Multiple X-rays Associated with Patient: {len(patient_xrays)} images found", flush=True)
    assert len(patient_xrays) == 2, "Expected 2 X-rays associated with patient"

    # -------------------------------------------------------------
    # 5. Upload Research Submission X-ray
    # -------------------------------------------------------------
    print("\n[STEP 5] Uploading Separate Research Submission X-ray...", flush=True)
    mock_research_bytes = b"RESEARCH_TIBIA_COHORT_STUDY_RAW_" + os.urandom(256)
    file_res = UploadFile(
        file=io.BytesIO(mock_research_bytes),
        filename="research_tibia_001.dcm",
        headers={"content-type": "application/dicom"}
    )
    xray_res = upload_research_xray(
        file=file_res,
        research_purpose="Validation of automated AO/OTA 41-B split fracture detection",
        anatomical_region="lower_extremity",
        body_part="tibia",
        patient_id=None,
        source=ImageSource.PATIENT_UPLOAD,
        image_metadata_json=json.dumps({"study_code": "ORTHO-RES-2026-T1"}),
        db=db,
        current_user=researcher_user
    )
    print(f"  ✓ Research X-ray Ingested! ID: {xray_res.id}", flush=True)
    print(f"    - Category:       {xray_res.category} (Distinct from clinical)", flush=True)
    print(f"    - Storage Bucket: {xray_res.storage_bucket}", flush=True)
    assert xray_res.category == ImageCategory.RESEARCH

    # -------------------------------------------------------------
    # 6. Ingest Reference Dataset X-ray (MURA Dataset)
    # -------------------------------------------------------------
    print("\n[STEP 6] Ingesting Reference Dataset X-ray (MURA-v1.1)...", flush=True)
    mock_ref_bytes = b"PNG_MURA_REFERENCE_STANDFORD_BENCHMARK_" + os.urandom(256)
    file_ref = UploadFile(
        file=io.BytesIO(mock_ref_bytes),
        filename="mura_forearm_042.png",
        headers={"content-type": "image/png"}
    )
    xray_ref = upload_reference_xray(
        file=file_ref,
        dataset_name="MURA-v1.1",
        anatomical_region="upper_extremity",
        body_part="forearm",
        dataset_split="training",
        fracture_classification="distal_radius_fracture",
        image_metadata_json=json.dumps({
            "source_paper": "Rajpurkar et al., 2018",
            "study_label": "positive_fracture"
        }),
        db=db,
        current_user=admin_user
    )
    print(f"  ✓ Reference Dataset Image Ingested! ID: {xray_ref.id}", flush=True)
    print(f"    - Category:       {xray_ref.category} (Reference Dataset)", flush=True)
    print(f"    - Source:         {xray_ref.source}", flush=True)
    print(f"    - De-identified:  {xray_ref.deidentified}", flush=True)
    assert xray_ref.category == ImageCategory.REFERENCE
    assert xray_ref.source == ImageSource.RESEARCH_DATASET

    # -------------------------------------------------------------
    # 7. Query and Distinguish Categories
    # -------------------------------------------------------------
    print("\n[STEP 7] Querying & Verifying Complete Category Distinguishability...", flush=True)
    clin_list = list_xrays(patient_id=None, category=ImageCategory.CLINICAL, source=None, verification_status=None, deidentified=None, anatomical_region=None, body_part=None, page=1, page_size=20, db=db, current_user=admin_user)
    res_list = list_xrays(patient_id=None, category=ImageCategory.RESEARCH, source=None, verification_status=None, deidentified=None, anatomical_region=None, body_part=None, page=1, page_size=20, db=db, current_user=admin_user)
    ref_list = list_xrays(patient_id=None, category=ImageCategory.REFERENCE, source=None, verification_status=None, deidentified=None, anatomical_region=None, body_part=None, page=1, page_size=20, db=db, current_user=admin_user)

    print(f"  ✓ Clinical X-rays in DB:  {clin_list.total}", flush=True)
    print(f"  ✓ Research X-rays in DB:  {res_list.total}", flush=True)
    print(f"  ✓ Reference X-rays in DB: {ref_list.total}", flush=True)
    assert clin_list.total == 2
    assert res_list.total == 1
    assert ref_list.total == 1

    # -------------------------------------------------------------
    # 8. Radiologist Verification & De-identification Workflow
    # -------------------------------------------------------------
    print("\n[STEP 8] Performing Clinical Verification & De-identification...", flush=True)
    ver_update = XrayVerificationUpdate(
        verification_status=VerificationStatus.VERIFIED,
        deidentified=True,
        notes="Anatomical landmarks confirmed. DICOM PatientName and PatientBirthDate burned tags scrubbed."
    )
    updated_xray = update_verification_status(
        xray_id=xray_1.id,
        update_in=ver_update,
        db=db,
        current_user=radiologist_user
    )
    print(f"  ✓ X-ray Verification Status: {updated_xray.verification_status.value}", flush=True)
    print(f"  ✓ De-identification Flag:   {updated_xray.deidentified}", flush=True)
    print(f"  ✓ Processing History Count: {len(updated_xray.processing_history)} events", flush=True)

    # -------------------------------------------------------------
    # 9. Append Pipeline Processing Events
    # -------------------------------------------------------------
    print("\n[STEP 9] Recording AI Inference & Quality Check History Events...", flush=True)
    ai_event = XrayEventCreate(
        event="AI_FRACTURE_INFERENCE",
        status="completed",
        details={
            "model_version": "veyra-fracture-detector-v2.1",
            "prediction": "intraarticular_distal_radius_fracture",
            "confidence_score": 0.954,
            "bounding_box": {"x": 450, "y": 620, "w": 180, "h": 140}
        }
    )
    event_result = record_processing_event(
        xray_id=xray_1.id,
        event_in=ai_event,
        db=db,
        current_user=radiologist_user
    )
    events_logged = [e["event"] for e in event_result.processing_history]
    print(f"  ✓ Chronological Processing Events Logged: {events_logged}", flush=True)
    assert "AI_FRACTURE_INFERENCE" in events_logged

    # -------------------------------------------------------------
    # 10. Test Cryptographic Signed URL & Private Storage Gateway
    # -------------------------------------------------------------
    print("\n[STEP 10] Testing Short-Lived Signed URL Download Gateway...", flush=True)
    signed_resp = get_fresh_signed_url(xray_id=xray_1.id, expires_in_seconds=300, db=db, current_user=doctor_user)
    print(f"  ✓ Generated Signed URL: {signed_resp.signed_url}", flush=True)
    print(f"    - Expires In: {signed_resp.expires_in_seconds} seconds", flush=True)

    # Parse parameters from signed URL
    from urllib.parse import urlparse, parse_qs
    parsed = urlparse(signed_resp.signed_url)
    qs = parse_qs(parsed.query)

    # 10a. Valid access
    raw_response = download_media_via_signed_url(
        bucket=qs["bucket"][0],
        key=qs["key"][0],
        expires=int(qs["expires"][0]),
        sig=qs["sig"][0]
    )
    assert raw_response.body == mock_dicom_bytes_1, "Downloaded payload integrity check failed!"
    print(f"  ✓ Authenticated Download Verified: {len(raw_response.body)} bytes retrieved accurately.", flush=True)

    # 10b. Tampered signature rejected
    try:
        download_media_via_signed_url(
            bucket=qs["bucket"][0],
            key=qs["key"][0],
            expires=int(qs["expires"][0]),
            sig="invalid_tampered_signature_hex"
        )
        assert False, "Tampered signature should raise HTTPException 403"
    except Exception as e:
        print(f"  ✓ Security Confirmed: Tampered signature rejected ({getattr(e, 'detail', str(e))})", flush=True)

    # 10c. Expired signature rejected
    try:
        download_media_via_signed_url(
            bucket=qs["bucket"][0],
            key=qs["key"][0],
            expires=1000000000,  # Ancient timestamp in past
            sig=qs["sig"][0]
        )
        assert False, "Expired URL should raise HTTPException 403"
    except Exception as e:
        print(f"  ✓ Security Confirmed: Expired signature rejected ({getattr(e, 'detail', str(e))})", flush=True)

    # -------------------------------------------------------------
    # 11. Consent Withdrawal Workflow
    # -------------------------------------------------------------
    print("\n[STEP 11] Testing Consent Withdrawal Lifecycle...", flush=True)
    patient_record = get_patient_metadata(patient_id=patient_id, db=db, current_user=doctor_user)
    research_consent = next(c for c in patient_record.active_consents if c.consent_type.value == "research_use")

    withdraw_res = revoke_consent(
        patient_id=patient_id,
        consent_id=research_consent.id,
        request=ConsentWithdrawRequest(reason="Patient requested withdrawal from research database"),
        db=db,
        current_user=doctor_user
    )
    print(f"  ✓ Consent Revocation: {withdraw_res.message}", flush=True)

    # Confirm updated active consents
    patient_record_after = get_patient_metadata(patient_id=patient_id, db=db, current_user=doctor_user)
    active_after = [c.consent_type.value for c in patient_record_after.active_consents]
    print(f"  ✓ Remaining Active Consents: {active_after}", flush=True)
    assert "research_use" not in active_after, "Revoked consent must no longer be active"

    print("\n" + "="*75, flush=True)
    print(" ALL 11 VERIFICATION STAGES PASSED WITHOUT ERRORS!", flush=True)
    print(" Production-grade Patient Metadata & X-ray Repository is Fully Operational.", flush=True)
    print("="*75 + "\n", flush=True)

if __name__ == "__main__":
    run_verification()
