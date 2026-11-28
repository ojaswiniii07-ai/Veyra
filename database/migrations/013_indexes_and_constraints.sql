-- ============================================================
-- Veyra · 013_indexes_and_constraints.sql
-- Performance indexes, table grants, and Row-Level Security
-- ============================================================
-- Depends on: ALL preceding migrations (001–012).
--
-- Indexes on PRIMARY KEY and UNIQUE columns are created
-- automatically by PostgreSQL and are NOT repeated here.
--
-- This file also enables Row-Level Security (RLS) and defines
-- the access policies that enforce role-based data isolation.
-- ============================================================

BEGIN;

-- ############################################################
--  PART 1 · PERFORMANCE INDEXES
-- ############################################################

-- ============================================================
-- users
-- ============================================================
CREATE INDEX idx_users_role
    ON users (role);

CREATE INDEX idx_users_status
    ON users (status);

-- ============================================================
-- patients
-- ============================================================
-- (pseudonym_id and user_id are already covered by UNIQUE)

-- ============================================================
-- consent_records
-- ============================================================
-- "Does this patient have active consent of type X?"
CREATE INDEX idx_consent_records_patient_type
    ON consent_records (patient_id, consent_type);

-- Partial index: only rows where consent has NOT been withdrawn
CREATE INDEX idx_consent_records_active
    ON consent_records (patient_id)
    WHERE withdrawn_at IS NULL;

-- ============================================================
-- xrays
-- ============================================================
CREATE INDEX idx_xrays_patient
    ON xrays (patient_id);

CREATE INDEX idx_xrays_anatomy
    ON xrays (anatomical_region, body_part);

CREATE INDEX idx_xrays_category
    ON xrays (category);

CREATE INDEX idx_xrays_source
    ON xrays (source);

CREATE INDEX idx_xrays_checksum
    ON xrays (checksum_sha256);

CREATE INDEX idx_xrays_upload_date
    ON xrays (upload_date);

CREATE INDEX idx_xrays_verification
    ON xrays (verification_status);

CREATE INDEX idx_xrays_deidentified
    ON xrays (deidentified);

-- GIN index for querying image technical metadata (DICOM tags, dimensions)
CREATE INDEX idx_xrays_image_metadata
    ON xrays USING GIN (image_metadata);

-- ============================================================
-- reference_images
-- ============================================================
CREATE INDEX idx_reference_images_dataset_split
    ON reference_images (dataset_id, dataset_split);

CREATE INDEX idx_reference_images_anatomy
    ON reference_images (anatomical_region);

CREATE INDEX idx_reference_images_fracture
    ON reference_images (fracture_classification);

-- ============================================================
-- research_submissions
-- ============================================================
CREATE INDEX idx_research_submissions_contributor
    ON research_submissions (contributor_id);

CREATE INDEX idx_research_submissions_xray
    ON research_submissions (xray_id);

-- Composite: pipeline queue queries filtering by both statuses
CREATE INDEX idx_research_submissions_pipeline
    ON research_submissions (review_status, approval_status);

-- ============================================================
-- ai_analyses
-- ============================================================
CREATE INDEX idx_ai_analyses_xray
    ON ai_analyses (xray_id);

CREATE INDEX idx_ai_analyses_model
    ON ai_analyses (model_id);

CREATE INDEX idx_ai_analyses_status
    ON ai_analyses (status);

CREATE INDEX idx_ai_analyses_fracture_class
    ON ai_analyses (predicted_fracture_class);

CREATE INDEX idx_ai_analyses_analysed_at
    ON ai_analyses (analysed_at);

-- ============================================================
-- ai_case_studies
-- ============================================================
CREATE INDEX idx_ai_case_studies_review_status
    ON ai_case_studies (review_status);

CREATE INDEX idx_ai_case_studies_publication
    ON ai_case_studies (publication_status);

CREATE INDEX idx_ai_case_studies_anatomy
    ON ai_case_studies (anatomical_region);

CREATE INDEX idx_ai_case_studies_reviewer
    ON ai_case_studies (reviewer_id);

