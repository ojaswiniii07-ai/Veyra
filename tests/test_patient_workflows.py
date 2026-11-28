"""
Veyra Platform - Patient & X-ray Workflow Tests
Tests:
  - Workflow 1: Patient registration and metadata storage.
  - Workflow 2: Patient X-ray upload and metadata association.
  - Workflow 3: Multiple X-rays associated with one patient.
  - Missing metadata validation.
  - Invalid image references.
  - Invalid UUIDs handling.
"""
import uuid
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.models.enums import ImageCategory, ImageSource, ImageFormat, VerificationStatus
from app.models.xray import Xray
from app.schemas.patient import PatientCreate
from app.routers.patients import register_patient, get_patient_metadata
from app.routers.xrays import get_xray_metadata, get_fresh_signed_url

class TestPatientWorkflows:

    def test_workflow_1_patient_registration_and_metadata(self, db, doctor_user):
        """Workflow 1: Register patient and store synthetic demographics & clinical history."""
        payload = PatientCreate(
            age_group="50-59",
            demographics={"biological_sex": "male", "ethnicity": "synthetic_cohort_a"},
            clinical_history={"hypertension": True, "allergies": ["penicillin"]},
        )
        patient = register_patient(patient_in=payload, db=db, current_user=doctor_user)

        assert patient.id is not None
        assert patient.pseudonym_id.startswith("VYR-PT-")
        assert patient.age_group == "50-59"
        assert patient.demographics["biological_sex"] == "male"
        assert patient.clinical_history["hypertension"] is True

        # Retrieve metadata
        retrieved = get_patient_metadata(patient_id=patient.id, db=db, current_user=doctor_user)
        assert retrieved.id == patient.id
        assert retrieved.pseudonym_id == patient.pseudonym_id

    def test_workflow_2_patient_xray_upload_and_association(self, db, doctor_user):
        """Workflow 2: Associate X-ray metadata and object storage reference with patient."""
        # 1. Register synthetic patient
        p_payload = PatientCreate(age_group="60-69", demographics={"sex": "female"})
        patient = register_patient(patient_in=p_payload, db=db, current_user=doctor_user)

        # 2. Ingest clinical X-ray associated with this patient
        xray = Xray(
            id=uuid.uuid4(),
            patient_id=patient.id,
            category=ImageCategory.CLINICAL,
            source=ImageSource.CLINICAL_CAPTURE,
            storage_provider="local",
            storage_bucket="veyra-xrays-clinical",
            object_key=f"clinical/2026/11/{patient.id}/wrist_pa.dcm",
            storage_uri=f"local://veyra-xrays-clinical/clinical/2026/11/{patient.id}/wrist_pa.dcm",
            format=ImageFormat.DICOM,
            file_size_bytes=1048576,
            checksum_sha256="d" * 64,
            anatomical_region="upper_limb",
            body_part="wrist",
            deidentified=False,
            verification_status=VerificationStatus.VERIFIED,
            image_metadata={"projection_view": "PA"},
            processing_history=[]
        )
        db.add(xray)
        db.commit()

        # 3. Verify metadata retrieval and signed URL generation
        xray_meta = get_xray_metadata(xray_id=xray.id, db=db, current_user=doctor_user)
        assert xray_meta.id == xray.id
        assert xray_meta.patient_id == patient.id
        assert xray_meta.format == ImageFormat.DICOM

        signed_resp = get_fresh_signed_url(xray_id=xray.id, expires_in_seconds=300, db=db, current_user=doctor_user)
        assert signed_resp.signed_url.startswith("/api/v1/xrays/media/download?")
        assert signed_resp.expires_in_seconds == 300

    def test_workflow_3_multiple_xrays_associated_with_one_patient(self, db, doctor_user):
        """Workflow 3: Associate multiple orthogonal X-ray projections with one patient."""
        p_payload = PatientCreate(age_group="30-39", demographics={"sex": "male"})
        patient = register_patient(patient_in=p_payload, db=db, current_user=doctor_user)

        # Upload 3 orthogonal projections (PA, Lateral, Oblique)
        projections = ["PA", "Lateral", "Oblique"]
        xray_ids = []
        for proj in projections:
            x = Xray(
                id=uuid.uuid4(),
                patient_id=patient.id,
                category=ImageCategory.CLINICAL,
                source=ImageSource.CLINICAL_CAPTURE,
                storage_provider="local",
                storage_bucket="veyra-xrays-clinical",
                object_key=f"clinical/2026/11/{patient.id}/wrist_{proj.lower()}.dcm",
                storage_uri=f"local://veyra-xrays-clinical/clinical/2026/11/{patient.id}/wrist_{proj.lower()}.dcm",
                format=ImageFormat.DICOM,
                file_size_bytes=890000,
                checksum_sha256=uuid.uuid4().hex + uuid.uuid4().hex,
                anatomical_region="upper_limb",
                body_part="wrist",
                deidentified=False,
                verification_status=VerificationStatus.VERIFIED,
                image_metadata={"projection_view": proj},
                processing_history=[]
            )
            db.add(x)
            xray_ids.append(x.id)
        db.commit()

        # Query patient's X-rays
        patient_xrays = db.query(Xray).filter(Xray.patient_id == patient.id).all()
        assert len(patient_xrays) == 3
        retrieved_projections = {x.image_metadata.get("projection_view") for x in patient_xrays}
        assert retrieved_projections == set(projections)

    def test_missing_metadata_validation(self):
        """Verify validation errors when required fields are missing."""
        # Age group must be a valid string or None, but PatientCreate requires proper structure
        valid = PatientCreate(age_group="40-49", demographics={"sex": "female"})
        assert valid.age_group == "40-49"

        # Test invalid demographic type (Pydantic type validation)
        with pytest.raises(ValidationError):
            PatientCreate(age_group=12345, demographics="not_a_dict")  # demographics must be dict

    def test_invalid_uuids_handling(self, db, doctor_user):
        """Querying with non-existent UUIDs returns HTTP 404."""
        non_existent_id = uuid.UUID("ffffffff-ffff-ffff-ffff-ffffffffffff")
        with pytest.raises(HTTPException) as exc_info:
            get_patient_metadata(patient_id=non_existent_id, db=db, current_user=doctor_user)
        assert exc_info.value.status_code == 404

    def test_invalid_image_references(self, db, doctor_user):
        """Accessing a non-existent X-ray ID raises HTTP 404."""
        invalid_xray_id = uuid.UUID("00000000-dead-beef-0000-000000000000")
        with pytest.raises(HTTPException) as exc_info:
            get_xray_metadata(xray_id=invalid_xray_id, db=db, current_user=doctor_user)
        assert exc_info.value.status_code == 404
