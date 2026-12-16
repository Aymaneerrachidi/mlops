"""Private profile images, ephemeral verification codes and simulated rides."""
from alembic import op
import sqlalchemy as sa

revision = "0012_demo_cards"
down_revision = "0011_student_pass"


def upgrade():
    op.add_column("users", sa.Column("avatar", sa.Text()))
    op.add_column("users", sa.Column("demo_key", sa.String(48), unique=True))
    op.add_column("rides", sa.Column("demo_mode", sa.String(16)))
    op.create_table("verification_cards",
        sa.Column("owner", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("purpose", sa.String(16), primary_key=True),
        sa.Column("digest", sa.String(64), nullable=False, unique=True),
        sa.Column("subject", sa.UUID()),
        sa.Column("expires", sa.DateTime(timezone=True), nullable=False))


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT EXISTS(SELECT FROM users WHERE avatar IS NOT NULL OR demo_key IS NOT NULL) OR EXISTS(SELECT FROM rides WHERE demo_mode IS NOT NULL)")):
        raise RuntimeError("Profile or demo records must be preserved")
    op.drop_table("verification_cards")
    op.drop_column("rides", "demo_mode")
    op.drop_column("users", "demo_key")
    op.drop_column("users", "avatar")
