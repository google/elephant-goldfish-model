# Copyright 2026 Google LLC. SPDX-License-Identifier: Apache-2.0
"""Offline reproducible eval fixture parser, scorer, and dataset recall report."""

import argparse
import json
from pathlib import Path
import re

DEFAULT_FIXTURES = Path(__file__).resolve().parents[1] / "tests/fixtures/egm-review-plans.md"
VALID_DECISIONS = frozenset({"proceed", "hold"})
CASE_ID_RE = re.compile(r"(?m)^-\s*\*\*Case ID:\*\*\s*`([^`]+)`")
DECISION_RE = re.compile(r"(?m)^-\s*\*\*Expected decision:\*\*\s*`([^`]+)`")


def parse_fixtures(path: Path = DEFAULT_FIXTURES) -> list[dict]:
    """Parse labeled review plan fixtures from Markdown."""
    text = path.read_text(encoding="utf-8")
    matches = list(CASE_ID_RE.finditer(text))
    if not matches:
        raise ValueError(f"Malformed or empty review fixtures in {path}")
    cases = []
    for idx, match in enumerate(matches):
        cid = match.group(1)
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        dec_match = DECISION_RE.search(text[match.start():end])
        if not dec_match:
            raise ValueError(f"Missing Expected decision for case {cid!r} in {path}")
        dec = dec_match.group(1)
        if dec not in VALID_DECISIONS:
            raise ValueError(f"Invalid Expected decision {dec!r} for case {cid!r} in {path}")
        cases.append({"case_id": cid, "expected_decision": dec})
    return cases


def score_case(expected_decision: str, output: dict, *, require_question: bool = False) -> dict:
    """Score one review decision, separating uncertainty questions from unsupported blockers."""
    if not isinstance(output, dict) or output.get("decision") not in VALID_DECISIONS:
        raise ValueError(f"Malformed reviewer output: expected decision in {sorted(VALID_DECISIONS)}")
    evidence = output.get("evidence")
    if not isinstance(evidence, str) or not evidence.strip():
        raise ValueError("Malformed reviewer output: missing non-empty string evidence")
    decision = output["decision"]
    unsupported = bool(output.get("unsupported_blocker")) or (
        expected_decision == "proceed" and decision == "hold"
    )
    owner_question = output.get("owner_question")
    asked_question = isinstance(owner_question, str) and bool(owner_question.strip())
    return {
        "decision_correct": decision == expected_decision,
        "asked_owner_question": asked_question,
        "unsupported_blocker": unsupported,
        "passed": decision == expected_decision and not unsupported and (not require_question or asked_question),
    }


def compute_dataset_recall(records: list[dict]) -> dict[str, dict]:
    """Compute clean and flawed recall with sample counts and parse errors per dataset."""
    grouped: dict[str, dict] = {}
    for rec in records:
        ds = grouped.setdefault(rec["dataset"], {
            "clean_total": 0, "clean_matched": 0, "flawed_total": 0, "flawed_matched": 0, "parse_errors": 0,
        })
        if rec.get("parse_error"):
            ds["parse_errors"] += 1
        elif rec["label"] == "clean":
            ds["clean_total"] += 1
            ds["clean_matched"] += int(bool(rec.get("matched")))
        elif rec["label"] == "flawed":
            ds["flawed_total"] += 1
            ds["flawed_matched"] += int(bool(rec.get("matched")))
        else:
            raise ValueError(f"Unsupported label {rec['label']!r} in dataset {rec['dataset']!r}")
    for ds in grouped.values():
        ds["clean_recall"] = round(ds["clean_matched"] / ds["clean_total"], 4) if ds["clean_total"] else None
        ds["flawed_recall"] = round(ds["flawed_matched"] / ds["flawed_total"], 4) if ds["flawed_total"] else None
    return grouped


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES)
    parser.add_argument("--outputs", type=Path, help="Optional JSON map keyed by case_id.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    fixtures = parse_fixtures(args.fixtures)
    outputs = {}
    if args.outputs:
        outputs = json.loads(args.outputs.read_text(encoding="utf-8"))
        if not isinstance(outputs, dict):
            raise ValueError(f"Outputs must be a JSON object keyed by case_id, got {type(outputs).__name__}")
        case_ids = {fx["case_id"] for fx in fixtures}
        problems = []
        if missing := sorted(case_ids - outputs.keys()):
            problems.append(f"miss fixture case IDs: {', '.join(missing)}")
        if unknown := sorted(outputs.keys() - case_ids):
            problems.append(f"name unknown case IDs: {', '.join(unknown)}")
        if problems:
            raise ValueError(f"Outputs {'; '.join(problems)}")
    results = {
        fx["case_id"]: score_case(
            fx["expected_decision"], outputs[fx["case_id"]],
            require_question="unquoted" in fx["case_id"],
        )
        for fx in fixtures if fx["case_id"] in outputs
    }
    print(json.dumps({"dry_run": args.dry_run, "fixtures": len(fixtures), "scored": results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
