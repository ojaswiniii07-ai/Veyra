-- ============================================================
-- Veyra · 005_reference_datasets.sql
-- Curated reference X-ray datasets for training and education
-- ============================================================
-- Depends on: 001_extensions.sql (verification_status,
--             dataset_split, set_updated_at)
-- No FK to other tables — self-contained domain.
-- ============================================================

BEGIN;

-- ============================================================
-- reference_datasets
-- ============================================================
-- Dataset-level metadata for curated reference X-ray
-- collections (e.g. MURA, FracAtlas, proprietary sets).

CREATE TABLE reference_datasets (
    id              UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_name    VARCHAR(255)    NOT NULL,
    dataset_source  VARCHAR(500)    NOT NULL,
    licensing       JSONB           NOT NULL,
    created_at      TIMESTAMPTZ     NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ     NOT NULL DEFAULT now(),

    CONSTRAINT uq_reference_datasets_name UNIQUE (dataset_name)
);

COMMENT ON TABLE  reference_datasets            IS 'Metadata for curated reference X-ray collections (MURA, FracAtlas, etc.).';
COMMENT ON COLUMN reference_datasets.licensing  IS '{"license": "CC-BY-4.0", "restrictions": [...], "attribution": "..."}';

CREATE TRIGGER trg_reference_datasets_updated_at
    BEFORE UPDATE ON reference_datasets
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ============================================================
-- reference_images
-- ============================================================
-- Individual images within a reference dataset. Each row
-- carries its own ground-truth label, expert annotations
-- and dataset split assignment (training/validation/testing).

CREATE TABLE reference_images (
    id                          UUID                PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id                  UUID                NOT NULL REFERENCES reference_datasets(id) ON DELETE RESTRICT,
    storage_uri                 VARCHAR(1000)       NOT NULL,
    anatomical_region           VARCHAR(100)        NOT NULL,
    fracture_classification     VARCHAR(100),
    expert_annotations          JSONB,
    verification_status         verification_status NOT NULL DEFAULT 'pending',
    dataset_split               dataset_split       NOT NULL,
    annotation_metadata         JSONB,
    created_at                  TIMESTAMPTZ         NOT NULL DEFAULT now(),
    updated_at                  TIMESTAMPTZ         NOT NULL DEFAULT now()
);

COMMENT ON TABLE  reference_images                          IS 'Individual reference images with ground-truth labels and expert annotations.';
COMMENT ON COLUMN reference_images.dataset_id               IS 'Parent dataset. RESTRICT prevents deleting a dataset that still contains images.';
COMMENT ON COLUMN reference_images.fracture_classification  IS 'Ground-truth label: comminuted, oblique, spiral, transverse, normal, etc.';
COMMENT ON COLUMN reference_images.expert_annotations       IS '{"annotator": "Dr. X", "regions": [{"x":..., "y":...}], "notes": "..."}';
COMMENT ON COLUMN reference_images.dataset_split            IS 'ML split assignment: training, validation, or testing.';
COMMENT ON COLUMN reference_images.annotation_metadata      IS 'Labelling tool, annotation date, inter-annotator agreement metrics.';

CREATE TRIGGER trg_reference_images_updated_at
    BEFORE UPDATE ON reference_images
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

COMMIT;
