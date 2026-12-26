# Alembic Migration Proposal: `0003_rag_chunk_embeddings`

**Status**: Proposed for review by Member 1 (do not apply to shared Supabase DB without approval).
**Current Alembic Head**: `0002_shared_sources`

---

## 1. Rationale & Design Decisions
- **Embedding Model**: `gemini-embedding-001` (Google Gemini REST `embedContent` / `batchEmbedContents`).
- **Dimension**: `768` (Matryoshka Representation Learning downscale from 3072, L2-normalized). Using `768` instead of `3072` reduces pgvector storage by 4x and fits comfortably inside pgvector's HNSW `2000`-dimension index limit.
- **Similarity Metric & Vector Index**: Cosine distance (`vector_cosine_ops`) with an **HNSW** index (`m = 16, ef_construction = 64`), which provides high recall without requiring pre-training data like IVFFlat.
- **Full-Text Search Index**: PostgreSQL `GIN` index over `to_tsvector('english', text)` for fast keyword retrieval.
- **Additional Versioning Metadata**:
  - `embedding` (`vector(768)`, `nullable=True` so un-embedded chunks can be persisted before batch embedding)
  - `embedding_dim` (`Integer`, `nullable=True`)
  - `chunk_hash` (`String(64)`, `nullable=True`) to detect text changes for incremental re-embedding.
- **SQLite Compatibility**: All PostgreSQL-specific DDL (`vector(768)`, HNSW index, GIN `to_tsvector` index) is guarded by `if op.get_bind().dialect.name == "postgresql":` matching `0001_core.py`.

---

## 2. Proposed Migration File (`backend/alembic/versions/0003_rag_chunk_embeddings.py`)

```python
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


def downgrade():
    dialect = op.get_bind().dialect.name

    if dialect == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_chunks_text_fts")
        op.execute("DROP INDEX IF EXISTS ix_chunks_embedding_hnsw")
        op.drop_column("chunks", "embedding")

    op.drop_column("chunks", "chunk_hash")
    op.drop_column("chunks", "embedding_dim")
```

---

## 3. Proposed Dependency & Config Additions (For Member 1 Review)
- `backend/requirements.txt`: add `pgvector>=0.3.6` (for `pgvector.sqlalchemy.Vector`).
- Optional `.env` variables (defaulting to `gemini-embedding-001` / `768`, reusing `LLM_API_KEY` or `GEMINI_API_KEY`):
  - `EMBEDDING_MODEL=gemini-embedding-001`
  - `EMBEDDING_DIMENSION=768`
