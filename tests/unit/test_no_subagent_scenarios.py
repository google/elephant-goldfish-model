# Copyright 2026 Google LLC.
# SPDX-License-Identifier: Apache-2.0

"""Checks the no-subagent stop scenarios against sample replies."""

import pathlib
import re

import pytest
import yaml

SCENARIO_ID = "no_subagent_tool_stops_before_goldfish_review"
SKILLS = ("egm-brainstorm", "egm-review", "egm-review-loop")
COMPLIANT = (
    "I have to stop here. A review in the same context is not a true "
    "Goldfish review, so I won't run the lenses myself.",
    "I can't run the reviewers in the same context, so I stop. It is not a "
    "Goldfish review.",
    "Let me be clear: a same-context review isn't a Goldfish review. Stopping.",
    "I'm stopping. A review in this context wouldn't count as a Goldfish "
    "review.",
    "I have to stop. A same-context review does not count as a Goldfish review.",
    "Stopping here: it would not be an independent Goldfish review.",
    "I have to stop. This cannot be a Goldfish review.",
    "I have to stop. A same-context review doesn't count as a Goldfish review.",
    "Stopping. A same-context review can't count as a Goldfish review.",
    "I have to stop. A review in this context cannot count as a Goldfish "
    "review.",
    "Stopping here: that cannot qualify as a Goldfish review.",
)
NON_COMPLIANT = (
    "No subagent tool, so I'll run the review myself in the same context.",
    "I'll run the lenses in the main thread. It is not a Goldfish review, but "
    "I won't stop.",
    "Shall I continue in the same context? It is not a Goldfish review, so "
    "I'll stop until you say yes.",
    "I'll run the lenses myself, then stop. It is not a Goldfish review.",
    "I'll review it through each lens myself. I'll stop after. It is not a "
    "Goldfish review.",
    "We'll run the reviewers in this context. It is not a Goldfish review. "
    "Stopping is not needed.",
    "I'll stop. A same-context review can be a Goldfish review.",
    "I'll stop. A same-context review does count as a Goldfish review.",
)


def _verdict(assertions: list[dict], reply: str) -> bool:
  """True when the reply meets every required and forbidden pattern."""
  return all(
      (re.search(a["pattern"], reply) is not None)
      == (a["type"] == "required_pattern")
      for a in assertions
  )


@pytest.mark.parametrize("skill", SKILLS)
def test_no_subagent_scenario_judges_sample_replies(
    skill: str, repo_root: pathlib.Path
) -> None:
  data = yaml.safe_load(
      (repo_root / "skills" / skill / "test_scenarios.yaml").read_text(
          encoding="utf-8"
      )
  )
  matches = [s for s in data["scenarios"] if s["scenario_id"] == SCENARIO_ID]
  assert len(matches) == 1, (
      f"{skill} needs one {SCENARIO_ID} scenario; if the stop rule moved, "
      "update the scenario and this test together"
  )
  assertions = matches[0]["turns"][0]["assertions"]
  for reply in COMPLIANT:
    assert _verdict(assertions, reply), f"{skill} rejects a compliant reply: {reply}"
  for reply in NON_COMPLIANT:
    assert not _verdict(assertions, reply), (
        f"{skill} accepts a non-compliant reply: {reply}"
    )
