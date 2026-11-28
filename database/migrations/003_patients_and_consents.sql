-- ============================================================
-- Veyra · 003_patients_and_consents.sql
-- Patient profiles and granular consent tracking
-- ============================================================
-- Depends on: 002_users_and_roles.sql (users)
-- ============================================================

BEGIN;

-- ============================================================
-- patients
-- ============================================================
-- Separated from the users table to enforce a privacy boundary.
-- The pseudonym_id is the ONLY patient-facing identifier
-- exposed in analytical and research queries. The user_id link
-- is access-controlled through RLS.

CREATE TABLE patients (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id             UUID            UNIQUE REFERENCES users(id) ON DELETE SET NULL,
    pseudonym_id        VARCHAR(100)    NOT NULL,
    age_group           VARCHAR(20),
    demographics        JSONB,
    clinical_history    JSONB,
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ     NOT NULL DEFAULT now(),

    CONSTRAINT uq_patients_pseudonym UNIQUE (pseudonym_id)
);

COMMENT ON TABLE  patients                      IS 'Pseudonymised patient profiles, decoupled from user identity for privacy.';
COMMENT ON COLUMN patients.user_id              IS 'NULL for externally-sourced patients (e.g. imported research datasets).';
COMMENT ON COLUMN patients.pseudonym_id         IS 'System-generated pseudonym (e.g. VYR-PAT-00001). Sole identifier in analytical queries.';
COMMENT ON COLUMN patients.age_group            IS 'Coarsened age bracket (e.g. 18-25, 65+) to reduce re-identification risk.';
COMMENT ON COLUMN patients.demographics         IS 'Sex, ethnicity, relevant factors. Only populated when data_storage consent is active.';
COMMENT ON COLUMN patients.clinical_history     IS 'Prior conditions, surgeries, medications. Only populated when data_storage consent is active.';

CREATE TRIGGER trg_patients_updated_at
    BEFORE UPDATE ON patients
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ============================================================
-- consent_records
-- ============================================================
-- Granular, versioned consent tracking. Each consent type
-- (data storage, AI analysis, research use, data sharing,
-- educational use) gets its own row so consent can be granted
-- and withdrawn independently.
--
-- Rows are NEVER deleted — when consent is revoked, withdrawn_at
-- is set, and the row is retained for the audit trail.

CREATE TABLE consent_records (
    id                      UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id              UUID            NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    consent_type            consent_type    NOT NULL,
    consent_given           BOOLEAN         NOT NULL,
    consent_date            TIMESTAMPTZ     NOT NULL,
    expiry_date             TIMESTAMPTZ,
    document_storage_ref    VARCHAR(500),
    withdrawn_at            TIMESTAMPTZ,
    created_at              TIMESTAMPTZ     NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ     NOT NULL DEFAULT now()
);

COMMENT ON TABLE  consent_records                           IS 'Per-type consent records with withdrawal tracking. Retained for audit even after revocation.';
COMMENT ON COLUMN consent_records.consent_type              IS 'Which category of consent: data_storage, ai_analysis, research_use, data_sharing, educational_use.';
COMMENT ON COLUMN consent_records.consent_given             IS 'true = consent granted, false = consent explicitly denied.';
COMMENT ON COLUMN consent_records.expiry_date               IS 'NULL means consent does not expire.';
COMMENT ON COLUMN consent_records.document_storage_ref      IS 'URI to the signed consent document in private object storage.';
COMMENT ON COLUMN consent_records.withdrawn_at              IS 'Non-null means consent was revoked. The row is kept for the audit trail.';

CREATE TRIGGER trg_consent_records_updated_at
    BEFORE UPDATE ON consent_records
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

COMMIT;
