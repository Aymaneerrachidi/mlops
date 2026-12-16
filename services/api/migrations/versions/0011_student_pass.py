from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0011_student_pass"
down_revision = "0010_everyday"


def upgrade():
    op.add_column("users", sa.Column("student_pass", JSONB()))
    op.add_column("users", sa.Column("student_proof", sa.Text()))
    op.add_column("carpool_trips", sa.Column("student_only", sa.Boolean(), nullable=False, server_default="false"))


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT EXISTS(SELECT 1 FROM carpool_trips WHERE student_only)")):
        raise RuntimeError("Cannot remove restrictions on student trips")
    op.drop_column("carpool_trips", "student_only")
    op.drop_column("users", "student_proof")
    op.drop_column("users", "student_pass")
