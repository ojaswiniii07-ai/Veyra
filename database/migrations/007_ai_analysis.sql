-- ============================================================
-- Veyra · 007_ai_analysis.sql
-- AI inference results
-- ============================================================
-- Depends on: 004_xray_repository.sql (xrays)
--
-- NOTE: ai_analyses.model_id references ml_models, which is
-- created in 011_model_management.sql. The column is defined
-- here as UUID NOT NULL; the foreign key constraint is added
-- by ALTER TABLE in 011 after ml_models exists.
-- ============================================================

BEGIN;

-- ============================================================
-- ai_analyses
-- ============================================================
-- One row per AI inference run on an X-ray. Multiple analyses
-- can exist for the same X-ray (different model versions,
-- re-runs). JSONB is used for bounding_boxes and findings
-- because their internal structure varies across model versions.
--
-- ON DELETE RESTRICT on xray_id: an X-ray that has been
-- analysed cannot be deleted without first removing the
-- analysis records (or archiving them).

CREATE TABLE ai_analyses (
    id                          UUID                PRIMARY KEY DEFAULT gen_random_uuid(),
    xray_id                     UUID                NOT NULL REFERENCES xrays(id) ON DELETE RESTRICT,
    model_id                    UUID                NOT NULL,  -- FK added in 011_model_management.sql
    predicted_fracture_class    VARCHAR(100),
    anatomical_localisation     VARCHAR(100),
    bounding_boxes              JSONB,
    findings                    JSONB,
    status                      processing_status   NOT NULL DEFAULT 'pending',
    analysed_at                 TIMESTAMPTZ         NOT NULL DEFAULT now(),
    created_at                  TIMESTAMPTZ         NOT NULL DEFAULT now(),
    updated_at                  TIMESTAMPTZ         NOT NULL DEFAULT now()
);

COMMENT ON TABLE  ai_analyses                       IS 'AI inference results. One row per model run per X-ray.';
COMMENT ON COLUMN ai_analyses.model_id              IS 'Which model produced this analysis. FK to ml_models added in 011_model_management.sql.';
COMMENT ON COLUMN ai_analyses.predicted_fracture_class IS 'Predicted fracture type: comminuted, oblique, spiral, transverse, none, etc.';
COMMENT ON COLUMN ai_analyses.anatomical_localisation  IS 'Specific anatomical site: distal_radius, femoral_neck, etc.';
COMMENT ON COLUMN ai_analyses.bounding_boxes        IS '[{"x": 120, "y": 340, "w": 80, "h": 60, "label": "fracture", "confidence": 0.94}]';
COMMENT ON COLUMN ai_analyses.findings              IS 'Full structured findings. Schema varies by model version; validated at the application layer.';
COMMENT ON COLUMN ai_analyses.status                IS 'Processing pipeline state: pending → processing → completed | failed.';

CREATE TRIGGER trg_ai_analyses_updated_at
    BEFORE UPDATE ON ai_analyses
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

COMMIT;
