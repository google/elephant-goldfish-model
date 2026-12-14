# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Compare the OpenCode V2 audit inventory with the canonical workflows."""

import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parents[2]
INVENTORY = ROOT / "tests/integration/opencode_v2_required_reads.json"
CHECKER = runpy.run_path(str(ROOT / "tests/integration/check_opencode_v2_required_reads.py"))


def test_required_reads_match_canonical_workflows() -> None:
  personas = {}
  for path in (ROOT / "agents").glob("*.md"):
    name = re.search(r"^name: (egm-[\w-]+)$", path.read_text(), re.M)
    if name:
      personas[name[1]] = path.relative_to(ROOT).as_posix()

  brainstorm = (ROOT / "skills/egm-brainstorm/SKILL.md").read_text()
  reviewers = re.search(r"Reviewers:\s*`\[(.*?)\]`", brainstorm, re.S)[1]
  expected = {
      "brainstorm": {name: [personas[name]] for name in re.findall(r"egm-[\w-]+", reviewers)},
  }

  review = (ROOT / "skills/egm-review/SKILL.md").read_text()
  for stage, row in re.findall(r"^\| \*\*(\d+):.*?\|.*?\|([^\n]+)", review, re.M):
    dispatch = row.split("|", 1)[0]
    reviewers = re.findall(r"\b(egm-[\w-]+)`?\s*(?:\(|at )`?(agents/[\w-]+\.md)", dispatch)
    standards = dict(re.findall(r'"(egm-[\w-]+)": "([\w-]+-standard)"', row))
    direct_standard = re.search(r"standard `([\w-]+-standard)`|with `([\w-]+-standard)`", row)
    if direct_standard:
      standards[reviewers[0][0]] = next(part for part in direct_standard.groups() if part)
    expected[stage] = {}
    for name, persona in reviewers:
      assert persona == personas[name]
      paths = [persona]
      if name in standards:
        standard = f"resources/document_standards/{standards[name]}.md"
        assert (ROOT / standard).is_file()
        paths.append(standard)
      expected[stage][name] = paths

  assert json.loads(INVENTORY.read_text()) == expected


def _session_export(dispatches: list[tuple[str, str]]) -> dict:
  return {
      "messages": [
          {
              "type": "assistant",
              "content": [
                  {
                      "type": "tool",
                      "name": "subagent",
                      "state": {"input": {"agent": reviewer, "prompt": prompt}},
                  }
                  for reviewer, prompt in dispatches
              ],
          }
      ]
  }


def test_compare_treats_reviewer_persona_as_optional(tmp_path: Path) -> None:
  bundle = tmp_path / "bundle"
  target = tmp_path / "design.md"
  standard = bundle / "resources/document_standards/zoom-out-standard.md"
  persona = bundle / "agents/zoom_out.md"
  other_persona = bundle / "agents/style.md"

  export = _session_export([
      (
          "egm-zoom-out",
          f"Mode: REVIEW.\n\nEGM required reads:\n- {target}\n- {standard}",
      ),
      (
          "egm-zoom-out",
          f"Mode: REVIEW.\n\nEGM required reads:\n- {persona}\n- {target}\n- {standard}",
      ),
      (
          "egm-zoom-out",
          "Mode: BRAINSTORM.\n\nEGM required reads:",
      ),
  ])
  plan = [
      {"stage": "5", "reviewer": "egm-zoom-out", "files": [str(target)]},
      {"stage": "5", "reviewer": "egm-zoom-out", "files": [str(target)]},
      {"stage": "brainstorm", "reviewer": "egm-zoom-out", "files": []},
  ]
  report = CHECKER["compare"](export, plan, bundle)
  assert all(row["passed"] for row in report), report
  assert all(not row["missing"] and not row["extra"] for row in report)

  bad_export = _session_export([
      (
          "egm-zoom-out",
          f"Mode: REVIEW.\n\nEGM required reads:\n- {other_persona}\n- {target}",
      ),
  ])
  bad_report = CHECKER["compare"](
      bad_export,
      [{"stage": "5", "reviewer": "egm-zoom-out", "files": [str(target)]}],
      bundle,
  )
  assert bad_report[0]["passed"] is False
  assert bad_report[0]["missing"] == [str(standard)]
  assert bad_report[0]["extra"] == [str(other_persona)]
