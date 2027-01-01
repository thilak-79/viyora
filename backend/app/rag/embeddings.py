"""Gemini embedding client and incremental chunk embedding helpers for Module 3.

Uses the official Google Gemini native REST `embedContent` and
`batchEmbedContents` endpoints with `gemini-embedding-001` (Matryoshka
Representation Learning, default 768 dimensions with L2 normalization).
Never hardcodes API keys and never fabricates fallback/random vectors.
"""

from __future__ import annotations

import hashlib
import logging
import math
from urllib.parse import urlsplit
import time
from dataclasses import dataclass
from typing import Iterable, Sequence

import httpx

from app.config import Settings

logger = logging.getLogger(__name__)

DEFAULT_EMBEDDING_MODEL = "gemini-embedding-001"
DEFAULT_EMBEDDING_DIMENSION = 768
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_BATCH_SIZE = 32


class EmbeddingServiceError(RuntimeError):
    """Raised when Gemini embedding generation fails or returns invalid vectors."""


@dataclass(frozen=True)
class EmbeddingConfig:
    """Configuration for Gemini embeddings (separate from chat completion settings)."""

    api_key: str
    model: str = DEFAULT_EMBEDDING_MODEL
    dimension: int = DEFAULT_EMBEDDING_DIMENSION
    base_url: str = GEMINI_API_BASE
    timeout_seconds: float = 20.0
    max_retries: int = 2
    batch_size: int = DEFAULT_BATCH_SIZE

    @classmethod
    def from_settings(cls, settings: Settings) -> "EmbeddingConfig":
        """Build embedding config from Settings or GEMINI_API_KEY env var."""
        # Never forward an unrelated chat provider credential to the embedding provider.
        api_key = settings.gemini_api_key.get_secret_value()
        endpoint = urlsplit(settings.llm_base_url)
        if not api_key and (endpoint.scheme, endpoint.hostname) == ("https", "generativelanguage.googleapis.com"):
            api_key = settings.llm_api_key.get_secret_value()
        model = settings.embedding_model.strip() or DEFAULT_EMBEDDING_MODEL
        dim = settings.embedding_dimension
        return cls(
            api_key=api_key,
            model=model,
            dimension=dim,
            timeout_seconds=max(float(settings.llm_timeout_seconds), 10.0),
        )


def validate_and_normalize_vector(
    values: Sequence[float],
    expected_dimension: int,
    *,
    normalize: bool = True,
) -> list[float]:
    """Validate finite numeric values, dimension, and optionally L2-normalize."""
    if not isinstance(values, (list, tuple)) or len(values) != expected_dimension:
        got = len(values) if isinstance(values, (list, tuple)) else type(values).__name__
        raise EmbeddingServiceError(
            f"Expected embedding dimension {expected_dimension}, got {got}"
        )

    floats: list[float] = []
    for val in values:
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
            raise EmbeddingServiceError("Embedding vector contains non-finite or non-numeric value")
        floats.append(float(val))

    norm = math.sqrt(sum(v * v for v in floats))
    if norm == 0.0 or not math.isfinite(norm):
        raise EmbeddingServiceError("Embedding vector has zero norm")

    if normalize:
        return [v / norm for v in floats]
    return floats