-- ============================================================
-- case_study_xrays  (reverse lookup)
-- ============================================================
-- PK already covers (case_study_id, xray_id).
-- This index supports "find all case studies for a given X-ray".
CREATE INDEX idx_case_study_xrays_xray
    ON case_study_xrays (xray_id);

-- ============================================================
-- research_papers
-- ============================================================
CREATE INDEX idx_research_papers_year
    ON research_papers (publication_year);

-- GIN index on authors TEXT[] for containment queries:
--   WHERE authors @> ARRAY['Smith J']
CREATE INDEX idx_research_papers_authors
    ON research_papers USING GIN (authors);

-- ============================================================
-- case_study_papers  (reverse lookup)
-- ============================================================
CREATE INDEX idx_case_study_papers_paper
    ON case_study_papers (paper_id);

-- ============================================================
-- expert_reviews
-- ============================================================
CREATE INDEX idx_expert_reviews_reviewer
    ON expert_reviews (reviewer_id);

CREATE INDEX idx_expert_reviews_analysis
    ON expert_reviews (analysis_id);

CREATE INDEX idx_expert_reviews_case_study
    ON expert_reviews (case_study_id);

CREATE INDEX idx_expert_reviews_date
    ON expert_reviews (review_date);

-- ============================================================
-- ml_models
-- ============================================================
CREATE INDEX idx_ml_models_deployment
    ON ml_models (deployment_status);

-- ============================================================
-- audit_logs
-- ============================================================
CREATE INDEX idx_audit_logs_user
    ON audit_logs (user_id);

CREATE INDEX idx_audit_logs_timestamp
    ON audit_logs ("timestamp");

CREATE INDEX idx_audit_logs_action
    ON audit_logs (action);

CREATE INDEX idx_audit_logs_resource
    ON audit_logs (resource_type, resource_id);


-- ############################################################
--  PART 2 · TABLE GRANTS
-- ############################################################

-- veyra_app: standard DML on most tables
GRANT SELECT, INSERT, UPDATE ON
    users, patients, consent_records, xrays,
    ai_analyses, ai_case_studies, case_study_xrays, case_study_papers,
    research_papers, research_submissions, expert_reviews,
    ml_models, reference_datasets, reference_images
TO veyra_app;

-- audit_logs: INSERT + SELECT only (append-only)
GRANT INSERT, SELECT ON audit_logs TO veyra_app;

-- veyra_analyst: SELECT only on de-identifiable tables
GRANT SELECT ON
    xrays, ai_analyses, ai_case_studies, case_study_xrays,
    research_papers, case_study_papers,
    reference_datasets, reference_images
TO veyra_analyst;

-- veyra_clinician: clinical tables + reviews
GRANT SELECT, INSERT, UPDATE ON
    patients, xrays, ai_analyses, expert_reviews,
    ai_case_studies, case_study_xrays
TO veyra_clinician;

GRANT INSERT, SELECT ON audit_logs TO veyra_clinician;

-- veyra_readonly: SELECT on everything
GRANT SELECT ON ALL TABLES IN SCHEMA public TO veyra_readonly;


-- ############################################################
--  PART 3 · ROW-LEVEL SECURITY
-- ############################################################
--
-- The application sets session variables on each connection:
--
--   SET app.current_user_id   = '<uuid>';
--   SET app.current_user_role = '<role>';
--
-- RLS policies read these via current_setting() to enforce
-- access boundaries at the database level.
-- ============================================================

-- Enable RLS on tables that contain sensitive or scoped data
ALTER TABLE patients             ENABLE ROW LEVEL SECURITY;
ALTER TABLE consent_records      ENABLE ROW LEVEL SECURITY;
ALTER TABLE xrays                ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_analyses          ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_case_studies      ENABLE ROW LEVEL SECURITY;
ALTER TABLE expert_reviews       ENABLE ROW LEVEL SECURITY;
ALTER TABLE research_submissions ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs           ENABLE ROW LEVEL SECURITY;

