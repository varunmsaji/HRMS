"""Automation Centre: `automation_rule`, `automation_execution`, `automation_action_execution`.

Revision ID: 20261126090000
Revises: 20261125090000

Phase 1 of the Automation Centre (docs/audits/automation-centre/EXECUTION_SEQUENCE.md). Templates
live in code; a company's rule is one row (template code + parameters + enabled). An execution is
one rule applied to one subject in one period; an action execution is one channel attempt inside it.
Only ids and short status codes are stored, never copies of attendance, leave or pay data.

Tenant isolation, in three layers:
* every table carries `company_id NOT NULL` under ENABLE + FORCE ROW LEVEL SECURITY with the usual
  `tenant_isolation` policy (no `WITH CHECK` clause, so the USING expression also constrains
  INSERT/UPDATE);
* parent/child links are composite `(company_id, id)` foreign keys, so a child can never point at a
  parent owned by another company even for a role that bypasses RLS;
* the application role gets exactly the DML it needs. Default privileges would hand `hrms_app`
  DELETE on every new table, so they are revoked and re-granted: a rule is never deleted (it is
  disabled), executions and their actions are deletable only for the 180-day retention task.

The idempotency key is unique per company, not globally, so a key collision can never reveal that
another company holds the same key.

Permissions: `AUTOMATION.VIEW` and `AUTOMATION.MANAGE`. Company administrators hold both; the
system HR administrator role holds `AUTOMATION.VIEW` only. All grants are COMPANY scope, only for
system roles that are not deleted, additive (ON CONFLICT DO NOTHING). Tenants registered after
this revision need the same grants from `register_company` (separate code change, tracked in the
execution sequence).

Additive: no existing table, policy or grant is altered. Downgrade drops the three tables and
removes the two permissions with their grants (rule configuration and history are lost; nothing
else references them).
"""

from alembic import op

