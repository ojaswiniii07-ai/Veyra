-- ============================================================
-- Veyra · 006_research_submissions.sql
-- Research contribution submissions with consent and review
-- ============================================================
-- Depends on: 002_users_and_roles.sql (users)
--             004_xray_repository.sql  (xrays)
-- ============================================================

BEGIN;

-- ============================================================
-- research_submissions
-- ============================================================
-- Tracks X-rays contributed for research use with explicit
-- consent and a multi-stage review pipeline:
--   consent_status  → has the patient consented?
--   review_status   → has the submission been reviewed?
--   approval_status → has it been approved for use?
--
-- ON DELETE RESTRICT on both FKs: deleting a user or X-ray
-- that has associated submissions is blocked to prevent
-- accidental loss of research provenance.

CREATE TABLE research_submissions (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    contributor_id      UUID            NOT NULL REFERENCES users(id)  ON DELETE RESTRICT,
    xray_id             UUID            NOT NULL REFERENCES xrays(id)  ON DELETE RESTRICT,
    research_purpose    VARCHAR(500)    NOT NULL,
    consent_status      consent_status  NOT NULL DEFAULT 'pending',
    submission_date     TIMESTAMPTZ     NOT NULL DEFAULT now(),
    review_status       review_status   NOT NULL DEFAULT 'pending',
    approval_status     approval_status NOT NULL DEFAULT 'pending',
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ     NOT NULL DEFAULT now()
);

COMMENT ON TABLE  research_submissions                  IS 'X-ray contributions for research with consent tracking and multi-stage review.';
COMMENT ON COLUMN research_submissions.contributor_id   IS 'The user who submitted the X-ray for research use. RESTRICT prevents user deletion.';
COMMENT ON COLUMN research_submissions.xray_id          IS 'The contributed X-ray. RESTRICT prevents X-ray deletion while submission exists.';
COMMENT ON COLUMN research_submissions.research_purpose IS 'Free-text description of the intended research use.';
COMMENT ON COLUMN research_submissions.consent_status   IS 'Patient consent state: pending → granted | denied | withdrawn.';
COMMENT ON COLUMN research_submissions.review_status    IS 'Review pipeline state: pending → in_review → approved | rejected | revision_requested.';
COMMENT ON COLUMN research_submissions.approval_status  IS 'Final approval gate: pending → approved | rejected.';

CREATE TRIGGER trg_research_submissions_updated_at
    BEFORE UPDATE ON research_submissions
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

COMMIT;
