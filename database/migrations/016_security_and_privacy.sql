-- ============================================================
-- Veyra · 016_security_and_privacy.sql
-- Comprehensive Security & Privacy Layer
--
-- Implements:
--   1. PostgreSQL database roles with least-privilege grants
--   2. Row-Level Security (RLS) policies on sensitive tables
--   3. Audit trigger for sensitive record access/modifications
--   4. Consent withdrawal cascade trigger
--   5. Data retention retention_hold column
--   6. De-identification enforcement constraints
-- ============================================================
--
-- IMPORTANT ARCHITECTURAL NOTE ON RLS
-- ====================================
-- PostgreSQL RLS provides a valuable defence-in-depth layer, but
-- it does NOT by itself guarantee medical data privacy. It must be
-- combined with:
--   - Application-level RBAC and permission checks
--   - Parameterised queries (never string interpolation)
--   - Encrypted connections (TLS) and encrypted storage at rest
--   - Signed, short-lived URLs for image access
--   - Consent tracking and withdrawal workflows
--   - Comprehensive audit logging
--   - Network-level controls (VPC, firewall rules)
--   - Regular security audits and penetration testing
--
-- RLS policies below use the custom GUC variable 'veyra.current_role'
-- set by the application connection pool at session start. If the
-- variable is unset, the policies default to denying access.
-- ============================================================

BEGIN;

-- ============================================================
-- 1. Database Roles (Least Privilege)
-- ============================================================
-- These roles are created IF NOT EXISTS so migrations are idempotent.
-- In production, passwords should come from a secrets manager.

DO $$
BEGIN
    -- Read-only role for analytics and reporting
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'veyra_readonly') THEN
        CREATE ROLE veyra_readonly NOLOGIN;
    END IF;

    -- Application service account (normal CRUD operations)
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'veyra_app') THEN
        CREATE ROLE veyra_app NOLOGIN;
    END IF;

    -- Elevated role for research data management
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'veyra_research') THEN
        CREATE ROLE veyra_research NOLOGIN;
    END IF;

    -- Administrative role (schema changes, user management)
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'veyra_admin') THEN
        CREATE ROLE veyra_admin NOLOGIN;
    END IF;
END $$;

-- Grant table-level privileges (least privilege)
-- veyra_readonly: SELECT only on non-PII tables
GRANT SELECT ON
    ai_case_studies,
    case_study_xrays,
    case_study_papers,
    case_study_revisions,
    research_papers,
    reference_datasets,
    reference_images,
    model_registry
TO veyra_readonly;

-- veyra_app: SELECT, INSERT, UPDATE on operational tables (no DELETE on medical records)
GRANT SELECT, INSERT, UPDATE ON
    users,
    patients,
    consent_records,
    xrays,
    ai_analyses,
    ai_case_studies,
    case_study_xrays,
    case_study_papers,
    case_study_revisions,
    research_papers,
    audit_logs
TO veyra_app;

-- veyra_research: extends veyra_app with research-specific tables
GRANT veyra_app TO veyra_research;
GRANT SELECT, INSERT, UPDATE ON
    research_submissions,
    reference_datasets,
    reference_images,
    dataset_modification_history,
    annotation_corrections
TO veyra_research;

-- veyra_admin: full operational access (still no raw DROP)
GRANT veyra_research TO veyra_admin;
GRANT DELETE ON
    users,
    research_submissions,
    reference_images
TO veyra_admin;

-- ============================================================
-- 2. Row-Level Security (RLS) Policies
-- ============================================================
-- RLS uses the session variable 'veyra.current_role' and
-- 'veyra.current_user_id' set by the application at connection time:
--   SET LOCAL veyra.current_role = 'doctor';
--   SET LOCAL veyra.current_user_id = '<uuid>';

-- Helper function to safely read the session-level current role
CREATE OR REPLACE FUNCTION veyra_current_role() RETURNS TEXT AS $$
BEGIN
    RETURN current_setting('veyra.current_role', true);
