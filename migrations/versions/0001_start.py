"""Создать таблицы экспериментов и предсказаний."""

from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None


def upgrade():
    op.create_table(
        "experiments",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("method", sa.String, nullable=False),
        sa.Column("c", sa.Float, nullable=False),
        sa.Column("dataset_version", sa.String, nullable=False),
        sa.Column("status", sa.String, nullable=False),
        sa.Column("macro_f1", sa.Float, nullable=False),
        sa.Column("accuracy", sa.Float, nullable=False),
        sa.Column("weighted_f1", sa.Float, nullable=False),
        sa.UniqueConstraint("method", "c", name="unique_config"),
    )
    op.create_table(
        "predictions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("experiment_id", sa.Integer, sa.ForeignKey("experiments.id"), nullable=False),
        sa.Column("question", sa.String, nullable=False),
        sa.Column("label", sa.String, nullable=False),
        sa.Column("confidence", sa.Float, nullable=False),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now(), nullable=False),
    )


def downgrade():
    op.drop_table("predictions")
    op.drop_table("experiments")
