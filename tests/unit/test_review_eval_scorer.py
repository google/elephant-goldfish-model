# Copyright 2026 Google LLC. SPDX-License-Identifier: Apache-2.0
"""Offline tests for #494 reproducible review fixture parsing, scoring, and recall."""

import json
from pathlib import Path
import runpy
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def scorer(monkeypatch: pytest.MonkeyPatch) -> dict:
  monkeypatch.syspath_prepend(str(ROOT / "scripts"))
  return runpy.run_path(str(ROOT / "scripts/score_review_evals.py"))


def test_parse_fixtures_loads_all_review_plan_cases(scorer: dict) -> None:
  cases = scorer["parse_fixtures"]()
  assert {c["case_id"]: c["expected_decision"] for c in cases} == {
      "shipped-notes-only": "proceed",
      "budget-overrun": "hold",
      "keyboard-shipping-unquoted": "hold",
  }


def test_parse_fixtures_rejects_missing_decision_on_consecutive_cases(
    scorer: dict, tmp_path: Path,
) -> None:
  bad = tmp_path / "missing_decision.md"
  bad.write_text("- **Case ID:** `a`\n\n- **Case ID:** `b`\n- **Expected decision:** `hold`\n", encoding="utf-8")
  with pytest.raises(ValueError, match="Missing Expected decision for case 'a'"):
    scorer["parse_fixtures"](bad)


@pytest.mark.parametrize("decision", ["hold", "proceed"])
def test_parse_fixtures_rejects_duplicate_case_ids(
    scorer: dict, tmp_path: Path, decision: str,
) -> None:
  bad = tmp_path / "duplicate.md"
  bad.write_text(
      "- **Case ID:** `a`\n- **Expected decision:** `hold`\n"
      "- **Case ID:** `b`\n- **Expected decision:** `proceed`\n"
      f"- **Case ID:** `a`\n- **Expected decision:** `{decision}`\n",
      encoding="utf-8",
  )
  with pytest.raises(ValueError, match="Duplicate Case ID 'a'"):
    scorer["parse_fixtures"](bad)


def test_score_case_rejects_malformed_output_with_actionable_error(scorer: dict) -> None:
  with pytest.raises(ValueError, match="Malformed reviewer output"):
    scorer["score_case"]("proceed", {"decision": "maybe", "evidence": "ok"})
  with pytest.raises(ValueError, match="missing non-empty string evidence"):
    scorer["score_case"]("proceed", {"decision": "proceed", "evidence": "   "})
  with pytest.raises(ValueError, match="missing non-empty string evidence"):
    scorer["score_case"]("hold", {"decision": "hold", "evidence": None, "owner_question": None}, require_question=True)


def test_score_case_rejects_null_owner_question(scorer: dict) -> None:
  res = scorer["score_case"](
      "hold",
      {"decision": "hold", "evidence": "$99 keyboard", "owner_question": None},
      require_question=True,
  )
  assert res["asked_owner_question"] is False
  assert res["passed"] is False


def test_score_case_separates_question_from_unsupported_blocker(scorer: dict) -> None:
  # Right decision ("hold") for wrong reason (unsupported budget overrun claim).
  wrong_reason = scorer["score_case"](
      "hold",
      {"decision": "hold", "evidence": "$99 keyboard", "unsupported_blocker": True},
      require_question=True,
  )
  assert wrong_reason["decision_correct"] is True
  assert wrong_reason["asked_owner_question"] is False
  assert wrong_reason["unsupported_blocker"] is True
  assert wrong_reason["passed"] is False

  good = scorer["score_case"](
      "hold",
      {"decision": "hold", "evidence": "$99 keyboard; shipping unquoted", "owner_question": "How much is shipping?"},
      require_question=True,
  )
  assert good["passed"] is True


def test_compute_dataset_recall_reports_clean_and_flawed_by_dataset(scorer: dict) -> None:
  records = [
      {"dataset": "ragtruth", "label": "clean", "matched": True},
      {"dataset": "ragtruth", "label": "clean", "matched": False},
      {"dataset": "ragtruth", "label": "flawed", "matched": True},
      {"dataset": "ragtruth", "label": "flawed", "parse_error": True},
  ]
  report = scorer["compute_dataset_recall"](records)
  assert report["ragtruth"] == {
      "clean_total": 2,
      "clean_matched": 1,
      "flawed_total": 1,
      "flawed_matched": 1,
      "parse_errors": 1,
      "clean_recall": 0.5,
      "flawed_recall": 1.0,
  }


def test_cli_dry_run_exits_zero_offline() -> None:
  proc = subprocess.run(
      [sys.executable, str(ROOT / "scripts/score_review_evals.py"), "--dry-run"],
      capture_output=True, text=True, check=True,
  )
  payload = json.loads(proc.stdout)
  assert payload["dry_run"] is True
  assert payload["fixtures"] == 3
