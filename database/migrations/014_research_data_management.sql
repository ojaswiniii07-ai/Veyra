-- ============================================================
-- Veyra · 014_research_data_management.sql
-- Medical Research Data Management System
--
-- Features:
--   1. Research submissions with de-identified subject IDs.
--   2. Explicit 5-state lifecycle: pending, under_review, approved, rejected, withdrawn.
--   3. Consent tracking and permitted data usage specifications.
--   4. Categorisation by anatomical region, body part, and normal vs fracture-positive.
--   5. Annotation corrections history with reviewer feedback.
--   6. Curated dataset entries with patient-level leakage prevention.
--   7. Full dataset modification audit log.
-- ============================================================

BEGIN;

-- 1. Submission Lifecycle Status ENUM
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'submission_status') THEN
        CREATE TYPE submission_status AS ENUM (
            'pending',
            'under_review',
            'approved',
            'rejected',
            'withdrawn'
        );
    END IF;
END $$;

-- 2. Enhance research_submissions table
ALTER TABLE research_submissions
    ADD COLUMN IF NOT EXISTS research_subject_id VARCHAR(100),
    ADD COLUMN IF NOT EXISTS status submission_status NOT NULL DEFAULT 'pending',
    ADD COLUMN IF NOT EXISTS permitted_data_usage JSONB NOT NULL DEFAULT '{"purposes": ["academic_research", "model_development"], "commercial_use": false}'::jsonb,
    ADD COLUMN IF NOT EXISTS anatomical_region VARCHAR(100),
    ADD COLUMN IF NOT EXISTS body_part VARCHAR(100),
    ADD COLUMN IF NOT EXISTS fracture_type VARCHAR(100) DEFAULT 'normal',
    ADD COLUMN IF NOT EXISTS is_fracture_positive BOOLEAN NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS reviewer_id UUID REFERENCES users(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS review_notes TEXT,
    ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ;

COMMENT ON COLUMN research_submissions.research_subject_id IS 'Pseudonymous subject identifier (e.g. VYR-SUBJ-202611-A1B2C3). Used to prevent patient leakage.';
COMMENT ON COLUMN research_submissions.status IS 'Lifecycle state: pending, under_review, approved, rejected, withdrawn.';
COMMENT ON COLUMN research_submissions.permitted_data_usage IS 'Structured permitted data scope, e.g. non_commercial, academic_only, open_access.';
COMMENT ON COLUMN research_submissions.is_fracture_positive IS 'true = fracture detected, false = normal / control reference image.';

-- 3. Enhance reference_images for Curated Dataset Entries
ALTER TABLE reference_images
    ADD COLUMN IF NOT EXISTS research_subject_id VARCHAR(100),
    ADD COLUMN IF NOT EXISTS is_fracture_positive BOOLEAN NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS source_submission_id UUID REFERENCES research_submissions(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS verified_by UUID REFERENCES users(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS verified_at TIMESTAMPTZ;

COMMENT ON COLUMN reference_images.research_subject_id IS 'Subject identifier. All entries with the same subject MUST share the same dataset_split.';
COMMENT ON COLUMN reference_images.source_submission_id IS 'Links dataset entry back to approved research submission provenance. Never automatic.';

-- 4. Annotation Corrections Table
CREATE TABLE IF NOT EXISTS annotation_corrections (
    id                          UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    submission_id               UUID            REFERENCES research_submissions(id) ON DELETE CASCADE,
    reference_image_id          UUID            REFERENCES reference_images(id) ON DELETE CASCADE,
    reviewer_id                 UUID            NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    previous_classification     VARCHAR(100),
    corrected_classification    VARCHAR(100)    NOT NULL,
    previous_annotations        JSONB,
    corrected_annotations       JSONB           NOT NULL,
    correction_reason           TEXT            NOT NULL,
    created_at                  TIMESTAMPTZ     NOT NULL DEFAULT now(),

    CONSTRAINT chk_annotation_corrections_target
        CHECK (submission_id IS NOT NULL OR reference_image_id IS NOT NULL)
);

COMMENT ON TABLE  annotation_corrections IS 'Audit trail of clinical reviewer corrections to fracture labels and bounding boxes.';
COMMENT ON COLUMN annotation_corrections.reviewer_id IS 'Authorised medical reviewer (doctor, radiologist) who verified or corrected the label.';

-- 5. Dataset Modification History Table
CREATE TABLE IF NOT EXISTS dataset_modification_history (
    id              UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id      UUID            NOT NULL REFERENCES reference_datasets(id) ON DELETE CASCADE,
    action          VARCHAR(100)    NOT NULL,
    actor_id        UUID            REFERENCES users(id) ON DELETE SET NULL,
    entry_id        UUID            REFERENCES reference_images(id) ON DELETE SET NULL,
    details         JSONB           NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ     NOT NULL DEFAULT now()
);

COMMENT ON TABLE  dataset_modification_history IS 'Append-only audit history of all modifications to datasets and their constituent entries.';
COMMENT ON COLUMN dataset_modification_history.action IS 'ENTRY_PROMOTED, SPLIT_ASSIGNED, LABEL_VERIFIED, ANNOTATION_CORRECTED, LICENSING_UPDATED, etc.';

-- 6. Indexes for Research Data Queries & Leakage Detection
CREATE INDEX IF NOT EXISTS idx_research_submissions_status
    ON research_submissions (status);

CREATE INDEX IF NOT EXISTS idx_research_submissions_subject
    ON research_submissions (research_subject_id);

CREATE INDEX IF NOT EXISTS idx_research_submissions_anatomy_fracture
    ON research_submissions (anatomical_region, is_fracture_positive);

CREATE INDEX IF NOT EXISTS idx_reference_images_subject_split
    ON reference_images (dataset_id, research_subject_id, dataset_split);

CREATE INDEX IF NOT EXISTS idx_annotation_corrections_reviewer
    ON annotation_corrections (reviewer_id);

CREATE INDEX IF NOT EXISTS idx_dataset_modification_history_dataset
    ON dataset_modification_history (dataset_id, created_at);

COMMIT;
