"""Remember which files must never be sent to the AI model. NULL means the file is not checked yet."""

from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("files", sa.Column("kept_private", sa.Boolean, nullable=True))


def downgrade() -> None:
    op.drop_column("files", "kept_private")
