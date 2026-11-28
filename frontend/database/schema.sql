-- ═══════════════════════════════════════════════════════════════════
--  VEYRA — PostgreSQL Database Schema
--  AI-powered Orthopaedic Intelligence Platform
--  Team: Infinite Loop (Ojaswini, Palak, Sanyam, Adarsh)
-- ═══════════════════════════════════════════════════════════════════

-- Enable UUID generation
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ─── 1. Users ────────────────────────────────────────────────────
CREATE TYPE user_role AS ENUM (
  'patient', 'researcher', 'medical_student',
  'doctor', 'radiologist', 'admin'
);

CREATE TYPE account_status AS ENUM ('active', 'suspended', 'deactivated');

CREATE TABLE users (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  full_name     VARCHAR(200)   NOT NULL,
  email         VARCHAR(255)   NOT NULL UNIQUE,
  password_hash VARCHAR(255)   NOT NULL,
  role          user_role      NOT NULL DEFAULT 'patient',
  status        account_status NOT NULL DEFAULT 'active',
  created_at    TIMESTAMPTZ    NOT NULL DEFAULT now(),
  updated_at    TIMESTAMPTZ    NOT NULL DEFAULT now()
);

CREATE INDEX idx_users_email  ON users (email);
CREATE INDEX idx_users_role   ON users (role);
CREATE INDEX idx_users_status ON users (status);