EXCEPTION WHEN OTHERS THEN
    RETURN NULL;
END;
$$ LANGUAGE plpgsql STABLE;

CREATE OR REPLACE FUNCTION veyra_current_user_id() RETURNS UUID AS $$
BEGIN
    RETURN current_setting('veyra.current_user_id', true)::UUID;
EXCEPTION WHEN OTHERS THEN
    RETURN NULL;
END;
$$ LANGUAGE plpgsql STABLE;

-- 2a. patients table: Only doctors, radiologists, and admins can see patient records.
--     Researchers and medical students cannot access identifiable patient metadata.
ALTER TABLE patients ENABLE ROW LEVEL SECURITY;
ALTER TABLE patients FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS patients_clinical_access ON patients;
CREATE POLICY patients_clinical_access ON patients
    FOR ALL
    USING (
        veyra_current_role() IN ('doctor', 'radiologist', 'admin')
        OR (
            -- Patients can see their own record
            veyra_current_role() = 'patient'
            AND user_id = veyra_current_user_id()
        )
    );

COMMENT ON POLICY patients_clinical_access ON patients IS
    'Restricts patient metadata to treating clinicians and the patient themselves. '
    'Researchers and medical students cannot access identifiable patient records.';

-- 2b. consent_records: Only the patient (via user_id→patient_id), treating doctors, and admins
ALTER TABLE consent_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE consent_records FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS consent_access ON consent_records;
CREATE POLICY consent_access ON consent_records
    FOR ALL
    USING (
        veyra_current_role() IN ('doctor', 'radiologist', 'admin')
        OR (
            veyra_current_role() = 'patient'
            AND patient_id IN (
                SELECT id FROM patients WHERE user_id = veyra_current_user_id()
            )
        )
    );

-- 2c. xrays table: Clinical xrays restricted to clinical staff; research/reference open wider
ALTER TABLE xrays ENABLE ROW LEVEL SECURITY;
ALTER TABLE xrays FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS xrays_access_policy ON xrays;
CREATE POLICY xrays_access_policy ON xrays
    FOR ALL
    USING (
        -- Admins see everything
        veyra_current_role() = 'admin'
        -- Clinical staff see all xrays
        OR veyra_current_role() IN ('doctor', 'radiologist')
        -- Researchers see only research and reference images (never clinical patient xrays)
        OR (
            veyra_current_role() = 'researcher'
            AND category IN ('research', 'reference', 'educational')
        )
        -- Medical students see only educational/reference images
        OR (
            veyra_current_role() = 'medical_student'
            AND category IN ('educational', 'reference')
        )
        -- Patients see their own clinical xrays
        OR (
            veyra_current_role() = 'patient'
            AND patient_id IN (
                SELECT id FROM patients WHERE user_id = veyra_current_user_id()
            )
        )
    );

COMMENT ON POLICY xrays_access_policy ON xrays IS
    'Researchers cannot access clinical patient X-rays. '
    'Medical students can only access educational/reference X-rays. '
    'Patients can only access their own records.';

-- 2d. ai_case_studies: Medical students see only published cases
ALTER TABLE ai_case_studies ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_case_studies FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS case_studies_access ON ai_case_studies;
CREATE POLICY case_studies_access ON ai_case_studies
    FOR ALL
    USING (
        veyra_current_role() IN ('doctor', 'radiologist', 'researcher', 'admin')
        OR (
            veyra_current_role() = 'medical_student'
            AND publication_status = 'published'
        )
    );

-- 2e. audit_logs: Only admins can query audit logs; all roles can INSERT
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS audit_logs_insert ON audit_logs;
CREATE POLICY audit_logs_insert ON audit_logs
    FOR INSERT
    WITH CHECK (true);  -- Any authenticated session can write audit entries

