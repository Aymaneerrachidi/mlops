"""Store scoped model predictions and optional observed labels."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0007_model_monitoring"
down_revision = "0006_carpool_completion"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("model_predictions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("domain", sa.String(32), nullable=False),
        sa.Column("served_version", sa.String(80), nullable=False),
        sa.Column("source", sa.String(40), nullable=False),
        sa.Column("features", postgresql.JSONB(), nullable=False),
        sa.Column("predicted_minutes", sa.Numeric(12, 4), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("actual_minutes", sa.Numeric(12, 4), nullable=True),
        sa.Column("actual_kind", sa.String(20), nullable=True),
        sa.Column("actual_source_note", sa.String(240), nullable=True),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("predicted_minutes >= 0", name="ck_prediction_nonnegative"),
        sa.CheckConstraint("actual_minutes IS NULL OR actual_minutes > 0", name="ck_actual_positive"),
        sa.CheckConstraint("(actual_minutes IS NULL) = (actual_kind IS NULL)", name="ck_actual_kind_consistent"))
    op.create_index("ix_model_predictions_user_id", "model_predictions", ["user_id"])
    op.create_index("ix_model_predictions_created_at", "model_predictions", ["created_at"])


def downgrade():
    op.drop_index("ix_model_predictions_created_at", "model_predictions")
    op.drop_index("ix_model_predictions_user_id", "model_predictions")
    op.drop_table("model_predictions")
