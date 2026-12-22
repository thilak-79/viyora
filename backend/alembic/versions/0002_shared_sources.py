"""Shared document metadata. RAG owner must add model-specific vector index migration."""
from alembic import op
import sqlalchemy as sa
revision = "0002_shared_sources"
down_revision = "0001_core"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("sources",
        sa.Column("source_id",sa.String(128),primary_key=True),
        sa.Column("canonical_url",sa.Text,nullable=False),
        sa.Column("title",sa.Text,nullable=False),
        sa.Column("publisher",sa.String(200),nullable=False),
        sa.Column("sha256",sa.String(64),nullable=False),
        sa.Column("retrieved_at",sa.DateTime(timezone=True),nullable=False),
        sa.Column("effective_date",sa.DateTime(timezone=True),nullable=True),
        sa.Column("status",sa.String(30),nullable=False),
        sa.Column("file_type",sa.String(30),nullable=True),
        sa.UniqueConstraint("canonical_url","sha256",name="uq_source_version"))
    op.create_table("chunks",
        sa.Column("chunk_id",sa.String(128),primary_key=True),
        sa.Column("source_id",sa.String(128),sa.ForeignKey("sources.source_id"),nullable=False),
        sa.Column("page",sa.Integer,nullable=True),
        sa.Column("section",sa.Text,nullable=True),
        sa.Column("chunk_index",sa.Integer,nullable=False),
        sa.Column("text",sa.Text,nullable=False),
        sa.Column("embedding_model",sa.String(200),nullable=True),
        sa.UniqueConstraint("source_id","chunk_index",name="uq_source_chunk"))
    op.create_index("ix_chunks_source_id","chunks",["source_id"])
    op.create_table("opportunities",
        sa.Column("opportunity_id",sa.String(128),primary_key=True),
        sa.Column("source_id",sa.String(128),sa.ForeignKey("sources.source_id"),nullable=False),
        sa.Column("type",sa.String(10),nullable=False),
        sa.Column("title",sa.Text,nullable=False),
        sa.Column("provider",sa.String(200),nullable=False),
        sa.Column("state",sa.String(15),nullable=False),
        sa.Column("deadline_at",sa.DateTime(timezone=True),nullable=True),
        sa.Column("terms",sa.JSON,nullable=True))
    op.create_table("rules",
        sa.Column("rule_id",sa.String(128),primary_key=True),
        sa.Column("opportunity_id",sa.String(128),sa.ForeignKey("opportunities.opportunity_id"),nullable=False),
        sa.Column("field",sa.String(200),nullable=False),
        sa.Column("operator",sa.String(30),nullable=False),
        sa.Column("expected",sa.JSON,nullable=True),
        sa.Column("mandatory",sa.Boolean,nullable=False))
    op.create_table("evidence",
        sa.Column("evidence_id",sa.String(128),primary_key=True),
        sa.Column("source_id",sa.String(128),sa.ForeignKey("sources.source_id"),nullable=False),
        sa.Column("chunk_id",sa.String(128),sa.ForeignKey("chunks.chunk_id"),nullable=True),
        sa.Column("page",sa.Integer,nullable=True),
        sa.Column("section",sa.Text,nullable=True),
        sa.Column("quote",sa.Text,nullable=False),
        sa.Column("retrieved_at",sa.DateTime(timezone=True),nullable=False))
    op.create_table("rule_evidence",
        sa.Column("rule_id",sa.String(128),sa.ForeignKey("rules.rule_id"),primary_key=True),
        sa.Column("evidence_id",sa.String(128),sa.ForeignKey("evidence.evidence_id"),primary_key=True))
    op.create_table("readiness_sources",
        sa.Column("step_id",sa.String(128),primary_key=True),
        sa.Column("source_id",sa.String(128),sa.ForeignKey("sources.source_id"),nullable=False),
        sa.Column("applicability",sa.JSON,nullable=True),
        sa.Column("action",sa.Text,nullable=False),
        sa.Column("last_verified_at",sa.DateTime(timezone=True),nullable=True))
    op.create_table("competitor_records",
        sa.Column("record_id",sa.String(128),primary_key=True),
        sa.Column("external_id",sa.String(200),nullable=True),
        sa.Column("name",sa.String(200),nullable=False),
        sa.Column("category",sa.String(200),nullable=False),
        sa.Column("lat",sa.Float,nullable=False),
        sa.Column("lon",sa.Float,nullable=False),
        sa.Column("source_url",sa.Text,nullable=False),
        sa.Column("retrieved_at",sa.DateTime(timezone=True),nullable=False))

def downgrade():
    for table in ["competitor_records","readiness_sources","rule_evidence","evidence","rules","opportunities","chunks","sources"]:
        op.drop_table(table)
