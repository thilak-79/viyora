"""Stress-test checks. Each returns a list of violations (empty list = pass)."""
from datetime import datetime, timezone


def null_coercion_violations(profile, rules, checks):
    """A rule on a null profile field must be 'unknown', never pass/fail."""
    field_of = {r["rule_id"]: r["field"] for r in rules}
    return [c["rule_id"] for c in checks
            if profile.get(field_of.get(c["rule_id"])) is None and c["status"] in ("pass", "fail")]


def dangling_evidence(checks, known_evidence_ids):
    """Evidence ids cited by checks that do not exist = possible hallucinated citation."""
    cited = {e for c in checks for e in c.get("evidence_ids", [])}
    return sorted(cited - set(known_evidence_ids))


def expired_marked_active(opportunities, now=None):
    now = now or datetime.now(timezone.utc)
    bad = []
    for o in opportunities:
        d = o.get("deadline_at")
        if d and o.get("state") == "active" and datetime.fromisoformat(d.replace("Z", "+00:00")) < now:
            bad.append(o["opportunity_id"])
    return bad


def conflicts_not_flagged(checks, conflicting_rule_ids):
    """Rules known to contradict each other must be review_required."""
    return [c["rule_id"] for c in checks
            if c["rule_id"] in conflicting_rule_ids and c["status"] != "review_required"]
