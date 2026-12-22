from unittest.mock import MagicMock
import pytest
from app.deployment import verify_deployment, expected_heads
from app.db.models import Base

def mock_engine(*, rls=True, heads=None, pgvector=True):
    engine = MagicMock()
    engine.dialect.name = "postgresql"
    conn = engine.connect.return_value.__enter__.return_value
    tables = MagicMock()
    tables.all.return_value = [(name, rls) for name in set(Base.metadata.tables)|{"alembic_version"}]
    versions = MagicMock()
    versions.scalars.return_value = list(expected_heads() if heads is None else heads)
    extension = MagicMock()
    extension.scalar.return_value = pgvector
    conn.execute.side_effect = [tables, versions, extension]
    return engine

def test_deployment_preflight_accepts_valid_schema():
    verify_deployment(mock_engine())

@pytest.mark.parametrize("kwargs", [{"rls":False},{"heads":{"different"}},{"pgvector":False}])
def test_deployment_preflight_rejects_invalid_schema(kwargs):
    with pytest.raises(RuntimeError):
        verify_deployment(mock_engine(**kwargs))