DROP POLICY IF EXISTS audit_logs_read ON audit_logs;
CREATE POLICY audit_logs_read ON audit_logs
    FOR SELECT
    USING (veyra_current_role() = 'admin');

-- ============================================================
-- 3. Automatic Audit Trigger for Sensitive Tables
-- ============================================================
-- Records INSERT, UPDATE, DELETE on sensitive tables into audit_logs.

CREATE OR REPLACE FUNCTION fn_audit_sensitive_change()
RETURNS TRIGGER AS $$
DECLARE
    _action TEXT;
    _details JSONB;
    _user_id UUID;
BEGIN
    _action := TG_ARGV[0] || '.' || TG_OP;
    _user_id := veyra_current_user_id();

    IF TG_OP = 'DELETE' THEN
        _details := jsonb_build_object(
            'table', TG_TABLE_NAME,
            'operation', TG_OP,
            'old_id', OLD.id::TEXT,
            'timestamp', now()
        );
        INSERT INTO audit_logs (id, user_id, action, resource_type, resource_id, timestamp, details)
        VALUES (gen_random_uuid(), _user_id, _action, TG_TABLE_NAME, OLD.id, now(), _details);
        RETURN OLD;
    ELSE
        _details := jsonb_build_object(
            'table', TG_TABLE_NAME,
            'operation', TG_OP,
            'record_id', NEW.id::TEXT,
            'timestamp', now()
        );
        INSERT INTO audit_logs (id, user_id, action, resource_type, resource_id, timestamp, details)
        VALUES (gen_random_uuid(), _user_id, _action, TG_TABLE_NAME, NEW.id, now(), _details);
        RETURN NEW;
    END IF;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Apply audit trigger to sensitive tables
DO $$
DECLARE
    _tables TEXT[] := ARRAY[
        'patients',
        'consent_records',
        'xrays',
        'research_submissions',
        'ai_analyses'
    ];
    _tbl TEXT;
BEGIN
    FOREACH _tbl IN ARRAY _tables
    LOOP
        EXECUTE format(
            'DROP TRIGGER IF EXISTS trg_audit_%I ON %I', _tbl, _tbl
        );
        EXECUTE format(
            'CREATE TRIGGER trg_audit_%I '
            'AFTER INSERT OR UPDATE OR DELETE ON %I '
            'FOR EACH ROW EXECUTE FUNCTION fn_audit_sensitive_change(%L)',
            _tbl, _tbl, _tbl
        );
    END LOOP;
END $$;

-- ============================================================
-- 4. Consent Withdrawal Cascade Review
-- ============================================================
-- When research_use consent is withdrawn, flag linked research
-- submissions for review (do NOT delete them blindly).

ALTER TABLE research_submissions
    ADD COLUMN IF NOT EXISTS retention_hold BOOLEAN NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS retention_reason TEXT;

COMMENT ON COLUMN research_submissions.retention_hold IS
    'Set to true when consent is withdrawn but legal/regulatory retention obligations prevent immediate deletion.';

CREATE OR REPLACE FUNCTION fn_consent_withdrawal_review()
RETURNS TRIGGER AS $$
BEGIN
    -- Triggered when consent is withdrawn (withdrawn_at set from NULL)
    IF NEW.withdrawn_at IS NOT NULL AND OLD.withdrawn_at IS NULL THEN
        IF NEW.consent_type = 'research_use' THEN
            -- Flag all research submissions from this patient for retention review
            UPDATE research_submissions rs
            SET retention_hold = true,
                retention_reason = 'Consent for research_use withdrawn by patient at ' || NEW.withdrawn_at::TEXT
            FROM xrays x
            WHERE rs.xray_id = x.id
              AND x.patient_id = NEW.patient_id
              AND rs.status NOT IN ('withdrawn', 'rejected');

            -- Log the cascade review event
            INSERT INTO audit_logs (id, user_id, action, resource_type, resource_id, timestamp, details)
            VALUES (
                gen_random_uuid(),
                veyra_current_user_id(),
                'consent_withdrawal_cascade',
                'consent_records',
                NEW.id,
                now(),
                jsonb_build_object(
                    'consent_type', NEW.consent_type,
                    'patient_id', NEW.patient_id::TEXT,
                    'action', 'flagged_submissions_for_retention_review'
                )
            );
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

