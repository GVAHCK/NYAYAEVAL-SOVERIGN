"""Auth migration removed for prototype demo."""

from alembic import op
import sqlalchemy as sa

revision = "002_auth"
down_revision = "001_initial"
branch_labels = None
depends_on = None

def upgrade() -> None:
    pass

def downgrade() -> None:
    pass
