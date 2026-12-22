"""Runs gold cases through module 1's live API and saves predictions + run log.
Usage: python export_predictions.py --gold data/gold_cases.csv --base-url http://localhost:8000 --split holdout
Uses only the standard library. Synthetic profiles only; never real user data."""
import argparse, csv, json, time, urllib.request, uuid

TERMINAL = {"completed", "partial", "failed"}
SESSION = str(uuid.uuid4())  # the API requires one private session token per client
# Fields the API requires that rule-focused gold cases may omit. Case values win.
DEFAULTS = {"sector": "bakery", "idea": "Synthetic evaluation profile", "business_stage": "idea"}


def call(base, method, path, body=None, timeout=30):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={"Content-Type": "application/json", "X-Viyora-Session": SESSION})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def run_case(base, case, poll_s=1.0, timeout_s=60):
    t0 = time.time()
    state, status = "error", "no_result"
    try:
        pid = call(base, "POST", "/api/v1/profiles", {**DEFAULTS, **json.loads(case["profile_json"])})["profile_id"]
        run_id = call(base, "POST", "/api/v1/assessments", {"profile_id": pid, "scenario": None})["run_id"]
        while True:
            res = call(base, "GET", f"/api/v1/assessments/{run_id}")
            state = res.get("state", "error")
            if state in TERMINAL:
                break
            if time.time() - t0 > timeout_s:
                state = "timeout"
                break
            time.sleep(poll_s)
        for r in res.get("results", []) if state in TERMINAL else []:
            if r["opportunity_id"] == case["candidate_id"]:
                status = r["status"]
    except Exception:
        state = "error"
    return {"case_id": case["case_id"], "predicted_status": status,
            "state": state, "latency_s": round(time.time() - t0, 3)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", required=True)
    ap.add_argument("--base-url", default="http://localhost:8000")
    ap.add_argument("--split", default="holdout")
    ap.add_argument("--out-pred", default="data/predictions.json")
    ap.add_argument("--out-log", default="data/run_log.csv")
    a = ap.parse_args(argv)
    with open(a.gold, newline="", encoding="utf-8") as f:
        cases = [r for r in csv.DictReader(f) if r["split"] == a.split]
    results = [run_case(a.base_url, c) for c in cases]
    json.dump([{"case_id": r["case_id"], "predicted_status": r["predicted_status"]} for r in results],
              open(a.out_pred, "w", encoding="utf-8"), indent=1)
    with open(a.out_log, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["case_id", "state", "latency_s"])
        w.writeheader()
        w.writerows({k: r[k] for k in ("case_id", "state", "latency_s")} for r in results)
    print(f"{len(results)} cases run; log -> {a.out_log}")
    return results


if __name__ == "__main__":
    main()