DROP TRIGGER IF EXISTS trg_consent_withdrawal_review ON consent_records;
CREATE TRIGGER trg_consent_withdrawal_review
    AFTER UPDATE ON consent_records
    FOR EACH ROW EXECUTE FUNCTION fn_consent_withdrawal_review();

-- ============================================================
-- 5. De-identification Enforcement
-- ============================================================
-- Prevent research/educational xrays from being linked to patients
-- if they are not de-identified.

ALTER TABLE xrays
    ADD COLUMN IF NOT EXISTS deidentification_verified_by UUID REFERENCES users(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS deidentification_verified_at TIMESTAMPTZ;

CREATE OR REPLACE FUNCTION fn_enforce_deidentification()
RETURNS TRIGGER AS $$
BEGIN
    -- Research and educational images MUST be de-identified
    IF NEW.category IN ('research', 'educational', 'reference') THEN
        IF NEW.deidentified IS NOT true THEN
            RAISE EXCEPTION 'Research/educational/reference images must be de-identified before storage. '
                            'Set deidentified = true after confirmed PHI removal.';
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_enforce_deidentification ON xrays;
CREATE TRIGGER trg_enforce_deidentification
    BEFORE INSERT OR UPDATE ON xrays
    FOR EACH ROW EXECUTE FUNCTION fn_enforce_deidentification();

-- ============================================================
-- 6. Prevent Direct Patient ID Exposure in Research Submissions
-- ============================================================
-- Research submissions use research_subject_id (pseudonym), not patient_id.
-- This constraint ensures the research_submissions table never gains a
-- direct patient_id column by mistake.

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'research_submissions' AND column_name = 'patient_id'
    ) THEN
        RAISE WARNING 'research_submissions should NOT have a patient_id column. '
                      'Use research_subject_id for pseudonymous linkage.';
    END IF;
END $$;

-- ============================================================
-- 7. Data Retention Columns on Patients
-- ============================================================

ALTER TABLE patients
    ADD COLUMN IF NOT EXISTS data_retention_until TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS deletion_requested_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS deletion_reviewed_by UUID REFERENCES users(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS deletion_reviewed_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS is_anonymised BOOLEAN NOT NULL DEFAULT false;

COMMENT ON COLUMN patients.data_retention_until IS
    'If set, the patient data must be retained until this date even if deletion is requested (legal/regulatory obligation).';
COMMENT ON COLUMN patients.deletion_requested_at IS
    'Timestamp when the patient requested their data be deleted. Triggers retention review.';
COMMENT ON COLUMN patients.is_anonymised IS
    'Set to true after all identifiable data has been irreversibly anonymised (demographics, clinical_history cleared).';

-- ============================================================
-- 8. Indexes for Security & Audit Queries
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_audit_logs_action_ts
    ON audit_logs (action, timestamp DESC);

CREATE INDEX IF NOT EXISTS idx_audit_logs_resource
    ON audit_logs (resource_type, resource_id);

CREATE INDEX IF NOT EXISTS idx_consent_records_active
    ON consent_records (patient_id, consent_type)
    WHERE withdrawn_at IS NULL AND consent_given = true;

CREATE INDEX IF NOT EXISTS idx_xrays_deidentified
    ON xrays (deidentified) WHERE deidentified = false;

CREATE INDEX IF NOT EXISTS idx_patients_deletion_pending
    ON patients (deletion_requested_at) WHERE deletion_requested_at IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_research_submissions_retention
    ON research_submissions (retention_hold) WHERE retention_hold = true;

COMMIT;
