from sqlalchemy import String, JSON, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from datetime import datetime, timezone

def utcnow():
    return datetime.now(timezone.utc)

class Base(DeclarativeBase):
    pass

class ProfileRow(Base):
    __tablename__ = "profiles"
    profile_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner_hash: Mapped[str] = mapped_column(String(64), index=True)
    facts: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

class RunRow(Base):
    __tablename__ = "assessment_runs"
    __table_args__ = (UniqueConstraint("owner_hash", "idempotency_key", name="uq_owner_idempotency"),)
    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner_hash: Mapped[str] = mapped_column(String(64), index=True)
    profile_id: Mapped[str] = mapped_column(ForeignKey("profiles.profile_id"), index=True)
    profile_snapshot: Mapped[dict] = mapped_column(JSON)
    scenario: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    state: Mapped[str] = mapped_column(String(20), index=True)
    data_mode: Mapped[str] = mapped_column(String(10))
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    request_hash: Mapped[str] = mapped_column(String(64))
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

from sqlalchemy import Table, Column, Text, Integer, Boolean, Float, Index, text
from pgvector.sqlalchemy import Vector

sources = Table("sources", Base.metadata,
    Column("source_id",String(128),primary_key=True),
    Column("canonical_url",Text,nullable=False),Column("title",Text,nullable=False),
    Column("publisher",String(200),nullable=False),Column("sha256",String(64),nullable=False),
    Column("retrieved_at",DateTime(timezone=True),nullable=False),
    Column("effective_date",DateTime(timezone=True)),Column("status",String(30),nullable=False),
    Column("file_type",String(30)),UniqueConstraint("canonical_url","sha256",name="uq_source_version"))
chunks = Table("chunks",Base.metadata,Column("chunk_id",String(128),primary_key=True),
    Column("source_id",String(128),ForeignKey("sources.source_id"),nullable=False,index=True),
    Column("page",Integer),Column("section",Text),Column("chunk_index",Integer,nullable=False),
    Column("text",Text,nullable=False),Column("embedding_model",String(200)),
    Column("embedding_dim", Integer),
    Column("chunk_hash", String(64)),
    Column("embedding", Vector(768).with_variant(JSON(none_as_null=True), "sqlite")),
    UniqueConstraint("source_id","chunk_index",name="uq_source_chunk"))
Index("ix_chunks_embedding_hnsw", chunks.c.embedding,
      postgresql_using="hnsw", postgresql_ops={"embedding": "vector_cosine_ops"},
      postgresql_with={"m": 16, "ef_construction": 64},
      info={"postgresql_only": True}).ddl_if(dialect="postgresql")
chunks.append_constraint(Index("ix_chunks_text_fts", text("to_tsvector('english'::regconfig, text)"),
      postgresql_using="gin", info={"postgresql_only": True}).ddl_if(dialect="postgresql"))
opportunities = Table("opportunities",Base.metadata,Column("opportunity_id",String(128),primary_key=True),
    Column("source_id",String(128),ForeignKey("sources.source_id"),nullable=False),
    Column("type",String(10),nullable=False),Column("title",Text,nullable=False),
    Column("provider",String(200),nullable=False),Column("state",String(15),nullable=False),
    Column("deadline_at",DateTime(timezone=True)),Column("terms",JSON))
rules = Table("rules",Base.metadata,Column("rule_id",String(128),primary_key=True),
    Column("opportunity_id",String(128),ForeignKey("opportunities.opportunity_id"),nullable=False),
    Column("field",String(200),nullable=False),Column("operator",String(30),nullable=False),
    Column("expected",JSON),Column("mandatory",Boolean,nullable=False))
evidence = Table("evidence",Base.metadata,Column("evidence_id",String(128),primary_key=True),
    Column("source_id",String(128),ForeignKey("sources.source_id"),nullable=False),
    Column("chunk_id",String(128),ForeignKey("chunks.chunk_id")),Column("page",Integer),
    Column("section",Text),Column("quote",Text,nullable=False),
    Column("retrieved_at",DateTime(timezone=True),nullable=False))
rule_evidence = Table("rule_evidence",Base.metadata,
    Column("rule_id",String(128),ForeignKey("rules.rule_id"),primary_key=True),
    Column("evidence_id",String(128),ForeignKey("evidence.evidence_id"),primary_key=True))
readiness_sources=Table("readiness_sources",Base.metadata,Column("step_id",String(128),primary_key=True),
    Column("source_id",String(128),ForeignKey("sources.source_id"),nullable=False),
    Column("applicability",JSON),Column("action",Text,nullable=False),Column("last_verified_at",DateTime(timezone=True)))
competitor_records=Table("competitor_records",Base.metadata,Column("record_id",String(128),primary_key=True),
    Column("external_id",String(200)),Column("name",String(200),nullable=False),
    Column("category",String(200),nullable=False),Column("lat",Float,nullable=False),
    Column("lon",Float,nullable=False),Column("source_url",Text,nullable=False),
    Column("retrieved_at",DateTime(timezone=True),nullable=False))
