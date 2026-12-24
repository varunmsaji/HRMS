"""Optional start and end dates on an employee's extra workplaces.

Revision ID: 20261224090000
Revises: 20261223100000

Additive: `employee_workplace_authorization` gains two nullable dates, both inclusive and read in
the company's own timezone. NULL means open-ended, so every existing row keeps working exactly as
before. There is still one row per employee and workplace: a new period changes the dates of that
row. Rows can now be updated, so the runtime role is granted UPDATE explicitly.

Downgrade drops the dates, which would turn an expired or future authorisation into a permanent
one, so rows that are not in force are deleted first (judged by the UTC date).
"""

from alembic import op

revision = "20261224090000"
down_revision = "20261223100000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE employee_workplace_authorization
          ADD COLUMN IF NOT EXISTS effective_from DATE,
          ADD COLUMN IF NOT EXISTS effective_to DATE,
          ADD CONSTRAINT employee_workplace_authorization_dates_check
            CHECK (effective_to >= effective_from);

        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'hrms_app') THEN
                GRANT UPDATE ON employee_workplace_authorization TO hrms_app;
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        SET LOCAL row_security = off;

        DELETE FROM employee_workplace_authorization
        WHERE effective_from > (now() AT TIME ZONE 'UTC')::date
           OR effective_to < (now() AT TIME ZONE 'UTC')::date;

        ALTER TABLE employee_workplace_authorization
          DROP CONSTRAINT IF EXISTS employee_workplace_authorization_dates_check,
          DROP COLUMN IF EXISTS effective_to,
          DROP COLUMN IF EXISTS effective_from;

        SET LOCAL row_security = on;
        """
    )
