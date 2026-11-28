-- ============================================================
-- Veyra · 015_academy_case_studies.sql
-- Veyra Academy: AI-Generated Orthopaedic Case Studies System
--
-- Features:
--   1. Structured educational sections (description, radiographic observations,
--      clinical context, anatomy, treatment education, complications, recovery).
--   2. Strict separation of AI-generated content from expert-reviewed content.
--   3. Many-to-many relationships for associated X-rays and supporting research papers.
--   4. Full revision history tracking every modification, review, and publication.
--   5. Mandatory educational disclaimer to prevent treating case studies as diagnoses.
--   6. Multi-attribute search indexes (anatomy, fracture type, publication status).
-- ============================================================

BEGIN;

-- 1. Enhance ai_case_studies table
ALTER TABLE ai_case_studies
    ADD COLUMN IF NOT EXISTS title VARCHAR(255),
    ADD COLUMN IF NOT EXISTS body_part VARCHAR(100),
    ADD COLUMN IF NOT EXISTS is_fracture_positive BOOLEAN NOT NULL DEFAULT true,
    ADD COLUMN IF NOT EXISTS model_name VARCHAR(100) NOT NULL DEFAULT 'veyra-ortho-vision-llm',
    ADD COLUMN IF NOT EXISTS model_version VARCHAR(50) NOT NULL DEFAULT '2.1.0',
    ADD COLUMN IF NOT EXISTS analysis_id UUID,
    ADD COLUMN IF NOT EXISTS generated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- AI Generated Content (Preserved in original form)
    ADD COLUMN IF NOT EXISTS ai_anatomical_explanation TEXT,
    ADD COLUMN IF NOT EXISTS ai_possible_complications JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS ai_rehabilitation_info TEXT,
    -- Expert Reviewed Content (Stored separately)
    ADD COLUMN IF NOT EXISTS is_expert_reviewed BOOLEAN NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS reviewed_case_description TEXT,
    ADD COLUMN IF NOT EXISTS reviewed_radiographic_observations JSONB,
    ADD COLUMN IF NOT EXISTS reviewed_anatomical_explanation TEXT,
    ADD COLUMN IF NOT EXISTS reviewed_treatment_education TEXT,
    ADD COLUMN IF NOT EXISTS reviewed_possible_complications JSONB,
    ADD COLUMN IF NOT EXISTS reviewed_rehabilitation_info TEXT,
    ADD COLUMN IF NOT EXISTS reviewer_comments TEXT,
    ADD COLUMN IF NOT EXISTS reviewer_corrections_summary TEXT,
    ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS published_at TIMESTAMPTZ,
    -- Mandatory Non-Prescriptive Educational Disclaimer
    ADD COLUMN IF NOT EXISTS disclaimer TEXT NOT NULL DEFAULT 'Educational Disclaimer: This orthopaedic case study is AI-synthesized and specialist-curated for medical student education and clinical research in Veyra Academy. It does not constitute a confirmed personal patient diagnosis or personalized treatment plan.';

COMMENT ON TABLE  ai_case_studies IS 'Veyra Academy educational case studies. Strict separation of AI-generated drafts and expert-reviewed content.';
COMMENT ON COLUMN ai_case_studies.is_expert_reviewed IS 'Flag indicating whether a qualified doctor/radiologist has vetted and refined the case study.';
COMMENT ON COLUMN ai_case_studies.disclaimer IS 'Non-diagnostic disclaimer presented across all Academy student and researcher views.';

-- 2. Enhance Junction Tables
ALTER TABLE case_study_xrays
    ADD COLUMN IF NOT EXISTS is_primary_view BOOLEAN NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS view_label VARCHAR(100) DEFAULT 'Standard Radiograph';

ALTER TABLE case_study_papers
    ADD COLUMN IF NOT EXISTS relevance_notes VARCHAR(500);

-- 3. Case Study Revision History Table
CREATE TABLE IF NOT EXISTS case_study_revisions (
    id                      UUID                PRIMARY KEY DEFAULT gen_random_uuid(),
    case_study_id           UUID                NOT NULL REFERENCES ai_case_studies(id) ON DELETE CASCADE,
    revision_number         INT                 NOT NULL,
    modified_by             UUID                REFERENCES users(id) ON DELETE SET NULL,
    change_summary          TEXT                NOT NULL,
    snapshot_content        JSONB               NOT NULL,
    review_status           review_status       NOT NULL,
    publication_status      publication_status  NOT NULL,
    created_at              TIMESTAMPTZ         NOT NULL DEFAULT now()
);

COMMENT ON TABLE  case_study_revisions IS 'Chronological audit trail of all revisions, clinical edits, and status transitions for case studies.';

-- 4. Search and Academy Performance Indexes
CREATE INDEX IF NOT EXISTS idx_ai_case_studies_anatomy_fracture
    ON ai_case_studies (anatomical_region, suspected_fracture_type);

CREATE INDEX IF NOT EXISTS idx_ai_case_studies_academy_published
    ON ai_case_studies (publication_status, review_status);

CREATE INDEX IF NOT EXISTS idx_ai_case_studies_model
    ON ai_case_studies (model_name, model_version);

CREATE INDEX IF NOT EXISTS idx_case_study_revisions_history
    ON case_study_revisions (case_study_id, revision_number);

COMMIT;

