from alembic import op
import sqlalchemy as sa

revision = "0009_private_pilot"
down_revision = "0008_mobility"


def upgrade():
    op.create_table(
        "pilot_invitations",
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("allows_driver", sa.Boolean(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True)),
    )


def downgrade():
    op.drop_table("pilot_invitations")
