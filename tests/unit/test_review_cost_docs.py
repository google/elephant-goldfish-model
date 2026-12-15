# Copyright 2026 Google LLC.
# SPDX-License-Identifier: Apache-2.0

"""Keep the review cost FAQ in step with the egm-review stage reviewers."""

from pathlib import Path
import re

import yaml

ROOT = Path(__file__).resolve().parents[2]
TABLE = "### Stage Specifications (Stages 5-9)"
NOT_REVIEWERS = {"egm-synthesizer", "egm-bootstrap-orchestrator"}


def flat(path: str) -> str:
  return " ".join((ROOT / path).read_text(encoding="utf-8").split())


def reviewer_names() -> set[str]:
  """Return the subagent names of the reviewer personas in agents/."""
  names = set()
  for persona in (ROOT / "agents").glob("*.md"):
    meta = persona.read_text(encoding="utf-8").split("---", 2)[1]
    names.add(yaml.safe_load(meta)["name"])
  return names - NOT_REVIEWERS


def stage_reviewers() -> dict[str, list[str]]:
  """Return the reviewers each row of the stage table starts, in order."""
  skill = (ROOT / "skills/egm-review/SKILL.md").read_text(encoding="utf-8")
  if TABLE not in skill:
    return {}
  rows = skill.split(TABLE, 1)[1].split("\n### ", 1)[0]
  known = reviewer_names()
  stages = {}
  for line in rows.splitlines():
    row = re.match(r"\|\s*\*\*(\d): [^|]*\|[^|]*\|([^|]*)\|", line)
    if row:
      found = re.findall(r"egm-[a-z-]+", row.group(2))
      stages[row.group(1)] = [
          name for i, name in enumerate(found)
          if name in known and name not in found[:i]]
  return stages


def test_review_cost_counts_match_egm_review() -> None:
  stages = stage_reviewers()
  assert sorted(stages) == ["5", "6", "7", "8", "9"], (
      f"Could not read the Stage 5-9 reviewers from the '{TABLE}' table in "
      f"skills/egm-review/SKILL.md (found {stages}). If the skill changed, "
      "recheck the counts in docs/faq.md and docs/getting_started.md, then "
      "update this parser.")
  assert all(stages.values()), stages
  full = sum(len(names) for names in stages.values())
  loop_stage = len(stages["7"])
  assert len(stages["9"]) == loop_stage, stages

  faq = flat("docs/faq.md")
  assert f"runs each stage once: {full} reviewer subagents" in faq
  assert f"Stages 5 to 8 only: {full - len(stages['9'])} reviewers" in faq
  assert f"the stage's {loop_stage} reviewers again" in faq
  assert f"many more than {full} reviewers" in faq
  guide = flat("docs/getting_started.md")
  assert f"runs at least {full} reviewer subagents" in guide
