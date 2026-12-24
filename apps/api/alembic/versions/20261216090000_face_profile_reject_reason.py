"""Face enrollment rejection reason.

`employee_face_profile.review_reason_code` records why HR turned an enrollment down (BLURRY,
POOR_LIGHT, NOT_SAME_PERSON, FACE_COVERED or OTHER, validated by the API), so the employee's app
can show a matching capture tip. NULL means no reason was given, so every existing row keeps
behaving exactly as before. No backfill.

Reversible: the downgrade drops the column.

Revision ID: 20261216090000
Revises: 20261215090000
"""

from alembic import op

revision = "20261216090000"
down_revision = "20261215090000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE employee_face_profile ADD COLUMN review_reason_code VARCHAR(32)")


def downgrade() -> None:
    op.execute("ALTER TABLE employee_face_profile DROP COLUMN review_reason_code")
