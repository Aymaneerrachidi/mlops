"""One voluntary campus request per passenger."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0013_campus_request"
down_revision = "0012_demo_cards"


def upgrade():
    op.add_column("users", sa.Column("campus_request", JSONB(none_as_null=True), nullable=True))


def downgrade():
    op.drop_column("users", "campus_request")
