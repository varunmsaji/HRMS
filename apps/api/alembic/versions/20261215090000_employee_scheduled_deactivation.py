"""Scheduled employee deactivation.

`employee.scheduled_deactivation_date` holds the company-local date from which HR/Admin has
scheduled an employee to be deactivated. NULL means nothing is scheduled, so every existing row
keeps behaving exactly as before. The employee stays `is_active` until the hourly employee
sweep reaches the date; deactivating or reactivating clears it.

A partial index keeps the sweep's "what is due?" lookup cheap: only rows with a pending
schedule are indexed.

Reversible: the downgrade drops the index and the column.

Revision ID: 20261215090000
Revises: 20261213090000
"""

from alembic import op

revision = "20261215090000"
down_revision = "20261213090000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE employee ADD COLUMN scheduled_deactivation_date DATE;
        CREATE INDEX ix_employee_scheduled_deactivation
          ON employee (company_id, scheduled_deactivation_date)
          WHERE scheduled_deactivation_date IS NOT NULL;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP INDEX IF EXISTS ix_employee_scheduled_deactivation;
        ALTER TABLE employee DROP COLUMN scheduled_deactivation_date;
        """
    )