-- ─── 2. Patient Metadata ─────────────────────────────────────────
CREATE TABLE patients (
  id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id                UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  pseudonym              VARCHAR(80) NOT NULL UNIQUE,
  age_group              VARCHAR(30),
  demographics           JSONB       DEFAULT '{}',
  clinical_history       JSONB       DEFAULT '{}',
  consent_given          BOOLEAN     NOT NULL DEFAULT FALSE,
  consent_date           TIMESTAMPTZ,
  created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_patients_user ON patients (user_id);

-- ─── 3. X-ray Repository ─────────────────────────────────────────
CREATE TYPE xray_category AS ENUM ('clinical', 'educational', 'research');

CREATE TABLE xrays (
  id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  patient_id             UUID           REFERENCES patients(id) ON DELETE SET NULL,
  uploaded_by            UUID           NOT NULL REFERENCES users(id),
  storage_ref            VARCHAR(500)   NOT NULL,       -- object-storage key
  format                 VARCHAR(10)    NOT NULL CHECK (format IN ('jpg','jpeg','png','dicom')),
  anatomical_region      VARCHAR(100),
  body_part              VARCHAR(100),
  upload_date            TIMESTAMPTZ    NOT NULL DEFAULT now(),
  image_source           VARCHAR(200),
  category               xray_category  NOT NULL DEFAULT 'clinical',
  is_deidentified        BOOLEAN        NOT NULL DEFAULT FALSE,
  is_verified            BOOLEAN        NOT NULL DEFAULT FALSE,
  metadata               JSONB          DEFAULT '{}',
  created_at             TIMESTAMPTZ    NOT NULL DEFAULT now(),
  updated_at             TIMESTAMPTZ    NOT NULL DEFAULT now()
);

CREATE INDEX idx_xrays_patient   ON xrays (patient_id);
CREATE INDEX idx_xrays_uploader  ON xrays (uploaded_by);
CREATE INDEX idx_xrays_region    ON xrays (anatomical_region);
CREATE INDEX idx_xrays_category  ON xrays (category);

-- ─── 4. Reference X-ray Dataset ──────────────────────────────────
CREATE TYPE dataset_split AS ENUM ('training', 'validation', 'testing');

CREATE TABLE reference_images (
  id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  dataset_name           VARCHAR(200)  NOT NULL,
  dataset_source         VARCHAR(300),
  license                VARCHAR(200),
  storage_ref            VARCHAR(500)  NOT NULL,
  anatomical_region      VARCHAR(100),
  fracture_class         VARCHAR(100),
  expert_annotations     JSONB         DEFAULT '{}',
  annotation_info        JSONB         DEFAULT '{}',
  split                  dataset_split NOT NULL,
  is_verified            BOOLEAN       NOT NULL DEFAULT FALSE,
  created_at             TIMESTAMPTZ   NOT NULL DEFAULT now(),
  updated_at             TIMESTAMPTZ   NOT NULL DEFAULT now()
);

CREATE INDEX idx_refimg_dataset ON reference_images (dataset_name);
CREATE INDEX idx_refimg_region  ON reference_images (anatomical_region);
CREATE INDEX idx_refimg_split   ON reference_images (split);

-- ─── 5. Research Submissions ─────────────────────────────────────
CREATE TYPE review_status AS ENUM ('pending', 'under_review', 'approved', 'rejected');

CREATE TABLE research_submissions (
  id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  contributor_id         UUID          NOT NULL REFERENCES users(id),
  subject_id             UUID          REFERENCES patients(id),
  xray_id                UUID          REFERENCES xrays(id),
  purpose                TEXT,
  consent_status         BOOLEAN       NOT NULL DEFAULT FALSE,
  submission_date        TIMESTAMPTZ   NOT NULL DEFAULT now(),
  review_status          review_status NOT NULL DEFAULT 'pending',
  approval_status        BOOLEAN,
  notes                  TEXT,
  created_at             TIMESTAMPTZ   NOT NULL DEFAULT now(),
  updated_at             TIMESTAMPTZ   NOT NULL DEFAULT now()
);

CREATE INDEX idx_research_contributor ON research_submissions (contributor_id);
CREATE INDEX idx_research_status      ON research_submissions (review_status);

-- ─── 6. AI Analysis Records ──────────────────────────────────────
CREATE TYPE processing_status AS ENUM ('queued', 'processing', 'completed', 'failed', 'unable_to_assess');

CREATE TABLE analyses (
  id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  xray_id                UUID              NOT NULL REFERENCES xrays(id) ON DELETE CASCADE,
  model_id               UUID,              -- FK added after models table
  predicted_class        VARCHAR(150),
  anatomical_localisation VARCHAR(150),
  bounding_boxes         JSONB             DEFAULT '[]',
  findings               JSONB             DEFAULT '{}',
  status                 processing_status NOT NULL DEFAULT 'queued',
  analysis_timestamp     TIMESTAMPTZ       NOT NULL DEFAULT now(),
  created_at             TIMESTAMPTZ       NOT NULL DEFAULT now(),
  updated_at             TIMESTAMPTZ       NOT NULL DEFAULT now()
);

CREATE INDEX idx_analyses_xray   ON analyses (xray_id);
CREATE INDEX idx_analyses_status ON analyses (status);

-- ─── 7. AI-Generated Case Studies ────────────────────────────────
CREATE TYPE publication_status AS ENUM ('draft', 'in_review', 'published', 'archived');

CREATE TABLE case_studies (
  id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  anatomical_region      VARCHAR(100),
  fracture_type          VARCHAR(150),
  case_description       TEXT,
  clinical_context       TEXT,
  ai_observations        JSONB         DEFAULT '{}',
  treatment_education    TEXT,
  review_status          review_status      NOT NULL DEFAULT 'pending',
  reviewer_id            UUID          REFERENCES users(id),
  publication_status     publication_status NOT NULL DEFAULT 'draft',
  created_at             TIMESTAMPTZ   NOT NULL DEFAULT now(),
  updated_at             TIMESTAMPTZ   NOT NULL DEFAULT now()
);

-- Junction: case study ↔ X-rays (many-to-many)
CREATE TABLE case_study_xrays (
  case_study_id UUID NOT NULL REFERENCES case_studies(id) ON DELETE CASCADE,
  xray_id       UUID NOT NULL REFERENCES xrays(id)       ON DELETE CASCADE,
  PRIMARY KEY (case_study_id, xray_id)
);

CREATE INDEX idx_cases_region ON case_studies (anatomical_region);
CREATE INDEX idx_cases_pub    ON case_studies (publication_status);

-- ─── 8. Research References ──────────────────────────────────────
CREATE TABLE research_papers (
  id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  title                  VARCHAR(500)  NOT NULL,
  authors                TEXT,
  doi                    VARCHAR(200)  UNIQUE,
  publication_year       SMALLINT,
  journal                VARCHAR(300),
  source_url             VARCHAR(500),
  abstract               TEXT,
  created_at             TIMESTAMPTZ   NOT NULL DEFAULT now(),
  updated_at             TIMESTAMPTZ   NOT NULL DEFAULT now()
);

-- Junction: case study ↔ papers
CREATE TABLE case_study_references (
  case_study_id UUID NOT NULL REFERENCES case_studies(id)    ON DELETE CASCADE,
  paper_id      UUID NOT NULL REFERENCES research_papers(id) ON DELETE CASCADE,
  PRIMARY KEY (case_study_id, paper_id)
);

CREATE INDEX idx_papers_doi  ON research_papers (doi);
CREATE INDEX idx_papers_year ON research_papers (publication_year);

-- ─── 9. Expert Review & Feedback ─────────────────────────────────
CREATE TYPE review_decision AS ENUM ('confirmed', 'rejected', 'corrected', 'uncertain');

CREATE TABLE reviews (
  id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  reviewer_id            UUID            NOT NULL REFERENCES users(id),
  analysis_id            UUID            REFERENCES analyses(id)     ON DELETE SET NULL,
  case_study_id          UUID            REFERENCES case_studies(id) ON DELETE SET NULL,
  decision               review_decision NOT NULL,
  corrected_findings     JSONB           DEFAULT '{}',
  comments               TEXT,
  review_date            TIMESTAMPTZ     NOT NULL DEFAULT now(),
  created_at             TIMESTAMPTZ     NOT NULL DEFAULT now(),
  updated_at             TIMESTAMPTZ     NOT NULL DEFAULT now(),
  CONSTRAINT chk_review_target CHECK (analysis_id IS NOT NULL OR case_study_id IS NOT NULL)
);

CREATE INDEX idx_reviews_reviewer ON reviews (reviewer_id);
CREATE INDEX idx_reviews_analysis ON reviews (analysis_id);

-- ─── 10. Model Management ────────────────────────────────────────
CREATE TYPE deployment_status AS ENUM ('training', 'validating', 'staged', 'deployed', 'retired');

CREATE TABLE models (
  id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name                   VARCHAR(100)      NOT NULL,
  version                VARCHAR(50)       NOT NULL,
  architecture           VARCHAR(100)      DEFAULT 'YOLOv8',
  training_dataset       VARCHAR(200),
  training_date          TIMESTAMPTZ,
  evaluation_metrics     JSONB             DEFAULT '{}',
  deployment_status      deployment_status NOT NULL DEFAULT 'training',
  notes                  TEXT,
  created_at             TIMESTAMPTZ       NOT NULL DEFAULT now(),
  updated_at             TIMESTAMPTZ       NOT NULL DEFAULT now(),
  UNIQUE(name, version)
);

CREATE INDEX idx_models_status ON models (deployment_status);

-- Now add the FK from analyses → models
ALTER TABLE analyses
  ADD CONSTRAINT fk_analyses_model
  FOREIGN KEY (model_id) REFERENCES models(id) ON DELETE SET NULL;

-- ─── 11. Audit Logs ──────────────────────────────────────────────
CREATE TABLE audit_logs (
  id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id                UUID          REFERENCES users(id) ON DELETE SET NULL,
  action                 VARCHAR(100)  NOT NULL,
  resource               VARCHAR(200),
  details                JSONB         DEFAULT '{}',
  ip_address             INET,
  created_at             TIMESTAMPTZ   NOT NULL DEFAULT now()
);

CREATE INDEX idx_audit_user   ON audit_logs (user_id);
CREATE INDEX idx_audit_action ON audit_logs (action);
CREATE INDEX idx_audit_time   ON audit_logs (created_at);

-- ─── Updated-at trigger ──────────────────────────────────────────
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply to every table with an updated_at column
DO $$
DECLARE
  t TEXT;
BEGIN
  FOR t IN
    SELECT table_name FROM information_schema.columns
    WHERE column_name = 'updated_at'
      AND table_schema = 'public'
  LOOP
    EXECUTE format(
      'CREATE TRIGGER trg_%s_updated_at BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION update_updated_at();',
      t, t
    );
  END LOOP;
END;
$$;
