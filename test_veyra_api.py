"""
End-to-End Test Suite for Veyra Patient Metadata & X-ray Repository
"""
import sys
import os
import uuid
import json
import io
import hashlib

# Ensure root directory is on PYTHONPATH
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.config import settings
from app.models.enums import UserRole, ImageCategory, ImageSource, VerificationStatus, ConsentType

# In-memory SQLite database for testing
TEST_DATABASE_URL = "sqlite:///:memory:"
test_engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

# Create all tables in test database
Base.metadata.create_all(bind=test_engine)

def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)

def test_full_pipeline():
    print("\n" + "="*70)
    print("STARTING VEYRA PATIENT METADATA & X-RAY REPOSITORY VERIFICATION")
    print("="*70)

    # Headers for simulated authenticated users
    admin_headers = {
        "X-User-Id": "a0000000-0000-0000-0000-000000000001",
        "X-User-Role": "admin",
        "X-User-Name": "System Admin",
        "X-User-Email": "admin@veyra.dev"
    }
    doctor_headers = {
        "X-User-Id": "b0000000-0000-0000-0000-000000000001",
        "X-User-Role": "doctor",
        "X-User-Name": "Dr. Sarah Chen",
        "X-User-Email": "sarah.chen@hospital.org"
    }
    researcher_headers = {
        "X-User-Id": "b0000000-0000-0000-0000-000000000004",
        "X-User-Role": "researcher",
        "X-User-Name": "Dr. Alan Grant",
        "X-User-Email": "grant@ortho-research.edu"
    }

    # -------------------------------------------------------------
    # 1. Register Patient & Pseudonymous Identifier
    # -------------------------------------------------------------
    print("\n[STEP 1] Registering Patient & Assigning Pseudonym...")
    patient_payload = {
        "age_group": "35-44",
        "demographics": {
            "biological_sex": "female",
            "occupation": "athletic_trainer"
        },
        "clinical_history": {
            "previous_fractures": ["right_clavicle_2018"],
            "chronic_conditions": ["none"],
            "allergies": ["penicillin"]
        }
    }
    res = client.post("/api/v1/patients", json=patient_payload, headers=doctor_headers)
    assert res.status_code == 201, f"Failed: {res.text}"
    patient_data = res.json()
    patient_id = patient_data["id"]
    pseudonym_id = patient_data["pseudonym_id"]
    print(f"  ✓ Patient Created! ID: {patient_id}")
    print(f"  ✓ Pseudonym Assigned: {pseudonym_id}")
    assert pseudonym_id.startswith("VYR-PT-"), "Pseudonym format must start with VYR-PT-"

    # -------------------------------------------------------------
    # 2. Record Patient Consents
    # -------------------------------------------------------------
    print("\n[STEP 2] Recording Granular Consent Records...")
    consents_to_grant = [
        {"consent_type": "data_storage", "consent_given": True},
        {"consent_type": "ai_analysis", "consent_given": True},
        {"consent_type": "research_use", "consent_given": True},
        {"consent_type": "educational_use", "consent_given": False}
    ]
    for c in consents_to_grant:
        c_res = client.post(f"/api/v1/patients/{patient_id}/consents", json=c, headers=doctor_headers)
        assert c_res.status_code == 201, f"Failed to record consent: {c_res.text}"
        c_data = c_res.json()
        print(f"  ✓ Consent '{c['consent_type']}': given={c['consent_given']}, ID={c_data['id']}")

    # -------------------------------------------------------------
    # 3. Upload Clinical X-ray #1 (Wrist X-ray)
    # -------------------------------------------------------------
    print("\n[STEP 3] Uploading Clinical Patient X-ray #1 (Wrist)...")
    mock_dicom_bytes_1 = b"DICM_MOCK_IMAGE_PAYLOAD_WRIST_AP_LATERAL_4096_BYTES_" + os.urandom(256)
    expected_checksum_1 = hashlib.sha256(mock_dicom_bytes_1).hexdigest()

    form_data_1 = {
        "patient_id": patient_id,
        "anatomical_region": "upper_extremity",
        "body_part": "wrist",
        "format": "dicom",
        "source": "patient_upload",
        "image_metadata_json": json.dumps({
            "views": ["AP", "Lateral"],
            "pixel_spacing": [0.143, 0.143],
            "kvp": 55,
            "exposure_time_ms": 25
        })
    }
    files_1 = {"file": ("patient_wrist_case1.dcm", io.BytesIO(mock_dicom_bytes_1), "application/dicom")}

    upload_res_1 = client.post("/api/v1/xrays/upload/patient", data=form_data_1, files=files_1, headers=doctor_headers)
    assert upload_res_1.status_code == 201, f"Upload 1 failed: {upload_res_1.text}"
    xray_1 = upload_res_1.json()
    xray_1_id = xray_1["id"]
    print(f"  ✓ X-ray #1 Uploaded! ID: {xray_1_id}")
    print(f"  ✓ Category: {xray_1['category']}")
    print(f"  ✓ Source: {xray_1['source']}")
    print(f"  ✓ Storage Bucket: {xray_1['storage_bucket']}")
    print(f"  ✓ Object Key: {xray_1['object_key']}")
    print(f"  ✓ Storage URI: {xray_1['storage_uri']}")
    print(f"  ✓ SHA-256 Checksum: {xray_1['checksum_sha256']}")
    print(f"  ✓ Short-Lived Signed URL Generated: {xray_1['signed_url']}")
    print(f"  ✓ Signed URL TTL: {xray_1['signed_url_ttl_seconds']}s")

    assert xray_1["checksum_sha256"] == expected_checksum_1, "Checksum mismatch"
    assert xray_1["category"] == "clinical"
    assert "signed_url" in xray_1 and "expires" in xray_1["signed_url"]

    # -------------------------------------------------------------
    # 4. Upload Clinical X-ray #2 for SAME Patient (Scaphoid view)
    # -------------------------------------------------------------
    print("\n[STEP 4] Uploading Clinical Patient X-ray #2 for Same Patient (Scaphoid)...")
    mock_dicom_bytes_2 = b"DICM_MOCK_IMAGE_PAYLOAD_SCAPHOID_OBLIQUE_" + os.urandom(300)
    expected_checksum_2 = hashlib.sha256(mock_dicom_bytes_2).hexdigest()

    form_data_2 = {
        "patient_id": patient_id,
        "anatomical_region": "upper_extremity",
        "body_part": "scaphoid",
        "format": "dicom",
        "source": "clinical_capture",
        "image_metadata_json": json.dumps({"view": "Ulnar Deviation Scaphoid", "kvp": 52})
    }
    files_2 = {"file": ("scaphoid_view.dcm", io.BytesIO(mock_dicom_bytes_2), "application/dicom")}

    upload_res_2 = client.post("/api/v1/xrays/upload/patient", data=form_data_2, files=files_2, headers=doctor_headers)
    assert upload_res_2.status_code == 201, f"Upload 2 failed: {upload_res_2.text}"
    xray_2 = upload_res_2.json()
    xray_2_id = xray_2["id"]
    print(f"  ✓ X-ray #2 Uploaded! ID: {xray_2_id}")

    # -------------------------------------------------------------
    # 5. Verify Patient Multiple X-rays Association
    # -------------------------------------------------------------
    print("\n[STEP 5] Verifying Multiple X-rays Associated with Patient...")
    patient_xrays_res = client.get(f"/api/v1/patients/{patient_id}/xrays", headers=doctor_headers)
    assert patient_xrays_res.status_code == 200
    p_xrays = patient_xrays_res.json()
    print(f"  ✓ Found {len(p_xrays)} X-rays associated with Patient {pseudonym_id}")
    assert len(p_xrays) == 2, f"Expected 2 X-rays for patient, found {len(p_xrays)}"
    for px in p_xrays:
        print(f"    - X-ray {px['id']} ({px['body_part']}) signed_url present: {bool(px.get('signed_url'))}")

    # -------------------------------------------------------------
    # 6. Upload Research Submission X-ray
    # -------------------------------------------------------------
    print("\n[STEP 6] Uploading Separate Research Submission X-ray...")
    mock_research_bytes = b"RESEARCH_STUDY_XRAY_TIBIA_FIBULA_ANONYMIZED_" + os.urandom(128)
    form_data_res = {
        "research_purpose": "Multi-center study on tibial plateau fracture classifications",
        "anatomical_region": "lower_extremity",
        "body_part": "tibia",
        "source": "patient_upload",
        "image_metadata_json": json.dumps({"cohort": "TRAUMA_2026", "deidentified_at_source": True})
    }
    files_res = {"file": ("tibial_plateau_study.dcm", io.BytesIO(mock_research_bytes), "application/dicom")}

    res_upload_res = client.post("/api/v1/xrays/upload/research", data=form_data_res, files=files_res, headers=researcher_headers)
    assert res_upload_res.status_code == 201, f"Research upload failed: {res_upload_res.text}"
    xray_res = res_upload_res.json()
    xray_res_id = xray_res["id"]
    print(f"  ✓ Research X-ray Uploaded! ID: {xray_res_id}")
    print(f"  ✓ Category: {xray_res['category']} (Distinguishable from clinical)")
    print(f"  ✓ Storage Bucket: {xray_res['storage_bucket']}")
    assert xray_res["category"] == "research"

    # -------------------------------------------------------------
    # 7. Ingest Reference Dataset X-ray
    # -------------------------------------------------------------
    print("\n[STEP 7] Ingesting Reference Dataset X-ray (MURA)...")
    mock_ref_bytes = b"PNG_MURA_REFERENCE_DATASET_BENCHMARK_IMAGE_" + os.urandom(128)
    form_data_ref = {
        "dataset_name": "MURA-v1.1",
        "anatomical_region": "upper_extremity",
        "body_part": "forearm",
        "dataset_split": "training",
        "fracture_classification": "distal_radius_fracture",
        "image_metadata_json": json.dumps({
            "annotators": ["Senior Musculoskeletal Radiologist A", "Senior Radiologist B"],
            "inter_annotator_cohen_kappa": 0.89
        })
    }
    files_ref = {"file": ("mura_forearm_positive.png", io.BytesIO(mock_ref_bytes), "image/png")}

    ref_upload_res = client.post("/api/v1/xrays/upload/reference", data=form_data_ref, files=files_ref, headers=admin_headers)
    assert ref_upload_res.status_code == 201, f"Reference upload failed: {ref_upload_res.text}"
    xray_ref = ref_upload_res.json()
    xray_ref_id = xray_ref["id"]
    print(f"  ✓ Reference X-ray Ingested! ID: {xray_ref_id}")
    print(f"  ✓ Category: {xray_ref['category']} (Authorised reference)")
    print(f"  ✓ Source: {xray_ref['source']}")
    assert xray_ref["category"] == "reference"
    assert xray_ref["source"] == "research_dataset"

    # -------------------------------------------------------------
    # 8. Query and Filter (Distinguish Categories)
    # -------------------------------------------------------------
    print("\n[STEP 8] Querying & Filtering Across Distinguishable Categories...")
    
    # Filter clinical
    clin_query = client.get("/api/v1/xrays?category=clinical", headers=admin_headers).json()
    print(f"  ✓ Clinical X-rays count: {clin_query['total']}")
    assert clin_query["total"] >= 2

    # Filter research
    res_query = client.get("/api/v1/xrays?category=research", headers=admin_headers).json()
    print(f"  ✓ Research X-rays count: {res_query['total']}")
    assert res_query["total"] >= 1

    # Filter reference
    ref_query = client.get("/api/v1/xrays?category=reference", headers=admin_headers).json()
    print(f"  ✓ Reference X-rays count: {ref_query['total']}")
    assert ref_query["total"] >= 1

    # -------------------------------------------------------------
    # 9. Test Verification and De-identification Workflow
    # -------------------------------------------------------------
    print("\n[STEP 9] Updating Verification Status and De-identification...")
    patch_payload = {
        "verification_status": "verified",
        "deidentified": True,
        "notes": "Verified by Chief of Orthopaedics; patient PHI burned into DICOM tags successfully scrubbed."
    }
    ver_res = client.patch(f"/api/v1/xrays/{xray_1_id}/verification", json=patch_payload, headers=doctor_headers)
    assert ver_res.status_code == 200
    v_data = ver_res.json()
    print(f"  ✓ X-ray #1 Verification: {v_data['verification_status']}")
    print(f"  ✓ X-ray #1 Deidentified: {v_data['deidentified']}")
    print(f"  ✓ Total Processing History Events: {len(v_data['processing_history'])}")
    assert v_data["verification_status"] == "verified"
    assert v_data["deidentified"] is True

    # -------------------------------------------------------------
    # 10. Record Pipeline Processing Event
    # -------------------------------------------------------------
    print("\n[STEP 10] Appending AI Pipeline Processing Event...")
    event_payload = {
        "event": "AI_INFERENCE_COMPLETED",
        "status": "success",
        "details": {
            "model": "veyra-fracture-detector-v2.1",
            "findings_detected": True,
            "fracture_class": "Colles_fracture",
            "confidence": 0.94
        }
    }
    event_res = client.post(f"/api/v1/xrays/{xray_1_id}/events", json=event_payload, headers=doctor_headers)
    assert event_res.status_code == 200
    e_data = event_res.json()
    last_event = e_data["processing_history"][-1]
    print(f"  ✓ Appended Event: {last_event['event']} (status: {last_event['status']})")
    assert last_event["event"] == "AI_INFERENCE_COMPLETED"

    # -------------------------------------------------------------
    # 11. Test Short-Lived Signed URL Download Gateway
    # -------------------------------------------------------------
    print("\n[STEP 11] Testing Short-Lived Presigned URL Download Gateway...")
    signed_res = client.get(f"/api/v1/xrays/{xray_1_id}/signed-url?expires_in_seconds=600", headers=doctor_headers)
    assert signed_res.status_code == 200
    signed_info = signed_res.json()
    signed_url = signed_info["signed_url"]
    print(f"  ✓ Generated Signed URL: {signed_url}")

    # Access the media using the signed URL
    media_res = client.get(signed_url)
    assert media_res.status_code == 200, f"Signed URL download failed: {media_res.text}"
    assert media_res.content == mock_dicom_bytes_1, "Downloaded payload does not match original binary!"
    print(f"  ✓ Downloaded binary payload verified ({len(media_res.content)} bytes). Integrity confirmed!")

    # Tampered signature should be rejected (403)
    tampered_url = signed_url.replace("sig=", "sig=tampered_invalid_signature_")
    tampered_res = client.get(tampered_url)
    assert tampered_res.status_code == 403, "Tampered signed URL should be rejected with 403"
    print("  ✓ Security check passed: Tampered signature correctly rejected (403 Forbidden).")

    # -------------------------------------------------------------
    # 12. Withdraw Consent Test
    # -------------------------------------------------------------
    print("\n[STEP 12] Testing Consent Withdrawal...")
    patient_detail = client.get(f"/api/v1/patients/{patient_id}", headers=doctor_headers).json()
    research_consent = next(c for c in patient_detail["active_consents"] if c["consent_type"] == "research_use")
    
    withdraw_res = client.post(f"/api/v1/patients/{patient_id}/consents/{research_consent['id']}/withdraw", headers=doctor_headers)
    assert withdraw_res.status_code == 200
    print(f"  ✓ Consent for research_use withdrawn successfully.")

    # Re-check active consents
    patient_detail_after = client.get(f"/api/v1/patients/{patient_id}", headers=doctor_headers).json()
    active_types = [c["consent_type"] for c in patient_detail_after["active_consents"]]
    assert "research_use" not in active_types, "Withdrawn consent must not appear in active consents"
    print(f"  ✓ Verified: 'research_use' is no longer in active consents: {active_types}")

    print("\n" + "="*70)
    print("ALL TESTS PASSED SUCCESSFULLY! COMPLETE FUNCTIONALITY VERIFIED.")
    print("="*70)

if __name__ == "__main__":
    test_full_pipeline()
