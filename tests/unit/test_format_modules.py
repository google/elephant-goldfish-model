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

"""Static contract tests for Format Module descriptors and persona boundaries."""

from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parents[2]

MANDATORY_FORMAT_SECTIONS = (
    "## Identity",
    "## Detection Markers",
    "## Stage Artifacts",
    "## Review Scope Mapping",
    "## Validation Commands",
    "## Write Boundary",
    "## Drift Scope",
)

FORMAT_DESCRIPTORS = (
    "resources/formats/resolver.md",
    "resources/formats/classic.md",
    "resources/formats/openspec.md",
)

STYLE_SYNTAX_GUARD_TOKENS = (
    "ADDED",
    "MODIFIED",
    "REMOVED",
    "RENAMED",
    "SHALL",
    "SHALL NOT",
    "MUST",
    "MUST NOT",
    "SHOULD",
    "SHOULD NOT",
    "MAY",
    "Requirement:",
    "Scenario:",
    "GIVEN",
    "WHEN",
    "THEN",
    "AND",
    "FROM:",
    "TO:",
    "- [ ]",
    "- [x]",
    "- [X]",
    "REQ-0001",
    "{#",
    "<!--",
)


def test_resolver_lists_classic_first_and_documents_host_extension_hook() -> None:
  """Verifies resolver.md puts classic first, omits (Recommended), and defines the host hook."""
  resolver_path = ROOT / "resources/formats/resolver.md"
  assert resolver_path.is_file()
  text = resolver_path.read_text(encoding="utf-8")
  assert "(Recommended)" not in text
  assert "resources/formats/classic.md" in text
  assert "resources/formats/openspec.md" in text
  assert "host-registered" in text.lower()
  assert "untrusted" in text.lower()
  classic_match = re.search(r"^\s*-\s+`Classic\b", text, re.MULTILINE)
  openspec_match = re.search(r"^\s*-\s+`OpenSpec\b", text, re.MULTILINE)
  assert classic_match is not None, "Missing Classic option in greenfield gate"
  assert openspec_match is not None, "Missing OpenSpec option in greenfield gate"
  assert classic_match.start() < openspec_match.start(), (
      "Classic must be listed before OpenSpec in greenfield selector"
  )


def test_format_descriptors_define_mandatory_sections() -> None:
  """Verifies classic.md and openspec.md define all 7 mandatory H2 sections."""
  for rel_path in ("resources/formats/classic.md", "resources/formats/openspec.md"):
    path = ROOT / rel_path
    assert path.is_file(), f"Missing format descriptor: {rel_path}"
    headings = {
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.startswith("## ")
    }
    missing = [h for h in MANDATORY_FORMAT_SECTIONS if h not in headings]
    assert not missing, f"{rel_path} missing mandatory sections: {missing}"


def test_format_descriptors_registered_in_pack_plugin() -> None:
  """Verifies all three Format Module descriptors are required in packaging."""
  pack_module = runpy.run_path(str(ROOT / "scripts/pack_plugin.py"))
  required_shared = set(pack_module["REQUIRED_SHARED"])
  shared = set(pack_module["SHARED"])
  assert "resources/formats/*.md" in shared
  for descriptor in FORMAT_DESCRIPTORS:
    assert descriptor in required_shared, (
        f"{descriptor} missing from scripts/pack_plugin.py REQUIRED_SHARED"
    )


def test_style_agent_contains_structured_syntax_guard_tokens() -> None:
  """Verifies agents/style.md preserves structured specification syntax."""
  style_text = (ROOT / "agents/style.md").read_text(encoding="utf-8")
  missing = [token for token in STYLE_SYNTAX_GUARD_TOKENS if token not in style_text]
  assert not missing, f"agents/style.md missing structured-syntax tokens: {missing}"


def test_agents_have_no_openspec_format_coupling() -> None:
  """Verifies canonical agent prompts contain zero OpenSpec-specific coupling."""
  agent_files = sorted((ROOT / "agents").glob("*.md"))
  assert agent_files
  for agent_file in agent_files:
    text = agent_file.read_text(encoding="utf-8").lower()
    assert "openspec/" not in text, f"{agent_file.name} must not reference openspec/"
    assert "proposal.md" not in text, f"{agent_file.name} must not reference proposal.md"


def test_phase1_skills_delegate_symmetrically_to_format_resolver() -> None:
  """Verifies review, review-loop, resolve, and drift delegate symmetrically."""
  exec_text = (ROOT / "resources/execution_instructions.md").read_text(
      encoding="utf-8"
  )
  assert "resources/formats/*.md" in exec_text
  classic_text = (ROOT / "resources/formats/classic.md").read_text(
      encoding="utf-8"
  )
  for expected in ("docs/designs/<feature_name>.md", "design_draft.md", "*Drafted with EGM*"):
    assert expected in classic_text, f"classic.md missing {expected!r}"
  for skill in ("egm-review", "egm-review-loop", "egm-resolve", "egm-drift-report"):
    skill_path = ROOT / "skills" / skill / "SKILL.md"
    text = skill_path.read_text(encoding="utf-8")
    assert "resources/formats/resolver.md" in text, (
        f"{skill}/SKILL.md missing delegation to resources/formats/resolver.md"
    )
    assert "unreadable" in text.lower(), (
        f"{skill}/SKILL.md missing blocking unreadable safeguard"
    )
    assert "openspec/changes/archive" not in text, (
        f"{skill}/SKILL.md should delegate OpenSpec archive rules to openspec.md"
    )
    assert "instructions apply" not in text, (
        f"{skill}/SKILL.md should delegate OpenSpec CLI rules to openspec.md"
    )
