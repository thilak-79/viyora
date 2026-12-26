"""Tests for Gemini embedding generation, validation, retries, and incremental reuse."""

import math
from unittest.mock import MagicMock

import httpx
import pytest

from app.rag.embeddings import (
    DEFAULT_EMBEDDING_DIMENSION,
    DEFAULT_EMBEDDING_MODEL,
    EmbeddingConfig,
    EmbeddingServiceError,
    GeminiEmbeddingClient,
    content_sha256,
    embed_chunks_incremental,
    needs_reembedding,
    validate_and_normalize_vector,
)


def _unit_vec(dim: int = 8, hot_idx: int = 0) -> list[float]:
    v = [0.1] * dim
    v[hot_idx] = 2.0
    return v


def test_single_and_query_embedding_normalized():
    raw = _unit_vec(8, 0)
    seen_payloads = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json
        body = json.loads(request.content.decode("utf-8"))
        seen_payloads.append((str(request.url), body))
        return httpx.Response(200, json={"embedding": {"values": raw}})

    client = GeminiEmbeddingClient(
        EmbeddingConfig(api_key="test-key", dimension=8),
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    doc_vec = client.embed_text("SME loan up to Rs. 5 Million")
    qry_vec = client.embed_query("bakery loan Sri Lanka")

    assert len(doc_vec) == 8
    assert math.isclose(math.sqrt(sum(x * x for x in doc_vec)), 1.0, rel_tol=1e-6)
    assert seen_payloads[0][1]["taskType"] == "RETRIEVAL_DOCUMENT"
    assert seen_payloads[1][1]["taskType"] == "RETRIEVAL_QUERY"
    assert len(qry_vec) == 8


def test_batch_embedding_behavior():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json
        body = json.loads(request.content.decode("utf-8"))
        calls.append(len(body["requests"]))
        return httpx.Response(
            200,
            json={"embeddings": [{"values": _unit_vec(8, i % 8)} for i in range(len(body["requests"]))]},
        )

    client = GeminiEmbeddingClient(
        EmbeddingConfig(api_key="test-key", dimension=8, batch_size=2),
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    vecs = client.embed_documents_batch(["chunk 1", "chunk 2", "chunk 3"])
    assert len(vecs) == 3
    assert calls == [2, 1]


def test_dimension_validation_and_invalid_vector_rejection():
    with pytest.raises(EmbeddingServiceError, match="Expected embedding dimension"):
        validate_and_normalize_vector([0.1, 0.2], expected_dimension=8)
    with pytest.raises(EmbeddingServiceError, match="non-finite"):
        validate_and_normalize_vector([0.1, float("nan"), 0.2, 0.3], expected_dimension=4)
    with pytest.raises(EmbeddingServiceError, match="non-finite"):
        validate_and_normalize_vector([True, 0.1, 0.2, 0.3], expected_dimension=4)
    with pytest.raises(EmbeddingServiceError, match="zero norm"):
        validate_and_normalize_vector([0.0, 0.0, 0.0, 0.0], expected_dimension=4)


def test_timeout_rate_limit_and_service_failure():
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout", request=request)

    c_timeout = GeminiEmbeddingClient(
        EmbeddingConfig(api_key="k", dimension=4, max_retries=2),
        client=httpx.Client(transport=httpx.MockTransport(timeout_handler)),
    )
    with pytest.raises(EmbeddingServiceError, match="Failed|failed"):
        c_timeout.embed_text("hello")

    def rate_limit_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "0"}, json={"error": "quota"})

    c_429 = GeminiEmbeddingClient(
        EmbeddingConfig(api_key="k", dimension=4, max_retries=2),
        client=httpx.Client(transport=httpx.MockTransport(rate_limit_handler)),
    )
    with pytest.raises(EmbeddingServiceError, match="429"):
        c_429.embed_text("hello")

    def bad_status_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": "bad request"})

    c_400 = GeminiEmbeddingClient(
        EmbeddingConfig(api_key="k", dimension=4, max_retries=2),
        client=httpx.Client(transport=httpx.MockTransport(bad_status_handler)),
    )
    with pytest.raises(EmbeddingServiceError, match="HTTP 400"):
        c_400.embed_text("hello")


def test_incremental_reuse_and_reembedding_on_changes():
    assert not needs_reembedding(
        existing_embedding=[0.5, 0.5, 0.5, 0.5],
        existing_model=DEFAULT_EMBEDDING_MODEL,
        existing_hash=content_sha256("unchanged text"),
        current_text="unchanged text",
        target_model=DEFAULT_EMBEDDING_MODEL,
        target_dimension=4,
    )
    assert needs_reembedding(
        existing_embedding=[0.5, 0.5, 0.5, 0.5],
        existing_model=DEFAULT_EMBEDDING_MODEL,
        existing_hash=content_sha256("old text"),
        current_text="new text",
        target_model=DEFAULT_EMBEDDING_MODEL,
        target_dimension=4,
    )
    assert needs_reembedding(
        existing_embedding=[0.5, 0.5, 0.5, 0.5],
        existing_model="old-model",
        existing_hash=content_sha256("same"),
        current_text="same",
        target_model=DEFAULT_EMBEDDING_MODEL,
        target_dimension=4,
    )

    embedded_texts = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json
        body = json.loads(request.content.decode("utf-8"))
        for r in body["requests"]:
            embedded_texts.append(r["content"]["parts"][0]["text"])
        return httpx.Response(
            200,
            json={"embeddings": [{"values": _unit_vec(4, 0)} for _ in body["requests"]]},
        )

    client = GeminiEmbeddingClient(
        EmbeddingConfig(api_key="k", dimension=4),
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    chunks = [
        {"chunk_id": "c1", "text": "keep me"},
        {"chunk_id": "c2", "text": "updated text"},
    ]
    existing = {
        "c1": {
            "embedding": [0.5, 0.5, 0.5, 0.5],
            "embedding_model": DEFAULT_EMBEDDING_MODEL,
            "chunk_hash": content_sha256("keep me"),
        },
        "c2": {
            "embedding": [0.5, 0.5, 0.5, 0.5],
            "embedding_model": DEFAULT_EMBEDDING_MODEL,
            "chunk_hash": content_sha256("old text"),
        },
    }
    result = embed_chunks_incremental(chunks, existing, client)
    assert result["c1"] == [0.5, 0.5, 0.5, 0.5]
    assert embedded_texts == ["updated text"]
    assert DEFAULT_EMBEDDING_DIMENSION == 768
