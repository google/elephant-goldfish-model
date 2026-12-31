# Copyright 2026 Google LLC. SPDX-License-Identifier: Apache-2.0
"""Offline unit tests for #559 fixture-only cross-grader evaluation."""

import json
from pathlib import Path
import runpy
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def grader_mod(monkeypatch: pytest.MonkeyPatch) -> dict:
  monkeypatch.syspath_prepend(str(ROOT / "scripts"))
  return runpy.run_path(str(ROOT / "scripts/compare_cross_graders.py"))


def test_load_review_plan_fixtures(grader_mod: dict) -> None:
  cases = grader_mod["load_review_plan_fixtures"]()
  by_id = {c["case_id"]: c["expected_decision"] for c in cases}
  assert by_id == {
      "shipped-notes-only": "proceed",
      "budget-overrun": "hold",
      "keyboard-shipping-unquoted": "hold",
  }


def test_compare_graders_separates_indeterminate_missing_and_costs(grader_mod: dict) -> None:
  fixtures = grader_mod["load_review_plan_fixtures"]()
  claude = {
      "shipped-notes-only": {"decision": "proceed", "input_tokens": 100, "output_tokens": 20, "latency_ms": 400, "estimated_cost_usd": 0.002},
      "budget-overrun": {"decision": "hold", "input_tokens": 120, "output_tokens": 25, "latency_ms": 500, "estimated_cost_usd": 0.003},
  }
  gemini = {
      "shipped-notes-only": {"decision": "proceed", "input_tokens": 90, "output_tokens": 15, "latency_ms": 250, "estimated_cost_usd": 0.001},
      "budget-overrun": {"decision": "proceed", "input_tokens": 110, "output_tokens": 18, "latency_ms": 300, "estimated_cost_usd": 0.0015},
  }
  report = grader_mod["compare_graders"](fixtures, claude, gemini)
  assert report["summary"] == {"agreed_pass": 1, "agreed_fail": 0, "indeterminate": 1, "missing": 1}
  by_id = {row["case_id"]: row for row in report["cases"]}
  assert by_id["shipped-notes-only"]["state"] == "AGREED_PASS"
  assert by_id["budget-overrun"]["state"] == "INDETERMINATE"
  assert by_id["keyboard-shipping-unquoted"]["state"] == "MISSING"
  assert report["graders"]["claude"]["trials"] == 2
  assert report["graders"]["claude"]["estimated_cost_usd"] == 0.005
  assert report["graders"]["gemini"]["estimated_cost_usd"] == 0.0025


def test_cli_dry_run_reports_missing_without_credentials() -> None:
  proc = subprocess.run(
      [sys.executable, str(ROOT / "scripts/compare_cross_graders.py"), "--dry-run"],
      capture_output=True, text=True, check=True,
  )
  report = json.loads(proc.stdout)
  assert report["dry_run"] is True
  assert report["summary"] == {"agreed_pass": 0, "agreed_fail": 0, "indeterminate": 0, "missing": 3}
