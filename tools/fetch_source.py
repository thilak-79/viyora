"""Download an official public document, hash it, and add a row to the source manifest.
Usage: python tools/fetch_source.py URL --publisher "Registrar of Companies" --title "..." --type readiness --prefix rs
Public pages only. Opens nothing behind a login. Review each file, then set validation_state to verified by hand."""
import argparse, csv, hashlib, re, urllib.error, urllib.request
from datetime import date
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.business_intel.net import urlopen

COLS = ["source_id", "source_url", "publisher", "title", "retrieved_at", "effective_date",
        "hash", "type", "parser_version", "validation_state", "notes"]


def _rows(manifest):
    if not Path(manifest).exists():
        return []
    with open(manifest, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def next_id(rows, prefix):
    n = max([int(m.group(1)) for r in rows if (m := re.fullmatch(rf"{prefix}_(\d+)", r["source_id"]))] or [0])
    return f"{prefix}_{n + 1:03d}"


def fetch(url, raw_dir, manifest, publisher, title, type_, prefix, notes="", opener=urlopen):
    if not url.startswith(("http://", "https://")):
        raise ValueError("only http(s) URLs are allowed")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Viyora student research)"})
    with opener(req, timeout=60) as r:
        body, ctype = r.read(), r.headers.get("Content-Type", "")
    digest = hashlib.sha256(body).hexdigest()
    rows = _rows(manifest)
    for r in rows:
        if r["hash"] == digest:
            return r["source_id"], False  # identical content already recorded
    versions = [r for r in rows if r["source_url"] == url]
    sid = next_id(rows, prefix)
    ext = ".pdf" if "pdf" in ctype.lower() or url.lower().split("?")[0].endswith(".pdf") else ".html"
    Path(raw_dir).mkdir(parents=True, exist_ok=True)
    (Path(raw_dir) / f"{sid}{ext}").write_bytes(body)
    new = not Path(manifest).exists()
    Path(manifest).parent.mkdir(parents=True, exist_ok=True)
    with open(manifest, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        if new:
            w.writeheader()
        w.writerow({"source_id": sid, "source_url": url, "publisher": publisher, "title": title,
                    "retrieved_at": date.today().isoformat(), "effective_date": "", "hash": digest,
                    "type": type_, "parser_version": "", "validation_state": "unverified",
                    "notes": (notes + (" new version of same URL" if versions else "")).strip()})
    return sid, True


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("url"); ap.add_argument("--publisher", required=True); ap.add_argument("--title", required=True)
    ap.add_argument("--type", default="readiness", choices=["readiness", "loan", "tender"])
    ap.add_argument("--prefix", default="rs"); ap.add_argument("--notes", default="")
    ap.add_argument("--manifest", default="data/manifests/sources_manifest.csv")
    ap.add_argument("--raw-dir", default="data/raw")
    a = ap.parse_args(argv)
    try:
        sid, added = fetch(a.url, a.raw_dir, a.manifest, a.publisher, a.title, a.type, a.prefix, a.notes)
    except (urllib.error.URLError, TimeoutError) as err:
        raise SystemExit(f"Download failed, nothing recorded: {err}\nRun: python tools\\check_setup.py --online")
    print(f"{sid} {'added' if added else 'already recorded (same hash)'}")


if __name__ == "__main__":
    main()
