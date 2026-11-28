-- ============================================================
-- Veyra · 004_xray_repository.sql
-- X-ray image metadata repository
-- ============================================================
-- Depends on: 003_patients_and_consents.sql (patients)
--
-- Binary X-ray data is NEVER stored in PostgreSQL.
-- This table holds metadata, object storage references (provider,
-- bucket, object_key), file characteristics, checksums, and
-- processing history.
-- ============================================================

BEGIN;

CREATE TABLE xrays (
    id                      UUID                PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id              UUID                REFERENCES patients(id) ON DELETE SET NULL,
    storage_provider        VARCHAR(50)         NOT NULL DEFAULT 's3',
    storage_bucket          VARCHAR(255)        NOT NULL,
    object_key              VARCHAR(1000)       NOT NULL,
    storage_uri             VARCHAR(1000)       NOT NULL,
    format                  image_format        NOT NULL,
    file_size_bytes         BIGINT              NOT NULL DEFAULT 0,
    checksum_sha256         VARCHAR(64)         NOT NULL,
    anatomical_region       VARCHAR(100)        NOT NULL,
    body_part               VARCHAR(100)        NOT NULL,
    upload_date             TIMESTAMPTZ         NOT NULL DEFAULT now(),
    source                  image_source        NOT NULL,
    category                image_category      NOT NULL,
    deidentified            BOOLEAN             NOT NULL DEFAULT false,
    verification_status     verification_status NOT NULL DEFAULT 'pending',
    image_metadata          JSONB               NOT NULL DEFAULT '{}'::jsonb,
    processing_history     JSONB               NOT NULL DEFAULT '[]'::jsonb,
    created_at              TIMESTAMPTZ         NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ         NOT NULL DEFAULT now(),

    CONSTRAINT uq_xrays_object_key UNIQUE (storage_bucket, object_key)
);

COMMENT ON TABLE  xrays                     IS 'X-ray image metadata. Binary files live in private object storage; only references and metadata are stored here.';
COMMENT ON COLUMN xrays.patient_id          IS 'NULL for research, educational or reference images not linked to a specific patient.';
COMMENT ON COLUMN xrays.storage_provider    IS 'Object storage service provider: s3, gcs, minio, azure_blob.';
COMMENT ON COLUMN xrays.storage_bucket      IS 'Private bucket name containing the image file.';
COMMENT ON COLUMN xrays.object_key          IS 'Unique key/path of the object within the private bucket.';
COMMENT ON COLUMN xrays.storage_uri         IS 'Canonical storage URI (e.g. s3://veyra-xrays-clinical/2026/11/wrist_01.dcm).';
COMMENT ON COLUMN xrays.format              IS 'Image file format: dicom, png, jpeg, tiff.';
COMMENT ON COLUMN xrays.file_size_bytes     IS 'Exact binary size in bytes for integrity and quota checks.';
COMMENT ON COLUMN xrays.checksum_sha256     IS 'SHA-256 cryptographic digest of the binary payload for integrity verification.';
COMMENT ON COLUMN xrays.anatomical_region   IS 'High-level anatomy: upper_extremity, lower_extremity, spine, pelvis, thorax, etc.';
COMMENT ON COLUMN xrays.body_part           IS 'Specific structure: wrist, femur, cervical_spine, etc.';
COMMENT ON COLUMN xrays.source              IS 'How the image entered the system: patient_upload, clinical_capture, research_dataset, external_import.';
COMMENT ON COLUMN xrays.category            IS 'Usage classification: clinical, research, educational, reference.';
COMMENT ON COLUMN xrays.deidentified        IS 'true only after verified DICOM de-identification has stripped all PHI.';
COMMENT ON COLUMN xrays.verification_status IS 'Quality/identity verification workflow state: pending → verified | rejected.';
COMMENT ON COLUMN xrays.image_metadata      IS 'Technical image attributes: resolution, dimensions, DICOM header tags, bit depth, exposure values.';
COMMENT ON COLUMN xrays.processing_history  IS 'Chronological log of pipeline operations: uploads, validation, de-identification, AI inference.';

CREATE TRIGGER trg_xrays_updated_at
    BEFORE UPDATE ON xrays
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

COMMIT;
