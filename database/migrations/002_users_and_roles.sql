-- ============================================================
-- Veyra · 002_users_and_roles.sql
-- User management and PostgreSQL database roles
-- ============================================================
-- Depends on: 001_extensions.sql (user_role, account_status,
--             set_updated_at)
-- ============================================================

BEGIN;

-- ============================================================
-- users
-- ============================================================
-- Central identity table shared across all three Veyra modules
-- (Patient, Academy, Clinical). Every person who interacts with
-- the platform has exactly one row.

CREATE TABLE users (
    id              UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(255)    NOT NULL,
    email           VARCHAR(255)    NOT NULL,
    password_hash   VARCHAR(255)    NOT NULL,
    role            user_role       NOT NULL,
    status          account_status  NOT NULL DEFAULT 'pending_verification',
    created_at      TIMESTAMPTZ     NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ     NOT NULL DEFAULT now(),

    CONSTRAINT uq_users_email UNIQUE (email)
);

COMMENT ON TABLE  users                 IS 'Central identity table for all Veyra modules.';
COMMENT ON COLUMN users.email           IS 'Primary login identifier. Enforced unique.';
COMMENT ON COLUMN users.password_hash   IS 'bcrypt or argon2id hash. Plaintext must never be stored.';
COMMENT ON COLUMN users.role            IS 'Determines module access and RLS policy scope.';
COMMENT ON COLUMN users.status          IS 'Account lifecycle state. Only active accounts can authenticate.';

CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ============================================================
-- DATABASE ROLES
-- ============================================================
-- These are PostgreSQL-level roles used by the connection pool.
-- The application sets session variables (app.current_user_id,
-- app.current_user_role) on each connection, and RLS policies
-- (defined in 013) read them to enforce access boundaries.

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'veyra_app') THEN
        CREATE ROLE veyra_app NOLOGIN;
    END IF;
END $$;
COMMENT ON ROLE veyra_app IS 'Application role for all authenticated users. RLS enforced.';

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'veyra_analyst') THEN
        CREATE ROLE veyra_analyst NOLOGIN;
    END IF;
END $$;
COMMENT ON ROLE veyra_analyst IS 'Read-only on de-identified views. For researchers and students.';

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'veyra_clinician') THEN
        CREATE ROLE veyra_clinician NOLOGIN;
    END IF;
END $$;
COMMENT ON ROLE veyra_clinician IS 'Clinical data access for doctors and radiologists.';

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'veyra_admin') THEN
        CREATE ROLE veyra_admin NOLOGIN BYPASSRLS;
    END IF;
END $$;
COMMENT ON ROLE veyra_admin IS 'Full access, bypasses RLS. For platform administrators.';

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'veyra_readonly') THEN
        CREATE ROLE veyra_readonly NOLOGIN;
    END IF;
END $$;
COMMENT ON ROLE veyra_readonly IS 'SELECT-only for dashboards and reporting.';

COMMIT;
