"""Profiles and durable assessment snapshots; other owners extend schema."""
from alembic import op
import sqlalchemy as sa
revision = "0001_core"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table("profiles",
        sa.Column("profile_id", sa.String(36), primary_key=True),
        sa.Column("owner_hash", sa.String(64), nullable=False),
        sa.Column("facts", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_profiles_owner_hash", "profiles", ["owner_hash"])
    op.create_table("assessment_runs",
        sa.Column("run_id", sa.String(36), primary_key=True),
        sa.Column("owner_hash", sa.String(64), nullable=False),
        sa.Column("profile_id", sa.String(36), sa.ForeignKey("profiles.profile_id"), nullable=False),
        sa.Column("profile_snapshot", sa.JSON(), nullable=False),
        sa.Column("scenario", sa.JSON(), nullable=True),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("data_mode", sa.String(10), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=True),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("result", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("owner_hash", "idempotency_key", name="uq_owner_idempotency"))
    for col in ("owner_hash", "profile_id", "state"):
        op.create_index(f"ix_assessment_runs_{col}", "assessment_runs", [col])

def downgrade():
    op.drop_table("assessment_runs")
    op.drop_table("profiles")
    # Do not remove vector: other database consumers may need it.
