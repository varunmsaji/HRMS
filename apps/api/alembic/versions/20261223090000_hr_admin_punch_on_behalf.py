"""Let the system HR_ADMIN role add and change other employees' punches.

Revision ID: 20261223090000
Revises: 20261216090000

HR enters a missing punch (`ATTENDANCE.PUNCH_ON_BEHALF`) and corrects a wrong one by raising a
correction for the employee (`ATTENDANCE.REGULARIZATION_REQUEST_ON_BEHALF`). New tenants get both
from `OrganisationService.register_company`; this backfills tenants that already exist.

Additive data migration, no DDL and no database GRANT: only rows in `role_permission`, only for the
system `HR_ADMIN` role (`is_system`, not deleted), at COMPANY scope (an HR administrator limited to
branches stays limited: the RBAC service narrows the scope). A role that already holds one of the
codes keeps its existing scope (ON CONFLICT DO NOTHING). Downgrade removes COMPANY-scope grants of
exactly these codes from system HR_ADMIN roles (including any added by hand earlier).
"""

from alembic import op

revision = "20261223090000"
down_revision = "20261216090000"
branch_labels = None
depends_on = None

_CODES = "('ATTENDANCE.PUNCH_ON_BEHALF', 'ATTENDANCE.REGULARIZATION_REQUEST_ON_BEHALF')"


def upgrade() -> None:
    op.execute(
        f"""
        INSERT INTO role_permission (role_id, permission_id, data_scope)
        SELECT r.id, p.id, 'COMPANY'
        FROM role r
        JOIN permission p ON p.code IN {_CODES}
        WHERE r.code = 'HR_ADMIN' AND r.is_system AND r.deleted_at IS NULL
        ON CONFLICT (role_id, permission_id) DO NOTHING;
        """
    )


def downgrade() -> None:
    op.execute(
        f"""
        DELETE FROM role_permission rp
        USING role r, permission p
        WHERE rp.role_id = r.id AND rp.permission_id = p.id
          AND r.code = 'HR_ADMIN' AND r.is_system AND rp.data_scope = 'COMPANY'
          AND p.code IN {_CODES};
        """
    )
