-- ============================================================
-- Veyra · 012_audit_logs.sql
-- Append-only audit trail
-- ============================================================
-- Depends on: 002_users_and_roles.sql (users)
--
-- IMPORTANT: This table is INSERT-only. The application layer
-- must NEVER issue UPDATE or DELETE against audit_logs.
-- In production, partition by month on the "timestamp" column
-- for performance and retention management.
-- ============================================================

BEGIN;

CREATE TABLE audit_logs (
    id              UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID            REFERENCES users(id) ON DELETE SET NULL,
    action          VARCHAR(100)    NOT NULL,
    resource_type   VARCHAR(100),
    resource_id     UUID,
    "timestamp"     TIMESTAMPTZ     NOT NULL DEFAULT now(),
    details         JSONB
);

COMMENT ON TABLE  audit_logs                IS 'Append-only audit trail. No UPDATE or DELETE grants at the application level.';
COMMENT ON COLUMN audit_logs.user_id        IS 'NULL for system-initiated actions (automated jobs, scheduled tasks, migrations).';
COMMENT ON COLUMN audit_logs.action         IS 'Dot-namespaced verb: xray.upload, analysis.run, review.submit, consent.withdraw, user.login, etc.';
COMMENT ON COLUMN audit_logs.resource_type  IS 'The type of resource affected: xray, ai_analysis, case_study, patient, user, consent, etc.';
COMMENT ON COLUMN audit_logs.resource_id    IS 'UUID of the specific resource affected.';
COMMENT ON COLUMN audit_logs.details        IS 'Request metadata: IP address, user agent, previous values, changed fields, etc.';

-- No updated_at trigger — this table is append-only.

COMMIT;