-- ------------------------------------------------------------
-- patients
-- Patients see only their own profile.
-- Clinicians and admins see all.
-- ------------------------------------------------------------
CREATE POLICY patients_own_record ON patients
    FOR ALL
    USING (
        user_id = current_setting('app.current_user_id', true)::uuid
        OR current_setting('app.current_user_role', true) IN ('doctor', 'radiologist', 'admin')
    );

-- ------------------------------------------------------------
-- consent_records
-- Patients see own consent records.
-- Clinicians and admins see all.
-- ------------------------------------------------------------
CREATE POLICY consent_own_record ON consent_records
    FOR ALL
    USING (
        patient_id IN (
            SELECT id FROM patients
            WHERE user_id = current_setting('app.current_user_id', true)::uuid
        )
        OR current_setting('app.current_user_role', true) IN ('doctor', 'radiologist', 'admin')
    );

-- ------------------------------------------------------------
-- xrays
-- Patients see own X-rays.
-- Clinicians and admins see all.
-- Researchers/students see only de-identified images.
-- ------------------------------------------------------------
CREATE POLICY xrays_access ON xrays
    FOR ALL
    USING (
        -- Patients: own X-rays only
        patient_id IN (
            SELECT id FROM patients
            WHERE user_id = current_setting('app.current_user_id', true)::uuid
        )
        -- Clinicians and admins: everything
        OR current_setting('app.current_user_role', true) IN ('doctor', 'radiologist', 'admin')
        -- Researchers and students: de-identified only
        OR (
            current_setting('app.current_user_role', true) IN ('researcher', 'medical_student')
            AND deidentified = true
        )
    );

-- ------------------------------------------------------------
-- ai_analyses
-- Inherits visibility from the parent X-ray.
-- Clinicians and admins see all.
-- ------------------------------------------------------------
CREATE POLICY ai_analyses_access ON ai_analyses
    FOR ALL
    USING (
        xray_id IN (SELECT id FROM xrays)  -- inherits xrays RLS filtering
        OR current_setting('app.current_user_role', true) IN ('doctor', 'radiologist', 'admin')
    );

-- ------------------------------------------------------------
-- ai_case_studies
-- Everyone can read published case studies.
-- Assigned reviewers can read and modify their assigned cases.
-- Admins see and modify everything.
-- ------------------------------------------------------------
CREATE POLICY case_studies_read ON ai_case_studies
    FOR SELECT
    USING (
        publication_status = 'published'
        OR reviewer_id = current_setting('app.current_user_id', true)::uuid
        OR current_setting('app.current_user_role', true) = 'admin'
    );

CREATE POLICY case_studies_write ON ai_case_studies
    FOR ALL
    USING (
        reviewer_id = current_setting('app.current_user_id', true)::uuid
        OR current_setting('app.current_user_role', true) = 'admin'
    )
    WITH CHECK (
        reviewer_id = current_setting('app.current_user_id', true)::uuid
        OR current_setting('app.current_user_role', true) = 'admin'
    );

-- ------------------------------------------------------------
-- expert_reviews
-- Reviewers see their own reviews.
-- Admins see all.
-- ------------------------------------------------------------
CREATE POLICY reviews_own ON expert_reviews
    FOR ALL
    USING (
        reviewer_id = current_setting('app.current_user_id', true)::uuid
        OR current_setting('app.current_user_role', true) = 'admin'
    );

-- ------------------------------------------------------------
-- research_submissions
-- Contributors see their own submissions.
-- Admins see all.
-- ------------------------------------------------------------
CREATE POLICY submissions_own ON research_submissions
    FOR ALL
    USING (
        contributor_id = current_setting('app.current_user_id', true)::uuid
        OR current_setting('app.current_user_role', true) = 'admin'
    );

-- ------------------------------------------------------------
-- audit_logs
-- Admins can read.
-- All roles can insert (append audit entries).
-- No one can update or delete.
-- ------------------------------------------------------------
CREATE POLICY audit_logs_admin_read ON audit_logs
    FOR SELECT
    USING (
        current_setting('app.current_user_role', true) = 'admin'
    );

CREATE POLICY audit_logs_insert ON audit_logs
    FOR INSERT
    WITH CHECK (true);

COMMIT;
