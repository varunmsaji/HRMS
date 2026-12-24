"""Record on each punch the workplace it was made at.

Revision ID: 20261223100000
Revises: 20261223090000

Until now the workplace of a geofenced punch was only in `geofence_attempt`, which is purged after
`GEOFENCE_ATTEMPT_RETENTION_DAYS`. Additive: `punch` gains two nullable columns, both set or both
NULL.

* `workplace_branch_id` - the branch whose geofence the punch was INSIDE. Composite FK, so a
  punch can never name another company's branch.
* `workplace_name` - that branch's name at the moment of the punch, so renaming the branch later
  does not rewrite history.

Backfill: punches whose recorded evaluation was INSIDE take that workplace (with its current name;
the earlier one was not kept). `row_security = off` makes the backfill see every tenant's rows (it
fails, never silently skips, if the migration role is subject to RLS). Downgrade drops both columns.
"""

from alembic import op

revision = "20261223100000"
down_revision = "20261223090000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        SET LOCAL row_security = off;

        ALTER TABLE punch
          ADD COLUMN IF NOT EXISTS workplace_branch_id UUID,
          ADD COLUMN IF NOT EXISTS workplace_name VARCHAR(200);

        UPDATE punch p
        SET workplace_branch_id = b.id, workplace_name = b.name
        FROM geofence_attempt a
        JOIN branch b ON b.id = a.branch_id AND b.company_id = a.company_id
        WHERE a.punch_id = p.id AND a.company_id = p.company_id
          AND a.accepted AND a.outcome = 'INSIDE';

        ALTER TABLE punch
          ADD CONSTRAINT punch_workplace_branch_fkey
            FOREIGN KEY (company_id, workplace_branch_id)
            REFERENCES branch (company_id, id) ON DELETE RESTRICT,
          ADD CONSTRAINT punch_workplace_pair_check
            CHECK ((workplace_branch_id IS NULL) = (workplace_name IS NULL));

        SET LOCAL row_security = on;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE punch
          DROP CONSTRAINT IF EXISTS punch_workplace_pair_check,
          DROP CONSTRAINT IF EXISTS punch_workplace_branch_fkey,
          DROP COLUMN IF EXISTS workplace_name,
          DROP COLUMN IF EXISTS workplace_branch_id;
        """
    )
