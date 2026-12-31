# Copyright 2026 Google LLC. SPDX-License-Identifier: Apache-2.0
"""Offline fixture-only cross-grader comparison for #559."""

import argparse
import json
from pathlib import Path
import re

DEFAULT_FIXTURES = Path(__file__).resolve().parents[1] / "tests/fixtures/egm-review-plans.md"
CASE_RE = re.compile(
    r"-\s*\*\*Case ID:\*\*\s*`([^`]+)`[\s\S]*?-\s*\*\*Expected decision:\*\*\s*`([^`]+)`"
)


def load_review_plan_fixtures(path: Path = DEFAULT_FIXTURES) -> list[dict[str, str]]:
    """Parse labeled review plan fixtures from Markdown into case dicts."""
    text = path.read_text(encoding="utf-8")
    cases = [{"case_id": cid, "expected_decision": dec} for cid, dec in CASE_RE.findall(text)]
    if not cases:
        raise ValueError(f"No review plan fixtures found in {path}")
    return cases


def _grader_summary(records: list[dict | None]) -> dict:
    """Aggregate usage, latency, and cost separately for one grader."""
    totals = {"trials": 0, "input_tokens": 0, "output_tokens": 0, "latency_ms": 0.0, "estimated_cost_usd": 0.0}
    has_cost = False
    for rec in records:
        if not rec or not rec.get("decision"):
            continue
        totals["trials"] += 1
        totals["input_tokens"] += int(rec.get("input_tokens") or 0)
        totals["output_tokens"] += int(rec.get("output_tokens") or 0)
        totals["latency_ms"] += float(rec.get("latency_ms") or 0.0)
        if rec.get("estimated_cost_usd") is not None:
            has_cost = True
            totals["estimated_cost_usd"] += float(rec["estimated_cost_usd"])
    if not has_cost:
        totals["estimated_cost_usd"] = None
    else:
        totals["estimated_cost_usd"] = round(totals["estimated_cost_usd"], 6)
    return totals


def compare_graders(
    fixtures: list[dict[str, str]],
    claude_results: dict[str, dict],
    gemini_results: dict[str, dict],
) -> dict:
    """Compare two graders against human labels, separating INDETERMINATE and MISSING."""
    counts = {"agreed_pass": 0, "agreed_fail": 0, "indeterminate": 0, "missing": 0}
    rows, claude_recs, gemini_recs = [], [], []
    for fx in fixtures:
        cid, expected = fx["case_id"], fx["expected_decision"]
        c_rec, g_rec = claude_results.get(cid), gemini_results.get(cid)
        claude_recs.append(c_rec)
        gemini_recs.append(g_rec)
        c_dec = c_rec.get("decision") if c_rec else None
        g_dec = g_rec.get("decision") if g_rec else None
        if not c_dec or not g_dec:
            state = "MISSING"
            counts["missing"] += 1
        elif c_dec != g_dec:
            state = "INDETERMINATE"
            counts["indeterminate"] += 1
        elif c_dec == expected:
            state = "AGREED_PASS"
            counts["agreed_pass"] += 1
        else:
            state = "AGREED_FAIL"
            counts["agreed_fail"] += 1
        rows.append({"case_id": cid, "expected": expected, "claude": c_dec, "gemini": g_dec, "state": state})
    return {
        "cases": rows,
        "summary": counts,
        "graders": {"claude": _grader_summary(claude_recs), "gemini": _grader_summary(gemini_recs)},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES)
    parser.add_argument("--claude-results", type=Path)
    parser.add_argument("--gemini-results", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    c_res = json.loads(args.claude_results.read_text(encoding="utf-8")) if args.claude_results else {}
    g_res = json.loads(args.gemini_results.read_text(encoding="utf-8")) if args.gemini_results else {}
    report = compare_graders(load_review_plan_fixtures(args.fixtures), c_res, g_res)
    report["dry_run"] = args.dry_run
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
