-- ============================================================
-- Veyra · 001_extensions.sql
-- PostgreSQL extensions, ENUM types, shared trigger function
-- ============================================================
-- Run first. Every subsequent migration depends on the types
-- and the trigger function defined here.
-- ============================================================

BEGIN;

-- PostgreSQL 13+ ships gen_random_uuid() as a built-in.
-- For PostgreSQL 12 or earlier, uncomment:
-- CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ============================================================
-- ENUM TYPES
-- ============================================================

-- Core -------------------------------------------------------

CREATE TYPE user_role AS ENUM (
    'patient',
    'researcher',
    'medical_student',
    'doctor',
    'radiologist',
    'admin'
);

CREATE TYPE account_status AS ENUM (
    'active',
    'suspended',
    'deactivated',
    'pending_verification'
);

-- Consent ----------------------------------------------------

CREATE TYPE consent_type AS ENUM (
    'data_storage',
    'ai_analysis',
    'research_use',
    'data_sharing',
    'educational_use'
);

CREATE TYPE consent_status AS ENUM (
    'pending',
    'granted',
    'denied',
    'withdrawn'
);

-- Imaging ----------------------------------------------------

CREATE TYPE image_format AS ENUM (
    'dicom',
    'png',
    'jpeg',
    'tiff'
);

CREATE TYPE image_source AS ENUM (
    'patient_upload',
    'clinical_capture',
    'research_dataset',
    'external_import'
);

CREATE TYPE image_category AS ENUM (
    'clinical',
    'research',
    'educational',
    'reference'
);

-- Status & workflow ------------------------------------------

CREATE TYPE verification_status AS ENUM (
    'pending',
    'verified',
    'rejected'
);

CREATE TYPE processing_status AS ENUM (
    'pending',
    'processing',
    'completed',
    'failed'
);

CREATE TYPE review_status AS ENUM (
    'pending',
    'in_review',
    'approved',
    'rejected',
    'revision_requested'
);

CREATE TYPE approval_status AS ENUM (
    'pending',
    'approved',
    'rejected'
);

CREATE TYPE review_decision AS ENUM (
    'confirmed',
    'corrected',
    'rejected',
    'inconclusive'
);

CREATE TYPE publication_status AS ENUM (
    'draft',
    'published',
    'archived'
);

CREATE TYPE deployment_status AS ENUM (
    'staging',
    'active',
    'deprecated',
    'archived'
);

CREATE TYPE dataset_split AS ENUM (
    'training',
    'validation',
    'testing'
);

-- ============================================================
-- SHARED TRIGGER FUNCTION
-- ============================================================
-- Automatically sets updated_at = now() on every UPDATE.
-- Attached to every mutable table via a BEFORE UPDATE trigger.

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

COMMIT;
