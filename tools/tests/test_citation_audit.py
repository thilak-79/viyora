import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "evaluation")]
from build_citation_audit import FIELDS, rows_from
from study_eval import evaluate_citations


def test_rows_start_unaudited():
    row = rows_from([{"step_id": "a", "action": "do", "source_url": "u"}])[0]
    assert list(row) == FIELDS and row["supported"] == row["auditor"] == ""


def test_unaudited_claims_are_skipped(tmp_path):
    p = tmp_path / "c.csv"
    p.write_text("claim_id,supported,auditor\na,1,R\nb,,\n", encoding="utf-8")
    assert evaluate_citations(p)[0][2] == 1
    p.write_text("claim_id,supported,auditor\na,,\n", encoding="utf-8")
    assert evaluate_citations(p) == []
