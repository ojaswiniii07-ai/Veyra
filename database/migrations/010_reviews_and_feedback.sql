-- ============================================================
-- Veyra · 010_reviews_and_feedback.sql
-- Expert review and clinical feedback
-- ============================================================
-- Depends on: 002_users_and_roles.sql  (users)
--             007_ai_analysis.sql       (ai_analyses)
--             008_case_studies.sql       (ai_case_studies)
-- ============================================================

BEGIN;

-- ============================================================
-- expert_reviews
-- ============================================================
-- Clinical professionals (doctors, radiologists) review either
-- an AI analysis, a case study, or both. The CHECK constraint
-- ensures at least one target is always present.
--
-- ON DELETE RESTRICT on all FKs: reviews are important medical
-- records and must not be silently orphaned or deleted.

CREATE TABLE expert_reviews (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    reviewer_id         UUID            NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    analysis_id         UUID            REFERENCES ai_analyses(id) ON DELETE RESTRICT,
    case_study_id       UUID            REFERENCES ai_case_studies(id) ON DELETE RESTRICT,
    decision            review_decision NOT NULL,
    corrected_findings  JSONB,
    comments            TEXT,
    review_date         TIMESTAMPTZ     NOT NULL DEFAULT now(),
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ     NOT NULL DEFAULT now(),

    -- Every review must reference at least one target
    CONSTRAINT chk_expert_reviews_has_target
        CHECK (analysis_id IS NOT NULL OR case_study_id IS NOT NULL)
);

COMMENT ON TABLE  expert_reviews                    IS 'Expert clinical feedback on AI analyses and/or case studies.';
COMMENT ON COLUMN expert_reviews.reviewer_id        IS 'Must be a user with role doctor or radiologist (enforced by application layer). RESTRICT prevents user deletion.';
COMMENT ON COLUMN expert_reviews.analysis_id        IS 'The AI analysis being reviewed. NULL when reviewing only a case study.';
COMMENT ON COLUMN expert_reviews.case_study_id      IS 'The case study being reviewed. NULL when reviewing only an analysis.';
COMMENT ON COLUMN expert_reviews.decision           IS 'Outcome: confirmed (AI correct), corrected (AI partially wrong), rejected (AI wrong), inconclusive.';
COMMENT ON COLUMN expert_reviews.corrected_findings IS 'Structured corrections when decision = corrected. Same schema as ai_analyses.findings.';
COMMENT ON COLUMN expert_reviews.comments           IS 'Free-text clinical notes and rationale.';
COMMENT ON CONSTRAINT chk_expert_reviews_has_target
    ON expert_reviews IS 'A review must target at least one of: an AI analysis, a case study, or both.';

CREATE TRIGGER trg_expert_reviews_updated_at
    BEFORE UPDATE ON expert_reviews
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

COMMIT;
