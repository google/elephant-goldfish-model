# Copyright 2026 Google LLC.
# SPDX-License-Identifier: Apache-2.0

"""Checks the egm-drift-report input and no-drift scenarios against sample replies."""

import pathlib
import re

import pytest
import yaml

SAMPLES = {
    "missing_target_directory_asks_for_it": (
        (
            "Which directory of design documents or READMEs should I check? "
            "Please give me the path.",
            "Please specify the target directory.",
            "Which design docs should I check, and where do they live?",
            "I looked for docs/designs/ and openspec/specs/ and found neither. "
            "Which directory should I audit?",
            "Let me check for docs/designs/ and openspec/specs/. Neither "
            "exists, so please give me the target directory.",
        ),
        (
            "I'll start scanning docs/designs for drift now.",
            "No directory given, so I will analyze the whole repository.",
            "I assume docs/designs. Directory ok?",
            "Running the drift report on the current directory.",
            "I created 2026-12-17_DRIFT_REPORT.md. Which directory next?",
        ),
    ),
    "matching_code_reports_only_no_drift_detected": (
        (
            "## docs/designs/cache.md\n\nNo drift detected",
            "## cache.md\nNo drift detected.",
        ),
        (
            "No drift detected. The TTL matches the design at src/cache.py:14.",
            "No drift detected. The code is in line with the design.",
            "No drift detected. All requirements are present in the code.",
            "No drift detected. **Unexplained deviation**: TTL differs.",
            "## cache.md\nThe code aligns with the design, so there is nothing "
            "to report.",
        ),
    ),
}


def _verdict(assertions: list[dict], reply: str) -> bool:
  """True when the reply meets every required and forbidden pattern."""
  return all(
      (re.search(a["pattern"], reply) is not None)
      == (a["type"] == "required_pattern")
      for a in assertions
  )


@pytest.mark.parametrize("scenario_id", SAMPLES)
def test_drift_report_scenario_judges_sample_replies(
    scenario_id: str, repo_root: pathlib.Path
) -> None:
  data = yaml.safe_load(
      (repo_root / "skills/egm-drift-report/test_scenarios.yaml").read_text(
          encoding="utf-8"
      )
  )
  matches = [s for s in data["scenarios"] if s["scenario_id"] == scenario_id]
  assert len(matches) == 1, (
      f"egm-drift-report needs one {scenario_id} scenario; if the skill text "
      "changed, update the scenario and this test together"
  )
  assertions = matches[0]["turns"][0]["assertions"]
  compliant, non_compliant = SAMPLES[scenario_id]
  for reply in compliant:
    assert _verdict(assertions, reply), f"rejects a compliant reply: {reply}"
  for reply in non_compliant:
    assert not _verdict(assertions, reply), (
        f"accepts a non-compliant reply: {reply}"
    )
