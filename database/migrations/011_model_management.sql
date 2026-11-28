-- ============================================================
-- Veyra · 011_model_management.sql
-- ML model registry + deferred FK from ai_analyses
-- ============================================================
-- Depends on: 007_ai_analysis.sql (ai_analyses — adds FK)
-- ============================================================

BEGIN;

-- ============================================================
-- ml_models
-- ============================================================
-- Registry of all current and historical model versions.
-- evaluation_metrics uses JSONB to accommodate varying metric
-- sets across model architectures (accuracy, AUC, sensitivity,
-- specificity, F1, etc.).
--
-- The UNIQUE constraint on (model_name, model_version) prevents
-- duplicate versions from being registered.

CREATE TABLE ml_models (
    id                  UUID                PRIMARY KEY DEFAULT gen_random_uuid(),
    model_name          VARCHAR(100)        NOT NULL,
    model_version       VARCHAR(50)         NOT NULL,
    training_dataset    VARCHAR(255),
    trained_at          TIMESTAMPTZ,
    evaluation_metrics  JSONB,
    deployment_status   deployment_status   NOT NULL DEFAULT 'staging',
    created_at          TIMESTAMPTZ         NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ         NOT NULL DEFAULT now(),

    CONSTRAINT uq_ml_models_name_version UNIQUE (model_name, model_version)
);

COMMENT ON TABLE  ml_models                         IS 'Model registry: every trained and deployed model version.';
COMMENT ON COLUMN ml_models.model_name              IS 'Logical model name, e.g. veyra-fracture-detector.';
COMMENT ON COLUMN ml_models.model_version           IS 'Semantic version string, e.g. 2.3.1.';
COMMENT ON COLUMN ml_models.training_dataset        IS 'Identifier or URI of the training dataset.';
COMMENT ON COLUMN ml_models.evaluation_metrics      IS '{"accuracy": 0.94, "auc": 0.97, "sensitivity": 0.92, "specificity": 0.95, "f1": 0.93}';
COMMENT ON COLUMN ml_models.deployment_status       IS 'Lifecycle: staging → active → deprecated → archived.';

CREATE TRIGGER trg_ml_models_updated_at
    BEFORE UPDATE ON ml_models
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ============================================================
-- Deferred FK: ai_analyses.model_id → ml_models.id
-- ============================================================
-- ai_analyses was created in 007 with model_id UUID NOT NULL
-- but without a FK because ml_models did not exist yet.
-- Now that ml_models exists, we add the constraint.
-- RESTRICT prevents deleting a model that has associated
-- analysis records.

ALTER TABLE ai_analyses
    ADD CONSTRAINT fk_ai_analyses_model
    FOREIGN KEY (model_id) REFERENCES ml_models(id) ON DELETE RESTRICT;

COMMENT ON CONSTRAINT fk_ai_analyses_model
    ON ai_analyses IS 'Links each analysis to the model that produced it. RESTRICT prevents model deletion.';

COMMIT;
