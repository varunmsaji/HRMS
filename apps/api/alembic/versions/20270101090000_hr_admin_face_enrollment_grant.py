"""Let the system HR_ADMIN role manage face enrollment in every company.

Revision ID: 20270101090000
Revises: 20261227090000

`20261005090000_face_attendance` granted `ATTENDANCE.FACE_ENROLLMENT_MANAGE` to the HR_ADMIN roles
that existed then, but `OrganisationService.register_company` did not, so in companies registered
afterwards HR could not approve face photos and was not told about them. New companies now get the
grant at registration; this backfills the companies in between.

Additive data migration, no DDL and no database GRANT: only rows in `role_permission`, only for the
system `HR_ADMIN` role (`is_system`, not deleted), at COMPANY scope (the RBAC service narrows an HR
administrator to the branches assigned to them). Safe to run twice: a role that already holds the
code keeps its existing scope (ON CONFLICT DO NOTHING).

Downgrade deliberately changes nothing. `role_permission` does not record where a row came from, so
the rows added here cannot be told apart from those of `20261005090000`, of registration, or added
by hand, and deleting by code would take face approval away from HR in companies that already had
it. Downgrading past `20261005090000` removes the permission with all its grants.
"""

from alembic import op

revision = "20270101090000"
down_revision = "20261227090000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO role_permission (role_id, permission_id, data_scope)
        SELECT r.id, p.id, 'COMPANY'
        FROM role r
        JOIN permission p ON p.code = 'ATTENDANCE.FACE_ENROLLMENT_MANAGE'
        WHERE r.code = 'HR_ADMIN' AND r.is_system AND r.deleted_at IS NULL
        ON CONFLICT (role_id, permission_id) DO NOTHING;
        """
    )


def downgrade() -> None:
    """Keeps the grants: see the module docstring."""
