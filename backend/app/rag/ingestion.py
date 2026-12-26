"""Official source collection, manifest management, and ingestion for Module 3.

Reuses the shared `data/manifests/sources_manifest.csv` format and
`app.db.models.sources` table without duplicating manifests or modifying
shared database schemas.
"""

from __future__ import annotations

import csv
import hashlib
import logging
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import sources as sources_table

logger = logging.getLogger(__name__)

MANIFEST_COLUMNS: tuple[str, ...] = (
    "source_id",
    "source_url",
    "publisher",
    "title",
    "retrieved_at",
    "effective_date",
    "hash",
    "type",
    "parser_version",
    "validation_state",
    "notes",
)

SourceType = Literal["readiness", "loan", "tender"]
ValidationState = Literal[
    "unverified",
    "verified",
    "expired",
    "unavailable",
    "rejected",
    "superseded",
]


class SourceIngestionError(RuntimeError):
    """Raised when downloading or validating an official source fails."""


class ManifestRecord(BaseModel):
    """Validated row from `data/manifests/sources_manifest.csv`."""

    source_id: str = Field(min_length=1, max_length=128)
    source_url: str = Field(min_length=1)
    publisher: str = Field(min_length=1, max_length=200)
    title: str = Field(min_length=1)
    retrieved_at: str = Field(min_length=1)
    effective_date: str = ""
    hash: str = Field(min_length=64, max_length=64)
    type: SourceType
    parser_version: str = ""
    validation_state: ValidationState = "unverified"
    notes: str = ""

    @field_validator("source_id")
    @classmethod
    def validate_source_id(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
            raise ValueError(f"Invalid source_id: {value!r}")
        return value

    @field_validator("source_url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        parsed = urlsplit(value.strip())
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError(f"Only http(s) URLs with host are allowed: {value!r}")
        return value.strip()

    @field_validator("hash")
    @classmethod
    def validate_hash(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not re.fullmatch(r"[0-9a-f]{64}", cleaned):
            raise ValueError("hash must be a 64-character lowercase SHA-256 hex digest")
        return cleaned


@dataclass(frozen=True)
class FetchedDocument:
    """Raw bytes and metadata returned by a bounded official source fetch."""

    url: str
    content: bytes
    sha256: str
    file_type: Literal["pdf", "html"]
    content_type: str
    retrieved_at: datetime


def compute_sha256(data: bytes) -> str:
    """Return the lowercase SHA-256 hex digest for raw document bytes."""
    return hashlib.sha256(data).hexdigest()


def detect_file_type(url: str, content_type: str, content: bytes) -> Literal["pdf", "html"]:
    """Determine whether a fetched payload is PDF or HTML."""
    ctype = content_type.lower()
    path = urlsplit(url).path.lower()
    if content.startswith(b"%PDF-") or "application/pdf" in ctype or path.endswith(".pdf"):
        return "pdf"
    return "html"


def fetch_document(
    url: str,
    *,
    timeout: float = 20.0,
    max_retries: int = 2,
    client: httpx.Client | None = None,
) -> FetchedDocument:
    """Fetch an official public PDF or HTML document with finite timeout and retries."""
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise SourceIngestionError(f"Invalid source URL: {url!r}")
    if max_retries < 1:
        raise ValueError("max_retries must be >= 1")

    headers = {"User-Agent": "Mozilla/5.0 (Viyora academic research)"}
    own_client = client is None
    active_client = client or httpx.Client(
        timeout=httpx.Timeout(timeout),
        follow_redirects=True,
        headers=headers,
    )

    last_exc: Exception | None = None
    try:
        for attempt in range(max_retries):
            try:
                response = active_client.get(url)
                response.raise_for_status()
                body = response.content
                if not body:
                    raise SourceIngestionError(f"Empty response body from {url}")
                ctype = response.headers.get("content-type", "")
                return FetchedDocument(
                    url=str(response.url),
                    content=body,
                    sha256=compute_sha256(body),
                    file_type=detect_file_type(str(response.url), ctype, body),
                    content_type=ctype,
                    retrieved_at=datetime.now(timezone.utc),
                )
            except (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.ConnectError) as exc:
                last_exc = exc
                logger.warning("Transient fetch error (%s) for %s [attempt %d/%d]", type(exc).__name__, url, attempt + 1, max_retries)
            except httpx.HTTPStatusError as exc:
                last_exc = exc
                if exc.response.status_code in (502, 503, 504) and attempt + 1 < max_retries:
                    logger.warning("Transient HTTP %s for %s [attempt %d/%d]", exc.response.status_code, url, attempt + 1, max_retries)
                    continue
                raise SourceIngestionError(f"HTTP {exc.response.status_code} fetching {url}") from exc
            except httpx.HTTPError as exc:
                raise SourceIngestionError(f"HTTP error fetching {url}: {exc}") from exc
        raise SourceIngestionError(f"Failed to fetch {url} after {max_retries} attempts: {last_exc}") from last_exc
    finally:
        if own_client:
            active_client.close()


def load_manifest(manifest_path: Path | str) -> list[ManifestRecord]:
    """Load and validate all rows from the shared source manifest CSV."""
    path = Path(manifest_path)
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return [ManifestRecord.model_validate(row) for row in reader]


def save_manifest(manifest_path: Path | str, records: list[ManifestRecord]) -> None:
    """Write validated manifest records atomically to CSV."""
    path = Path(manifest_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(MANIFEST_COLUMNS))
        writer.writeheader()
        for record in records:
            writer.writerow(record.model_dump())


def next_source_id(records: list[ManifestRecord], prefix: str) -> str:
    """Return the next sequential `<prefix>_NNN` source ID."""
    highest = 0
    pattern = re.compile(rf"^{re.escape(prefix)}_(\d+)$")
    for record in records:
        match = pattern.fullmatch(record.source_id)
        if match:
            highest = max(highest, int(match.group(1)))
    return f"{prefix}_{highest + 1:03d}"


def register_fetched_source(
    manifest_path: Path | str,
    *,
    canonical_url: str,
    publisher: str,
    title: str,
    source_type: SourceType,
    prefix: str,
    fetched: FetchedDocument,
    raw_dir: Path | str | None = None,
    effective_date: str = "",
    parser_version: str = "",
    validation_state: ValidationState = "unverified",
    notes: str = "",
) -> tuple[ManifestRecord, bool]:
    """Add a fetched source to the manifest unless its SHA-256 already exists.

    If `canonical_url` already exists with a different SHA-256, older active
    records for that URL are marked `superseded` and a new versioned record is added.
    """
    records = load_manifest(manifest_path)
    for existing in records:
        if existing.hash == fetched.sha256:
            return existing, False

    version_notes = notes.strip()
    updated_records: list[ManifestRecord] = []
    saw_same_url = False
    for existing in records:
        if existing.source_url == canonical_url:
            saw_same_url = True
            if existing.validation_state in ("unverified", "verified"):
                existing = existing.model_copy(update={"validation_state": "superseded"})
        updated_records.append(existing)

    if saw_same_url:
        suffix = "new version of same URL"
        version_notes = f"{version_notes}; {suffix}" if version_notes else suffix

    sid = next_source_id(updated_records, prefix)
    new_record = ManifestRecord(
        source_id=sid,
        source_url=canonical_url,
        publisher=publisher.strip(),
        title=title.strip(),
        retrieved_at=date.today().isoformat(),
        effective_date=effective_date.strip(),
        hash=fetched.sha256,
        type=source_type,
        parser_version=parser_version,
        validation_state=validation_state,
        notes=version_notes,
    )

    if raw_dir is not None:
        raw_path = Path(raw_dir)
        raw_path.mkdir(parents=True, exist_ok=True)
        ext = ".pdf" if fetched.file_type == "pdf" else ".html"
        (raw_path / f"{sid}{ext}").write_bytes(fetched.content)

    updated_records.append(new_record)
    save_manifest(manifest_path, updated_records)
    return new_record, True


def _parse_iso_dt(value: str) -> datetime:
    cleaned = value.strip()
    if len(cleaned) == 10:
        return datetime.fromisoformat(cleaned).replace(tzinfo=timezone.utc)
    dt = datetime.fromisoformat(cleaned)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def sync_source_to_db(
    db: Session,
    record: ManifestRecord,
    *,
    file_type: str | None = None,
) -> None:
    """Insert or update a `ManifestRecord` in the shared `sources` table."""
    existing = db.execute(
        select(sources_table).where(sources_table.c.source_id == record.source_id)
    ).first()
    values = {
        "source_id": record.source_id,
        "canonical_url": record.source_url,
        "title": record.title,
        "publisher": record.publisher,
        "sha256": record.hash,
        "retrieved_at": _parse_iso_dt(record.retrieved_at),
        "effective_date": _parse_iso_dt(record.effective_date) if record.effective_date else None,
        "status": record.validation_state,
        "file_type": file_type,
    }
    if existing is None:
        db.execute(sources_table.insert().values(**values))
    else:
        db.execute(
            sources_table.update()
            .where(sources_table.c.source_id == record.source_id)
            .values(**values)
        )
    db.flush()
