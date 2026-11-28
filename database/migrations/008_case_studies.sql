-- ============================================================
-- Veyra · 008_case_studies.sql
-- AI-generated educational case studies
-- ============================================================
-- Depends on: 002_users_and_roles.sql   (users)
--             004_xray_repository.sql    (xrays)
--
-- case_study_papers junction is created in
-- 009_research_references.sql after research_papers exists.
-- ============================================================

BEGIN;

-- ============================================================
-- ai_case_studies
-- ============================================================
-- AI-generated educational case studies for Veyra Academy.
-- Each case study may reference multiple X-rays (via junction)
-- and multiple research papers (via junction in 009).
-- A human reviewer must approve before publication.

CREATE TABLE ai_case_studies (
    id                          UUID                PRIMARY KEY DEFAULT gen_random_uuid(),
    anatomical_region           VARCHAR(100)        NOT NULL,
    suspected_fracture_type     VARCHAR(100),
    case_description            TEXT                NOT NULL,
    clinical_context            TEXT,
    ai_observations             JSONB,
    treatment_education         TEXT,
    review_status               review_status       NOT NULL DEFAULT 'pending',
    reviewer_id                 UUID                REFERENCES users(id) ON DELETE SET NULL,
    publication_status          publication_status  NOT NULL DEFAULT 'draft',
    created_at                  TIMESTAMPTZ         NOT NULL DEFAULT now(),
    updated_at                  TIMESTAMPTZ         NOT NULL DEFAULT now()
);

COMMENT ON TABLE  ai_case_studies                       IS 'AI-generated educational case studies. Requires human review before publication.';
COMMENT ON COLUMN ai_case_studies.case_description      IS 'AI-generated narrative describing the case.';
COMMENT ON COLUMN ai_case_studies.clinical_context       IS 'Background clinical scenario for educational context.';
COMMENT ON COLUMN ai_case_studies.ai_observations       IS 'Structured observations from the AI model, stored as JSONB.';
COMMENT ON COLUMN ai_case_studies.treatment_education   IS 'General educational content about treatment approaches. Explicitly NOT personalised medical advice.';
COMMENT ON COLUMN ai_case_studies.reviewer_id           IS 'NULL until a reviewer is assigned. SET NULL on user deletion preserves the case study.';
COMMENT ON COLUMN ai_case_studies.review_status         IS 'Review workflow: pending → in_review → approved | rejected | revision_requested.';
COMMENT ON COLUMN ai_case_studies.publication_status    IS 'Visibility state: draft → published | archived.';

CREATE TRIGGER trg_ai_case_studies_updated_at
    BEFORE UPDATE ON ai_case_studies
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ============================================================
-- case_study_xrays  (many-to-many junction)
-- ============================================================
-- A case study can feature multiple X-rays;
-- an X-ray can appear in multiple case studies.
-- CASCADE on both sides: if a case study or X-ray is removed,
-- the link rows are cleaned up. The parent record survives.

CREATE TABLE case_study_xrays (
    case_study_id   UUID    NOT NULL REFERENCES ai_case_studies(id) ON DELETE CASCADE,
    xray_id         UUID    NOT NULL REFERENCES xrays(id)           ON DELETE CASCADE,

    PRIMARY KEY (case_study_id, xray_id)
);

COMMENT ON TABLE case_study_xrays IS 'Junction: ai_case_studies ↔ xrays (many-to-many).';

COMMIT;
