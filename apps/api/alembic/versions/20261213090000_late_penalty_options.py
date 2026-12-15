"""Late-day counter: which late days are penalised, and what the penalty is.

`attendance_policy_version` gains:

- `late_penalty_mode` — `EVERY_NTH` (the Nth, 2Nth, 3Nth late day of the month: today's rule,
  so every existing version keeps behaving exactly as before) or `AFTER_N` (the first N late days
  are free, every late day after them is penalised).
- `late_penalty_type` — `HALF_DAY` (today's rule), `ABSENT`, or `FIXED_AMOUNT`.
- `late_penalty_amount_minor` — the amount in paise for `FIXED_AMOUNT`, NULL otherwise.

`attendance_day.late_penalty_minor` freezes the amount a penalised day charged, and
`attendance_period_summary.late_penalty_minor_total` carries the month's sum to Payroll, which
deducts it as a `LATE_PENALTY` line. The summary column is NULL on periods frozen before it
existed, which Payroll reads as no penalty.

Reversible: the downgrade drops the columns.

Revision ID: 20261213090000
Revises: 20261208090000
"""

from alembic import op

revision = "20261213090000"
down_revision = "20261208090000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE attendance_policy_version
          ADD COLUMN late_penalty_mode VARCHAR(20) NOT NULL DEFAULT 'EVERY_NTH'
            CONSTRAINT attendance_policy_version_late_penalty_mode_check
            CHECK (late_penalty_mode IN ('EVERY_NTH','AFTER_N')),
          ADD COLUMN late_penalty_type VARCHAR(20) NOT NULL DEFAULT 'HALF_DAY'
            CONSTRAINT attendance_policy_version_late_penalty_type_check
            CHECK (late_penalty_type IN ('HALF_DAY','ABSENT','FIXED_AMOUNT')),
          ADD COLUMN late_penalty_amount_minor BIGINT
            CONSTRAINT attendance_policy_version_late_penalty_amount_check
            CHECK (late_penalty_amount_minor IS NULL OR late_penalty_amount_minor > 0);
        ALTER TABLE attendance_day
          ADD COLUMN late_penalty_minor BIGINT NOT NULL DEFAULT 0
            CONSTRAINT attendance_day_late_penalty_minor_check CHECK (late_penalty_minor >= 0);
        ALTER TABLE attendance_period_summary
          ADD COLUMN late_penalty_minor_total BIGINT;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE attendance_period_summary DROP COLUMN late_penalty_minor_total;
        ALTER TABLE attendance_day DROP COLUMN late_penalty_minor;
        ALTER TABLE attendance_policy_version
          DROP COLUMN late_penalty_amount_minor,
          DROP COLUMN late_penalty_type,
          DROP COLUMN late_penalty_mode;
        """
    )
