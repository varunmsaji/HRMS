"""A separate permission for assigning employees' workplaces.

Revision ID: 20261225090000
Revises: 20261224090000

`ATTENDANCE.WORKPLACE_ASSIGN` replaces `ATTENDANCE.POLICY_MANAGE` on the workplace endpoints, so HR
can assign sites without being able to change attendance policies. Granted to:

* every role that holds `ATTENDANCE.POLICY_MANAGE` today, at the same scope, so nobody loses the
  access they have;
* the system `COMPANY_ADMIN` and `HR_ADMIN` roles at COMPANY scope (the RBAC service narrows an HR
  administrator to the branches assigned to them).

New tenants get the same from `OrganisationService.register_company`. No DDL. Idempotent: a role that
already holds the code keeps its scope. Downgrade removes the permission and all its grants.
"""

from alembic import op

revision = "20261225090000"
down_revision = "20261224090000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO permission (id, code, domain, description)
        VALUES (gen_random_uuid(), 'ATTENDANCE.WORKPLACE_ASSIGN', 'ATTENDANCE',
                'Assign the approved workplaces employees may punch at')
        ON CONFLICT (code) DO NOTHING;
        """
    )
    op.execute(
        """
        INSERT INTO role_permission (role_id, permission_id, data_scope)
        SELECT held.role_id, new.id, held.data_scope
        FROM role_permission held
        JOIN permission policy
          ON policy.id = held.permission_id AND policy.code = 'ATTENDANCE.POLICY_MANAGE'
        JOIN permission new ON new.code = 'ATTENDANCE.WORKPLACE_ASSIGN'
        ON CONFLICT (role_id, permission_id) DO NOTHING;
        """
    )
    op.execute(
        """
        INSERT INTO role_permission (role_id, permission_id, data_scope)
        SELECT r.id, p.id, 'COMPANY'
        FROM role r
        JOIN permission p ON p.code = 'ATTENDANCE.WORKPLACE_ASSIGN'
        WHERE r.code IN ('COMPANY_ADMIN', 'HR_ADMIN') AND r.is_system AND r.deleted_at IS NULL
        ON CONFLICT (role_id, permission_id) DO NOTHING;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE FROM role_permission
        WHERE permission_id IN
          (SELECT id FROM permission WHERE code = 'ATTENDANCE.WORKPLACE_ASSIGN');
        """
    )
    op.execute("DELETE FROM permission WHERE code = 'ATTENDANCE.WORKPLACE_ASSIGN';")
