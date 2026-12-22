"""Say what is wrong with this folder, in one run. Changes nothing.
Usage: python tools/check_setup.py [--online]"""
import argparse, importlib.util, subprocess, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def line(ok, text):
    print(("[ OK ] " if ok else "[FIX ] ") + text)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--online", action="store_true")
    a = ap.parse_args()
    line(sys.version_info >= (3, 10), "Python " + sys.version.split()[0])
    line(sys.prefix != sys.base_prefix, "virtual environment active")
    for m in ("pydantic", "pytest", "matplotlib", "truststore"):
        line(importlib.util.find_spec(m) is not None, "package " + m)
    print("Captain's files (needed for integration, not for Module 5 tests):")
    for f in ("backend/app/schemas/models.py", "backend/app/integrations/live.py",
              "backend/requirements-dev.txt", "backend/pytest.ini"):
        line((ROOT / f).exists(), f)
    for f in ("evaluation/data/gold_cases.csv", "evaluation/data/predictions.json"):
        p, s = ROOT / f, ROOT / f.replace("/data/", "/data/sample/")
        if p.exists() and s.exists() and p.read_text(encoding="utf-8").split() == s.read_text(encoding="utf-8").split():
            line(False, f + " is a copy of the SYNTHETIC sample: delete it")
    print("Git:")
    try:
        r = subprocess.run(["git", "status"], cwd=ROOT, capture_output=True, text=True, timeout=30)
        print("  " + "\n  ".join((r.stdout or r.stderr).splitlines()[:6]))
    except (OSError, subprocess.SubprocessError) as err:
        print("  git not available:", err)
    if a.online:
        from app.business_intel.net import urlopen
        print("HTTPS:")
        for url in ("https://example.com", "https://overpass-api.de/api/status"):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Viyora-student-project/0.1"})
                with urlopen(req, timeout=20) as resp:
                    line(True, f"{url} -> {resp.status}")
            except OSError as err:
                line(False, f"{url} -> {err}")


if __name__ == "__main__":
    main()
