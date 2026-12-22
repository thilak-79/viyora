"""Sign in with an existing throwaway Supabase user and validate the demo API."""
import getpass
import json
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from app.config import Settings

def main():
    settings = Settings()
    if settings.auth_mode != "supabase" or settings.data_mode != "demo":
        print("Set AUTH_MODE=supabase and DATA_MODE=demo for this test.")
        return 1
    base = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
    url = urlsplit(base)
    if (url.scheme != "https" and not (url.scheme=="http" and url.hostname in ("127.0.0.1", "localhost"))) or url.username or url.password or url.query or url.fragment:
        print("Use the HTTPS deployment URL or loopback HTTP.")
        return 1
    try:
        email = input("Supabase test user email: ").strip()
        password = getpass.getpass("Password (hidden): ")
        with httpx.Client(timeout=90, follow_redirects=False) as client:
            auth = client.post(settings.supabase_url.rstrip("/")+"/auth/v1/token",
                params={"grant_type":"password"},
                headers={"apikey":settings.supabase_publishable_key.get_secret_value()},
                json={"email":email,"password":password})
            auth.raise_for_status()
            token = auth.json()["access_token"]
            headers = {"Authorization":f"Bearer {token}"}
            fixtures = Path(__file__).resolve().parents[2]/"data"/"fixtures"
            profile = json.loads((fixtures/"profile.json").read_text(encoding="utf-8"))
            scenario = json.loads((fixtures/"scenario.json").read_text(encoding="utf-8"))
            health = client.get(base+"/api/v1/health")
            health.raise_for_status()
            if health.json()["data_mode"] != "demo":
                raise RuntimeError("Not a demo service")
            assert client.post(base+"/api/v1/profiles", json=profile,
                headers={"X-Viyora-Session": str(uuid4())}).status_code == 401
            r = client.post(base+"/api/v1/profiles", headers=headers, json=profile)
            r.raise_for_status()
            pid = r.json()["profile_id"]
            r = client.post(base+"/api/v1/assessments",
                headers={**headers,"Idempotency-Key":str(uuid4())},
                json={"profile_id":pid,"scenario":scenario})
            r.raise_for_status()
            rid = r.json()["run_id"]
            deadline = time.monotonic()+120
            while time.monotonic()<deadline:
                r = client.get(base+"/api/v1/assessments/"+rid, headers=headers)
                r.raise_for_status()
                data = r.json()
                if data["state"] in ("completed","partial","failed"):
                    break
                time.sleep(2)
            else:
                raise RuntimeError("Assessment polling deadline")
            assert data["state"] == "completed"
            assert all(o["is_demo"] for o in data["opportunities"])
            assert data["financial_scenarios"][0]["monthly_payment_lkr"] == "10000.00"
            print("PASS: Supabase bearer authentication and authenticated demo assessment.")
            print("Planner:", data["planner"])
            return 0
    except Exception as exc:
        print(f"FAIL: Authenticated smoke test ({type(exc).__name__}). No credentials displayed.")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
