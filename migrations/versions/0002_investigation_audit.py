"""Persist completed investigations and their input evidence."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE investigation_audit (
            investigation_id uuid PRIMARY KEY,
            created_at timestamptz NOT NULL DEFAULT now(),
            report jsonb NOT NULL CHECK (jsonb_typeof(report) = 'object')
        )
    """)


def downgrade() -> None:
    op.drop_table("investigation_audit")