revision = "20261126090000"
down_revision = "20261125090000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        SET LOCAL lock_timeout = '5s';

        CREATE TABLE IF NOT EXISTS automation_rule (
            "id" UUID NOT NULL DEFAULT gen_random_uuid(),
            "company_id" UUID NOT NULL,
            "template_code" VARCHAR(64) NOT NULL,
            "template_version" INTEGER NOT NULL DEFAULT 1,
            "enabled" BOOLEAN NOT NULL DEFAULT false,
            "params" JSONB NOT NULL DEFAULT '{}'::jsonb,
            "version" INTEGER NOT NULL DEFAULT 1,
            "created_by_user_id" UUID,
            "updated_by_user_id" UUID,
            "created_at" TIMESTAMPTZ NOT NULL DEFAULT now(),
            "updated_at" TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT "automation_rule_pkey" PRIMARY KEY ("id"),
            CONSTRAINT "automation_rule_company_id_id_key" UNIQUE ("company_id", "id"),
            CONSTRAINT "automation_rule_company_template_key" UNIQUE ("company_id", "template_code"),
            CONSTRAINT "automation_rule_params_size_check"
              CHECK (octet_length("params"::text) <= 4096),
            CONSTRAINT "automation_rule_version_check" CHECK ("version" >= 1),
            CONSTRAINT "automation_rule_company_id_fkey" FOREIGN KEY ("company_id")
              REFERENCES "company"("id") ON DELETE RESTRICT ON UPDATE CASCADE,
            CONSTRAINT "automation_rule_created_by_user_id_fkey" FOREIGN KEY ("created_by_user_id")
              REFERENCES "user"("id") ON DELETE SET NULL ON UPDATE CASCADE,
            CONSTRAINT "automation_rule_updated_by_user_id_fkey" FOREIGN KEY ("updated_by_user_id")
              REFERENCES "user"("id") ON DELETE SET NULL ON UPDATE CASCADE
        );
        CREATE INDEX IF NOT EXISTS automation_rule_company_enabled_idx
            ON automation_rule (company_id, enabled);

        CREATE TABLE IF NOT EXISTS automation_execution (
            "id" UUID NOT NULL DEFAULT gen_random_uuid(),
            "company_id" UUID NOT NULL,
            "rule_id" UUID NOT NULL,
            "idempotency_key" VARCHAR(200) NOT NULL,
            "subject_type" VARCHAR(32) NOT NULL,
            "subject_id" UUID,
            "business_date" DATE NOT NULL,
            "status" VARCHAR(16) NOT NULL DEFAULT 'PENDING',
            "attempt" INTEGER NOT NULL DEFAULT 0,
            "lease_token" VARCHAR(64),
            "locked_until" TIMESTAMPTZ,
            "skip_reason" VARCHAR(64),
            "failure_code" VARCHAR(64),
            "trace" JSONB NOT NULL DEFAULT '{}'::jsonb,
            "started_at" TIMESTAMPTZ,
            "finished_at" TIMESTAMPTZ,
            "created_at" TIMESTAMPTZ NOT NULL DEFAULT now(),
            "updated_at" TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT "automation_execution_pkey" PRIMARY KEY ("id"),
            CONSTRAINT "automation_execution_company_id_id_key" UNIQUE ("company_id", "id"),
            CONSTRAINT "automation_execution_company_key_key"
              UNIQUE ("company_id", "idempotency_key"),
            CONSTRAINT "automation_execution_status_check" CHECK ("status" IN
              ('PENDING', 'RUNNING', 'SUCCEEDED', 'PARTIAL', 'FAILED', 'SKIPPED', 'DEAD')),
            CONSTRAINT "automation_execution_attempt_check" CHECK ("attempt" >= 0),
            CONSTRAINT "automation_execution_lease_check"
              CHECK ("status" <> 'RUNNING' OR ("lease_token" IS NOT NULL AND "locked_until" IS NOT NULL)),
            CONSTRAINT "automation_execution_trace_size_check"
              CHECK (octet_length("trace"::text) <= 2048),
            CONSTRAINT "automation_execution_company_id_fkey" FOREIGN KEY ("company_id")
              REFERENCES "company"("id") ON DELETE RESTRICT ON UPDATE CASCADE,
            CONSTRAINT "automation_execution_rule_tenant_fkey" FOREIGN KEY ("company_id", "rule_id")
              REFERENCES "automation_rule"("company_id", "id") ON DELETE RESTRICT ON UPDATE CASCADE
        );
        CREATE INDEX IF NOT EXISTS automation_execution_history_idx
            ON automation_execution (company_id, created_at DESC);
        CREATE INDEX IF NOT EXISTS automation_execution_rule_status_idx
            ON automation_execution (rule_id, status);
        CREATE INDEX IF NOT EXISTS automation_execution_lease_idx
            ON automation_execution (locked_until) WHERE status = 'RUNNING';

        CREATE TABLE IF NOT EXISTS automation_action_execution (
            "id" UUID NOT NULL DEFAULT gen_random_uuid(),
            "company_id" UUID NOT NULL,
            "execution_id" UUID NOT NULL,
            "action_code" VARCHAR(32) NOT NULL,
            "status" VARCHAR(16) NOT NULL DEFAULT 'PENDING',
            "failure_code" VARCHAR(64),
            "notification_id" UUID,
            "created_at" TIMESTAMPTZ NOT NULL DEFAULT now(),
            "updated_at" TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT "automation_action_execution_pkey" PRIMARY KEY ("id"),
            CONSTRAINT "automation_action_execution_action_key" UNIQUE ("execution_id", "action_code"),
            -- Phase 1 has exactly one channel. Email is deliberately not an accepted value:
            -- adding it needs its own migration and the checks listed in EXECUTION_SEQUENCE.md.
            CONSTRAINT "automation_action_execution_action_check"
              CHECK ("action_code" IN ('notify_in_app')),
            CONSTRAINT "automation_action_execution_status_check"
              CHECK ("status" IN ('PENDING', 'SUCCEEDED', 'FAILED', 'SKIPPED')),
            CONSTRAINT "automation_action_execution_company_id_fkey" FOREIGN KEY ("company_id")
              REFERENCES "company"("id") ON DELETE RESTRICT ON UPDATE CASCADE,
            CONSTRAINT "automation_action_execution_execution_tenant_fkey"
              FOREIGN KEY ("company_id", "execution_id")
              REFERENCES "automation_execution"("company_id", "id") ON DELETE CASCADE ON UPDATE CASCADE
        );
        CREATE INDEX IF NOT EXISTS automation_action_execution_execution_idx
            ON automation_action_execution (execution_id);

        ALTER TABLE automation_rule ENABLE ROW LEVEL SECURITY;
        ALTER TABLE automation_rule FORCE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS tenant_isolation ON automation_rule;
        CREATE POLICY tenant_isolation ON automation_rule
          USING (company_id = current_setting('app.company_id', true)::uuid);

        ALTER TABLE automation_execution ENABLE ROW LEVEL SECURITY;
        ALTER TABLE automation_execution FORCE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS tenant_isolation ON automation_execution;
        CREATE POLICY tenant_isolation ON automation_execution
          USING (company_id = current_setting('app.company_id', true)::uuid);

        ALTER TABLE automation_action_execution ENABLE ROW LEVEL SECURITY;
        ALTER TABLE automation_action_execution FORCE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS tenant_isolation ON automation_action_execution;
        CREATE POLICY tenant_isolation ON automation_action_execution
          USING (company_id = current_setting('app.company_id', true)::uuid);

        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'hrms_app') THEN
                -- Default privileges grant full DML on new tables; narrow it to what is used.
                REVOKE ALL ON automation_rule, automation_execution,
                    automation_action_execution FROM hrms_app;
                GRANT SELECT, INSERT, UPDATE ON automation_rule TO hrms_app;
                GRANT SELECT, INSERT, UPDATE, DELETE ON automation_execution TO hrms_app;
                GRANT SELECT, INSERT, UPDATE, DELETE ON automation_action_execution TO hrms_app;
            END IF;
        END $$;

        INSERT INTO permission (id, code, domain, description) VALUES
            (gen_random_uuid(), 'AUTOMATION.VIEW', 'AUTOMATION',
             'View automation rules, run history and dry-run results'),
            (gen_random_uuid(), 'AUTOMATION.MANAGE', 'AUTOMATION',
             'Create, edit, enable, disable and retry company automation rules')
        ON CONFLICT (code) DO NOTHING;

        INSERT INTO role_permission (role_id, permission_id, data_scope)
        SELECT r.id, p.id, 'COMPANY'
        FROM role r
        JOIN permission p ON p.code IN ('AUTOMATION.VIEW', 'AUTOMATION.MANAGE')
        WHERE r.code = 'COMPANY_ADMIN' AND r.is_system AND r.deleted_at IS NULL
        ON CONFLICT (role_id, permission_id) DO NOTHING;

        INSERT INTO role_permission (role_id, permission_id, data_scope)
        SELECT r.id, p.id, 'COMPANY'
        FROM role r
        JOIN permission p ON p.code = 'AUTOMATION.VIEW'
        WHERE r.code = 'HR_ADMIN' AND r.is_system AND r.deleted_at IS NULL
        ON CONFLICT (role_id, permission_id) DO NOTHING;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE FROM role_permission
        WHERE permission_id IN (
            SELECT id FROM permission WHERE code IN ('AUTOMATION.VIEW', 'AUTOMATION.MANAGE')
        );
        DELETE FROM permission WHERE code IN ('AUTOMATION.VIEW', 'AUTOMATION.MANAGE');

        DROP TABLE IF EXISTS automation_action_execution;
        DROP TABLE IF EXISTS automation_execution;
        DROP TABLE IF EXISTS automation_rule;
        """
    )
