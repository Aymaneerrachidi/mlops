from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0010_everyday"
down_revision = "0009_private_pilot"


def upgrade():
    op.add_column("users", sa.Column("preferences", JSONB(), nullable=False, server_default="{}"))
    op.add_column("users", sa.Column("community", sa.String(80)))
    op.add_column("users", sa.Column("device_token", sa.String(200)))
    op.add_column("carpool_trips", sa.Column("community", sa.String(80)))
    op.add_column("carpool_trips", sa.Column("series", sa.String(36)))
    op.add_column("rides", sa.Column("trusted", sa.String(36)))
    op.add_column("notifications", sa.Column("push_state", sa.String(24)))


def downgrade():
    for table, names in (("notifications", ["push_state"]), ("rides", ["trusted"]),
                         ("carpool_trips", ["series", "community"]),
                         ("users", ["preferences", "community", "device_token"])):
        for name in names:
            op.drop_column(table, name)
