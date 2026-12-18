# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Deterministic PR description checks shared by scope advisory and triage.

Both `pr-scope-advisory.yml` and `review_pr.py` apply these rules, so a PR body
gets the same template feedback from each. Standard library only.

Run as a script, it reads the PR body from `PR_BODY`, prints the result as
JSON, and writes it to the `result` step output when `GITHUB_OUTPUT` is set.
"""

from __future__ import annotations

import dataclasses
import json
import os
import re
import sys

REQUIRED_PR_HEADINGS: tuple[str, ...] = (
    "## Contribution Type",
    "## Summary of Key Changes",
    "## Human Accountability Affirmation",
    "## Verification",
)
BUG_FIX_TRACK = "Bug Fix / Minor Patch"
VALID_PR_TRACKS: frozenset[str] = frozenset({
    BUG_FIX_TRACK,
    "Feature / Architectural Change -- Stage 1: Design Doc PR",
    "Feature / Architectural Change -- Stage 2: Implementation PR",
})
CONTRIBUTION_SECTION_RE = re.compile(
    r"^## Contribution Type[ \t]*\r?$([\s\S]*?)(?=^##[ \t]+|\Z)",
    re.MULTILINE,
)
VERIFICATION_SECTION_RE = re.compile(
    r"^## Verification[ \t]*\r?$([\s\S]*?)(?=^##[ \t]+|\Z)",
    re.MULTILINE,
)
TRACK_LINE_RE = re.compile(
    r"^[ \t]*Track:[ \t]*(.*)$", re.MULTILINE | re.IGNORECASE
)
LEGACY_CHECKED_TRACK_RE = re.compile(
    r"^[ \t]*(?:[-*][ \t]+)?\[[xX]\][ \t]*\*\*([^*\r\n]+)\*\*",
    re.MULTILINE,
)
HUMAN_AFFIRMATION_SECTION_RE = re.compile(
    r"^## Human Accountability Affirmation[ \t]*\r?\n"
    r"([\s\S]*?)(?=^##[ \t]+|\Z)",
    re.MULTILINE,
)
HUMAN_AFFIRMATION_RE = re.compile(
    r"^[ \t]*(?:[-*][ \t]+)?\[[xX]\][ \t]+I am a human contributor\b",
    re.MULTILINE | re.IGNORECASE | re.ASCII,
)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
# Stands in for a removed comment. No pattern above matches it, and it is not
# whitespace, so it keeps apart the text on either side of the comment.
COMMENT_BOUNDARY = "\x00"
TRAILING_BOUNDARY_RE = re.compile(r"[ \t]*\x00[ \t\x00]*(?=\r?$)", re.MULTILINE)

TRACK_PROBLEM = (
    "Select exactly one valid track under Contribution Type using Track:"
)
AFFIRMATION_PROBLEM = "Human Accountability Affirmation is not checked"
VERIFICATION_PROBLEM = "Add check results or explain why checks were not run"


@dataclasses.dataclass(frozen=True)
class TemplateCheck:
  """Outcome of checking a PR body against `.github/PULL_REQUEST_TEMPLATE.md`.

  `track` is the selected track when exactly one valid track is chosen.
  """

  track: str | None
  affirmed: bool
  problems: tuple[str, ...]


def strip_html_comments(body: str) -> str:
  """Removes HTML comments without joining the text around them.

  GitHub does not render HTML comments, so hidden text cannot add a section,
  select a track, or check the affirmation. GitHub also reads Markdown before
  it hides comments, so `- [<!-- -->x]` shows as literal text, not a checked
  box. Each comment therefore leaves a boundary that no check matches. A
  boundary at the end of a line is dropped, because a trailing comment does not
  change the heading, track, or checkbox that GitHub shows.
  """
  text = HTML_COMMENT_RE.sub(COMMENT_BOUNDARY, body)
  return TRAILING_BOUNDARY_RE.sub("", text)


def check_pr_template(body: str) -> TemplateCheck:
  """Checks PR body conformance with `.github/PULL_REQUEST_TEMPLATE.md`."""
  text = strip_html_comments(body or "")
  problems = [
      f"Missing section: `{heading}`"
      for heading in REQUIRED_PR_HEADINGS
      if not re.search(
          rf"^{re.escape(heading)}[ \t]*\r?$", text, re.MULTILINE
      )
  ]
  section_match = CONTRIBUTION_SECTION_RE.search(text)
  contribution_section = section_match.group(1) if section_match else ""
  selected_tracks = [
      *(m.group(1).strip() for m in TRACK_LINE_RE.finditer(contribution_section)),
      *(
          m.group(1).strip()
          for m in LEGACY_CHECKED_TRACK_RE.finditer(contribution_section)
      ),
  ]
  track = None
  if len(selected_tracks) == 1 and selected_tracks[0] in VALID_PR_TRACKS:
    track = selected_tracks[0]
  else:
    problems.append(TRACK_PROBLEM)
  affirmation = HUMAN_AFFIRMATION_SECTION_RE.search(text)
  affirmed = bool(
      affirmation and HUMAN_AFFIRMATION_RE.search(affirmation.group(1))
  )
  if not affirmed:
    problems.append(AFFIRMATION_PROBLEM)
  verification = VERIFICATION_SECTION_RE.search(text)
  if verification and not verification.group(1).strip():
    problems.append(VERIFICATION_PROBLEM)
  return TemplateCheck(track=track, affirmed=affirmed, problems=tuple(problems))


def validate_pr_template(body: str) -> list[str]:
  """Returns the template problems for a PR body; empty when it conforms."""
  return list(check_pr_template(body).problems)


def main() -> int:
  check = check_pr_template(os.environ.get("PR_BODY", ""))
  result = json.dumps(dataclasses.asdict(check), separators=(",", ":"))
  output_path = os.environ.get("GITHUB_OUTPUT")
  if output_path:
    with open(output_path, "a", encoding="utf-8") as handle:
      handle.write(f"result={result}\n")
  sys.stdout.write(result + "\n")
  return 0


if __name__ == "__main__":
  sys.exit(main())
