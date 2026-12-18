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

"""Static contract tests for Format Module descriptors and symmetric skill delegation."""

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


def test_resolver_lists_classic_first_and_documents_host_extension_hook() -> None:
  """Verifies resolver.md puts classic first, omits (Recommended), and defines the host hook."""
  resolver_path = ROOT / "resources/formats/resolver.md"
  assert resolver_path.is_file()
  text = resolver_path.read_text(encoding="utf-8")
  assert "(Recommended)" not in text
  assert "resources/formats/classic.md" in text
  assert "resources/formats/openspec.md" in text
  assert "${CLAUDE_PLUGIN_ROOT}/resources/formats/resolver.md" in text
  assert "~/.gemini/config/plugins/egm/resources/formats/resolver.md" in text
  assert "resources/execution_instructions.md" not in text, (
      "resolver.md must carry self-contained path hints instead of referencing execution_instructions.md circularly"
  )
  assert "host-registered" in text.lower()
  assert "untrusted" in text.lower()
  assert "unreadable" in text.lower()
  assert "openspec/config.yml" in text
  assert "Audit docs/designs/" in text
  assert "Audit openspec/specs/" in text
  assert "Audit both" in text
  assert "inside `/egm-drift-report`" in text
  assert "Explicit target path first" in text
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
  pack_module = runpy.run_path(str(REPO_PACK := ROOT / "scripts/pack_plugin.py"))
  assert REPO_PACK.is_file()
  required_shared = set(pack_module["REQUIRED_SHARED"])
  shared = set(pack_module["SHARED"])
  assert "resources/formats/*.md" in shared
  for descriptor in FORMAT_DESCRIPTORS:
    assert descriptor in required_shared, (
        f"{descriptor} missing from scripts/pack_plugin.py REQUIRED_SHARED"
    )


def test_symmetric_format_delegation_contract() -> None:
  """Verifies plugin-root registration, classic.md parity, and wired skills."""
  exec_text = (ROOT / "resources/execution_instructions.md").read_text(
      encoding="utf-8"
  )
  assert "resources/formats/*.md" in exec_text
  assert "format modules" in exec_text.lower()
  assert "never the current working directory" in exec_text.lower()
  classic_text = (ROOT / "resources/formats/classic.md").read_text(
      encoding="utf-8"
  )
  for expected in (
      "docs/designs/<feature_name>.md",
      "design_draft.md",
      "*Drafted with EGM*",
      "## Implementation Plan",
      "## Work Breakdown",
      "## Implementation Steps",
      "docs/designs/**/*.md",
      "full single file (`1..EOF`)",
  ):
    assert expected in classic_text, f"classic.md missing {expected!r}"
  openspec_text = (ROOT / "resources/formats/openspec.md").read_text(
      encoding="utf-8"
  )
  for expected in (
      ">=1.2.0, <2.0.0",
      "@fission-ai/openspec@^1.2.0",
      "openspec/config.yml",
      "CI=1",
      "`state`, `progress`, and `missingArtifacts`",
      "Target Scope & File Boundary",
  ):
    assert expected in openspec_text, f"openspec.md missing {expected!r}"
  assert "npm install -g @fission-ai/openspec`" not in openspec_text, (
      "openspec.md must pin install hints to @fission-ai/openspec@^1.2.0 in v1"
  )
  for skill_path in sorted((ROOT / "skills").glob("*/SKILL.md")):
    text = skill_path.read_text(encoding="utf-8")
    if "resources/formats/resolver.md" not in text:
      continue
    skill = skill_path.parent.name
    assert "unreadable" in text.lower(), (
        f"{skill}/SKILL.md missing blocking unreadable safeguard"
    )
    assert "../../resources/execution_instructions.md" in text, (
        f"{skill}/SKILL.md must link ../../resources/execution_instructions.md directly"
    )
    assert "../../resources/formats/resolver.md" in text, (
        f"{skill}/SKILL.md must link ../../resources/formats/resolver.md directly"
    )
    assert "${CLAUDE_PLUGIN_ROOT}/resources/execution_instructions.md" in text, (
        f"{skill}/SKILL.md must carry ${{CLAUDE_PLUGIN_ROOT}}/resources/execution_instructions.md hint"
    )
    assert "~/.gemini/config/plugins/egm/resources/execution_instructions.md" in text, (
        f"{skill}/SKILL.md must carry ~/.gemini/config/plugins/egm/resources/execution_instructions.md hint"
    )
    assert "${CLAUDE_PLUGIN_ROOT}/resources/formats/resolver.md" in text, (
        f"{skill}/SKILL.md must carry ${{CLAUDE_PLUGIN_ROOT}}/resources/formats/resolver.md hint"
    )
    assert "~/.gemini/config/plugins/egm/resources/formats/resolver.md" in text, (
        f"{skill}/SKILL.md must carry ~/.gemini/config/plugins/egm/resources/formats/resolver.md hint"
    )
    assert "<plugin-root>/resources/formats/resolver.md" not in text, (
        f"{skill}/SKILL.md should use concrete relative links instead of <plugin-root>/resources/formats/resolver.md"
    )
    assert "openspec" not in text.lower(), (
        f"{skill}/SKILL.md must stay format-generic and not reference openspec"
    )
    assert "classic.md" not in text.lower(), (
        f"{skill}/SKILL.md must stay format-generic and not hardcode classic.md"
    )
    assert "instructions apply" not in text, (
        f"{skill}/SKILL.md should delegate format CLI rules to its Format Module"
    )
    if skill == "egm-draft":
      assert "ActiveFormatModule" in text
      assert "re-read" in text.lower(), (
          "egm-draft/SKILL.md must re-read the active Format Module across drafting turns"
      )
