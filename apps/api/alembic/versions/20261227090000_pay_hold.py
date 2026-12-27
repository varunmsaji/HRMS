"""Holding one employee back from a pay run, so that everyone else can be paid.

- `pay_hold` - who is held in which run and why. `HELD` until HR releases it after the run is
  finalised, then `RELEASED` until the run that pays the held month is finalised, then `PAID` with
  that run's id. A hold taken off before the run is finalised is deleted.
- `pay_run_employee.is_held` - the row stays in the run for the record, with nothing paid. Like the
  rest of the row it cannot change once the run is finalised.
- `pay_run.held_count`.

`payroll_guard_pay_hold` gives holds the protection `pay_adjustment` has: for the runtime role a
hold cannot be added to or removed from a finalised run, moves only `HELD -> RELEASED -> PAID`
without its content changing, and is permanent once `PAID`.

No existing row is held, so no data is changed.

Revision ID: 20261227090000
Revises: 20261225090000
"""

from alembic import op

revision = "20261227090000"
down_revision = "20261225090000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE pay_run ADD COLUMN IF NOT EXISTS held_count INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE pay_run_employee
          ADD COLUMN IF NOT EXISTS is_held BOOLEAN NOT NULL DEFAULT false;

        CREATE TABLE IF NOT EXISTS pay_hold (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            company_id UUID NOT NULL REFERENCES company (id) ON DELETE RESTRICT,
            legal_entity_id UUID NOT NULL REFERENCES legal_entity (id) ON DELETE RESTRICT,
            pay_run_id UUID NOT NULL REFERENCES pay_run (id) ON DELETE CASCADE,
            employee_id UUID NOT NULL REFERENCES employee (id) ON DELETE RESTRICT,
            for_month DATE NOT NULL CHECK (EXTRACT(DAY FROM for_month) = 1),
            reason TEXT NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'HELD'
              CHECK (status IN ('HELD', 'RELEASED', 'PAID')),
            held_by_user_id UUID REFERENCES "user" (id) ON DELETE SET NULL,
            released_at TIMESTAMPTZ,
            released_by_user_id UUID REFERENCES "user" (id) ON DELETE SET NULL,
            applied_pay_run_id UUID REFERENCES pay_run (id) ON DELETE RESTRICT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            version INTEGER NOT NULL DEFAULT 1,
            CONSTRAINT pay_hold_run_employee_uq UNIQUE (pay_run_id, employee_id),
            CONSTRAINT pay_hold_released_check CHECK (
              (status = 'HELD') = (released_at IS NULL)
            ),
            CONSTRAINT pay_hold_paid_check CHECK (
              (status = 'PAID') = (applied_pay_run_id IS NOT NULL)
            )
        );
        CREATE INDEX IF NOT EXISTS pay_hold_lookup_idx
          ON pay_hold (company_id, legal_entity_id, status);
        CREATE INDEX IF NOT EXISTS pay_hold_employee_idx ON pay_hold (company_id, employee_id);

        ALTER TABLE pay_hold ENABLE ROW LEVEL SECURITY;
        ALTER TABLE pay_hold FORCE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS tenant_isolation ON pay_hold;
        CREATE POLICY tenant_isolation ON pay_hold
          USING (company_id = current_setting('app.company_id', true)::uuid);

        CREATE OR REPLACE FUNCTION payroll_guard_pay_hold() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, public, pg_temp AS $$
        DECLARE
            state_columns text[] := ARRAY['status', 'released_at', 'released_by_user_id',
                                          'applied_pay_run_id', 'version', 'updated_at'];
            run_status text;
            stripped_old jsonb;
            stripped_new jsonb;
            key text;
        BEGIN
            IF payroll_is_maintenance_role() THEN
                RETURN COALESCE(NEW, OLD);
            END IF;

            SELECT status INTO run_status FROM public.pay_run
              WHERE id = COALESCE(NEW.pay_run_id, OLD.pay_run_id);

            IF TG_OP = 'INSERT' THEN
                IF NEW.status <> 'HELD' OR run_status IN ('FINALISED', 'PAID') THEN
                    RAISE EXCEPTION 'a hold starts as HELD, in a pay run that is not finalised'
                        USING ERRCODE = 'restrict_violation';
                END IF;
                RETURN NEW;
            END IF;
            IF TG_OP = 'DELETE' THEN
                IF run_status IN ('FINALISED', 'PAID') THEN
                    RAISE EXCEPTION 'hold % belongs to a % pay run and cannot be deleted',
                        OLD.id, run_status USING ERRCODE = 'restrict_violation';
                END IF;
                RETURN OLD;
            END IF;

            IF run_status NOT IN ('FINALISED', 'PAID')
               OR (OLD.status, NEW.status) NOT IN (('HELD', 'RELEASED'), ('RELEASED', 'PAID')) THEN
                RAISE EXCEPTION 'hold % cannot go from % to %', OLD.id, OLD.status, NEW.status
                    USING ERRCODE = 'restrict_violation';
            END IF;
            stripped_old := to_jsonb(OLD);
            stripped_new := to_jsonb(NEW);
            FOREACH key IN ARRAY state_columns LOOP
                stripped_old := stripped_old - key;
                stripped_new := stripped_new - key;
            END LOOP;
            IF stripped_old <> stripped_new THEN
                RAISE EXCEPTION 'the content of hold % cannot change', OLD.id
                    USING ERRCODE = 'restrict_violation';
            END IF;
            RETURN NEW;
        END;
        $$;
        DROP TRIGGER IF EXISTS pay_hold_immutable_guard ON pay_hold;
        CREATE TRIGGER pay_hold_immutable_guard
          BEFORE INSERT OR UPDATE OR DELETE ON pay_hold
          FOR EACH ROW EXECUTE FUNCTION payroll_guard_pay_hold();
        """
    )


def downgrade() -> None:
    # An unpaid hold is money owed to someone; dropping the table would lose track of it.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pay_hold) THEN
                RAISE EXCEPTION 'pay_hold has rows; settle and remove them before downgrading';
            END IF;
        END;
        $$;
        DROP TABLE IF EXISTS pay_hold;
        DROP FUNCTION IF EXISTS payroll_guard_pay_hold();
        ALTER TABLE pay_run_employee DROP COLUMN IF EXISTS is_held;
        ALTER TABLE pay_run DROP COLUMN IF EXISTS held_count;
        """
    )