def content_sha256(text: str) -> str:
    """Return SHA-256 hex digest of chunk text for re-embedding change detection."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def needs_reembedding(
    *,
    existing_embedding: Sequence[float] | None,
    existing_model: str | None,
    existing_hash: str | None,
    current_text: str,
    target_model: str,
    target_dimension: int,
) -> bool:
    """Return True if a chunk has no valid embedding or its content/model/dim changed."""
    if existing_embedding is None:
        return True
    if len(existing_embedding) != target_dimension:
        return True
    if existing_model != target_model:
        return True
    if existing_hash != content_sha256(current_text):
        return True
    return False


class GeminiEmbeddingClient:
    """HTTP client for Google Gemini `embedContent` and `batchEmbedContents`."""

    def __init__(
        self,
        config: EmbeddingConfig,
        *,
        client: httpx.Client | None = None,
    ) -> None:
        if not config.api_key:
            raise EmbeddingServiceError("Gemini API key is not configured for embeddings")
        if config.dimension <= 0:
            raise ValueError("Embedding dimension must be positive")
        if config.max_retries < 1:
            raise ValueError("max_retries must be >= 1")
        self.config = config
        self._client = client

    def _model_resource(self) -> str:
        model = self.config.model
        return model if model.startswith("models/") else f"models/{model}"

    def _post_json(self, path: str, payload: dict) -> dict:
        url = f"{self.config.base_url.rstrip('/')}/{path.lstrip('/')}"
        headers = {
            "x-goog-api-key": self.config.api_key,
            "Content-Type": "application/json",
        }
        own_client = self._client is None
        active = self._client or httpx.Client(timeout=httpx.Timeout(self.config.timeout_seconds))
        last_exc: Exception | None = None

        try:
            for attempt in range(self.config.max_retries):
                try:
                    resp = active.post(url, headers=headers, json=payload)
                    resp.raise_for_status()
                    return resp.json()
                except (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.ConnectError) as exc:
                    last_exc = exc
                    logger.warning(
                        "Transient Gemini embedding error (%s) [attempt %d/%d]",
                        type(exc).__name__,
                        attempt + 1,
                        self.config.max_retries,
                    )
                except httpx.HTTPStatusError as exc:
                    last_exc = exc
                    status = exc.response.status_code
                    if status == 429 or status in (502, 503, 504):
                        if attempt + 1 < self.config.max_retries:
                            retry_after = exc.response.headers.get("Retry-After")
                            delay = min(float(retry_after), 5.0) if retry_after and retry_after.isdigit() else 0.25
                            time.sleep(delay)
                            continue
                        if status == 429:
                            raise EmbeddingServiceError("Gemini embedding rate limit exceeded (HTTP 429)") from exc
                    raise EmbeddingServiceError(f"Gemini embedding HTTP {status}") from exc
                except httpx.HTTPError as exc:
                    raise EmbeddingServiceError(f"Gemini embedding transport error: {exc}") from exc
            raise EmbeddingServiceError(
                f"Gemini embedding failed after {self.config.max_retries} attempts: {last_exc}"
            ) from last_exc
        finally:
            if own_client:
                active.close()

    def embed_text(self, text: str, *, task_type: str = "RETRIEVAL_DOCUMENT") -> list[float]:
        """Generate a validated, L2-normalized embedding for one document or query."""
        cleaned = text.strip()
        if not cleaned:
            raise EmbeddingServiceError("Cannot embed empty text")

        model_res = self._model_resource()
        payload = {
            "model": model_res,
            "content": {"parts": [{"text": cleaned}]},
            "taskType": task_type,
            "outputDimensionality": self.config.dimension,
        }
        data = self._post_json(f"{model_res}:embedContent", payload)
        values = (data.get("embedding") or {}).get("values")
        if values is None:
            raise EmbeddingServiceError("Gemini embedContent response missing embedding.values")
        return validate_and_normalize_vector(
            values,
            self.config.dimension,
            normalize=self.config.dimension < 3072,
        )

    def embed_query(self, query: str) -> list[float]:
        """Generate a query embedding using taskType=RETRIEVAL_QUERY."""
        return self.embed_text(query, task_type="RETRIEVAL_QUERY")

    def embed_documents_batch(self, texts: Sequence[str]) -> list[list[float]]:
        """Generate document embeddings in batches using `batchEmbedContents`."""
        if not texts:
            return []
        for t in texts:
            if not t.strip():
                raise EmbeddingServiceError("Batch contains empty text")

        model_res = self._model_resource()
        results: list[list[float]] = []
        batch_size = max(1, self.config.batch_size)
        normalize = self.config.dimension < 3072

        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            requests = [
                {
                    "model": model_res,
                    "content": {"parts": [{"text": item.strip()}]},
                    "taskType": "RETRIEVAL_DOCUMENT",
                    "outputDimensionality": self.config.dimension,
                }
                for item in batch
            ]
            data = self._post_json(f"{model_res}:batchEmbedContents", {"requests": requests})
            embeddings = data.get("embeddings")
            if not isinstance(embeddings, list) or len(embeddings) != len(batch):
                raise EmbeddingServiceError(
                    f"Expected {len(batch)} batch embeddings, got {len(embeddings) if isinstance(embeddings, list) else type(embeddings).__name__}"
                )
            for item in embeddings:
                values = (item or {}).get("values")
                results.append(
                    validate_and_normalize_vector(values, self.config.dimension, normalize=normalize)
                )
        return results


def embed_chunks_incremental(
    chunks: Sequence[dict],
    existing_by_chunk_id: dict[str, dict],
    client: GeminiEmbeddingClient,
) -> dict[str, list[float]]:
    """Embed only new or modified chunks; reuse valid existing embeddings."""
    reused: dict[str, list[float]] = {}
    pending_ids: list[str] = []
    pending_texts: list[str] = []

    for chunk in chunks:
        cid = chunk["chunk_id"]
        text = chunk["text"]
        prev = existing_by_chunk_id.get(cid) or {}
        if not needs_reembedding(
            existing_embedding=prev.get("embedding"),
            existing_model=prev.get("embedding_model"),
            existing_hash=prev.get("chunk_hash"),
            current_text=text,
            target_model=client.config.model,
            target_dimension=client.config.dimension,
        ):
            reused[cid] = list(prev["embedding"])
        else:
            pending_ids.append(cid)
            pending_texts.append(text)

    if pending_texts:
        vectors = client.embed_documents_batch(pending_texts)
        for cid, vec in zip(pending_ids, vectors):
            reused[cid] = vec

    return reused
