"""Add pgvector embedding column, versioning metadata, and hybrid search indexes."""
from alembic import op
import sqlalchemy as sa

revision = "0003_rag_chunk_embeddings"
down_revision = "0002_shared_sources"
branch_labels = None
depends_on = None


def upgrade():
    dialect = op.get_bind().dialect.name

    op.add_column("chunks", sa.Column("embedding_dim", sa.Integer(), nullable=True))
    op.add_column("chunks", sa.Column("chunk_hash", sa.String(64), nullable=True))

    if dialect == "postgresql":
        from pgvector.sqlalchemy import Vector

        op.add_column("chunks", sa.Column("embedding", Vector(768), nullable=True))
        op.execute(
            "CREATE INDEX ix_chunks_embedding_hnsw "
            "ON chunks USING hnsw (embedding vector_cosine_ops) "
            "WITH (m = 16, ef_construction = 64)"
        )
        op.execute(
            "CREATE INDEX ix_chunks_text_fts "
            "ON chunks USING gin (to_tsvector('english', text))"
        )
    else:
        # SQLite test metadata only. Never run PG similarity SQL against this column.
        op.add_column("chunks", sa.Column("embedding", sa.JSON(), nullable=True))


def downgrade():
    dialect = op.get_bind().dialect.name

    if dialect == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_chunks_text_fts")
        op.execute("DROP INDEX IF EXISTS ix_chunks_embedding_hnsw")
    op.drop_column("chunks", "embedding")

    op.drop_column("chunks", "chunk_hash")
    op.drop_column("chunks", "embedding_dim")
