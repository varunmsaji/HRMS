"""Platform admin role: `ADMIN` (runs the platform) vs `SUPER_ADMIN` (also sees logs and errors).

`platform_admin.role` is `ADMIN` or `SUPER_ADMIN`. Accounts that exist when this runs are the
builders' own, so they are promoted to `SUPER_ADMIN` and keep exactly the access they have today.
The column default stays `ADMIN`: any account created afterwards is least-privilege unless a super
admin (or the bootstrap script) says otherwise.

Reversible: the downgrade drops the column.

Revision ID: 20261208090000
Revises: 20261126090000
"""

from alembic import op

revision = "20261208090000"
down_revision = "20261126090000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE platform_admin
          ADD COLUMN role VARCHAR(20) NOT NULL DEFAULT 'ADMIN'
          CONSTRAINT platform_admin_role_check CHECK (role IN ('ADMIN','SUPER_ADMIN'));
        UPDATE platform_admin SET role = 'SUPER_ADMIN';
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE platform_admin DROP COLUMN role")
