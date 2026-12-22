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

# Skills wired to resources/formats/resolver.md; each stacked skill-wiring PR
# adds its skill name here so dropped or misspelled links never silently skip.
WIRED_SKILLS: frozenset[str] = frozenset({
    "egm-resolve",
    "egm-review",
    "egm-review-loop",
})


def test_resolver_lists_classic_first_and_enforces_builtin_trust_boundary() -> None:
  """Verifies resolver.md puts classic first, omits (Recommended), and restricts v1 to built-in modules."""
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
  assert "host-registered" not in text.lower(), (
      "Priority 0 host-registered extension hook is deferred past v1"
  )
  assert "untrusted" in text.lower()
  assert "unreadable" in text.lower()
  assert "<plugin-root>/resources/formats/" in text
  assert "CLAUDE.md" in text and "AGENTS.md" in text and ".windsurf/rules/**" in text
  assert "openspec/config.yml" in text
  assert "Audit docs/designs/" in text
  assert "Audit openspec/specs/" in text
  assert "Audit both" in text
  assert "inside `/egm-drift-report`" in text
  assert "Explicit target path first" in text
  assert "collapse `.` and `..`" in text
  assert "stopping at the repository root" in text
  assert "case-insensitively" in text
  assert "checked at repository root" in text.lower()
  assert "reminder (`lite` vs. `full`)" in text
  assert "outside `/egm-drift-report`" in text
  assert "architecture and decisions design" in text
  assert "decisions-only design" not in text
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
  pack_path = ROOT / "scripts/pack_plugin.py"
  pack_module = runpy.run_path(str(pack_path))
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
      "OPENSPEC_TELEMETRY=0",
      "NO_COLOR=1",
      "CI=1",
      "openspec/config.yaml",
      "openspec/config.yml",
      'source == "package"',
      "^[a-z][a-z0-9]*(-[a-z0-9]+)*$",
      "{proposal, specs, design, tasks}",
      "`state`, `progress`, and `missingArtifacts`",
      "`progress.total == 0`",
      "halt unconditionally",
      "never** during read-only `/egm-review`",
      "non-relative `PATH` entries",
      "`realpath`",
      "verified absolute executable path",
      "openspec/changes/<slug>/specs/<capability>/spec.md",
      ".openspec.yaml",
      "openspec/specs/**",
      "openspec/changes/archive/**",
      "openspec/schemas/**",
  ):
    assert expected in openspec_text, f"openspec.md missing {expected!r}"
  assert re.search(
      r"do \*\*not\*\*[\s\S]{0,40}require a classic `Target Scope & File Boundary`",
      openspec_text,
  ), "openspec.md must state Implementation Readiness does not require classic Target Scope & File Boundary"
  assert "component layout" in openspec_text and "data/control flow" in openspec_text, (
      "openspec.md Step 4 must instruct design.md to capture component layout and data/control flow for non-trivial changes"
  )
  feature_standard_text = (
      ROOT / "resources/document_standards/feature-spec-standard.md"
  ).read_text(encoding="utf-8")
  assert "Rejected by author:" in feature_standard_text, (
      "feature-spec-standard.md must explicitly allow 'Rejected by author:' rationales"
  )
  assert "specs/**/spec.md" not in openspec_text, (
      "openspec.md FeatureScope must use single-segment specs/<capability>/spec.md"
  )
  assert ".windsurf/rules/egm.md" not in openspec_text, (
      "openspec.md must not reference unbundled workspace-relative .windsurf/rules/egm.md"
  )
  assert re.search(
      r"npm install -g @fission-ai/openspec(?!@\^1\.2\.0\b)", openspec_text
  ) is None, (
      "openspec.md must pin every install hint to @fission-ai/openspec@^1.2.0 in v1"
  )
  wired_found = {
      skill_path.parent.name
      for skill_path in (ROOT / "skills").glob("*/SKILL.md")
      if "resources/formats/resolver.md"
      in skill_path.read_text(encoding="utf-8")
  }
  assert wired_found == WIRED_SKILLS, (
      f"Wired skills mismatch: found {sorted(wired_found)}, expected {sorted(WIRED_SKILLS)}"
  )
  for skill in sorted(WIRED_SKILLS):
    text = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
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
    if skill == "egm-review":
      assert "Intent Check" in text and "What this proposes" in text, (
          "egm-review/SKILL.md must carry Stage 6's Intent Check paraphrase into consolidated_review_report.md"
      )
    if skill == "egm-resolve":
      assert "**Active Scope Files:**" in text and "repeat `Location` / `Change`" in text, (
          "egm-resolve/SKILL.md must format multi-file scope lists cleanly and support multi-file edits"
      )


STYLE_SYNTAX_GUARD_TOKENS = (
    "ADDED",
    "MODIFIED",
    "REMOVED",
    "RENAMED",
    "### Requirement:",
    "#### Scenario:",
    "REQ-0001",
    "{#anchor}",
    "FROM:",
    "TO:",
    "Rejected by author:",
    "**Reason**:",
    "**Migration**:",
    "**BREAKING**",
    "SHALL",
    "SHALL NOT",
    "MUST",
    "MUST NOT",
    "SHOULD",
    "SHOULD NOT",
    "MAY",
    "GIVEN",
    "WHEN",
    "THEN",
    "AND",
    "- [ ]",
    "- [x]",
    "- [X]",
    "<!-- ... -->",
)

REVIEWER_PERSONAS = (
    "codebase_details.md",
    "comprehension.md",
    "design_critic.md",
    "implementation_readiness.md",
    "inventive_catalyst.md",
    "structural.md",
    "style.md",
    "zoom_out.md",
)


def test_style_agent_contains_structured_syntax_guard_tokens() -> None:
  """Verifies agents/style.md preserves structured specification syntax and prose auditing."""
  style_lines = (ROOT / "agents/style.md").read_text(encoding="utf-8").splitlines()
  guard_lines = [
      line for line in style_lines if line.startswith("* **Structured-Syntax Guard**:")
  ]
  assert len(guard_lines) == 1, (
      f"Expected exactly one Structured-Syntax Guard line in agents/style.md, found {len(guard_lines)}"
  )
  guard_line = guard_lines[0]
  guard_code_spans = set(re.findall(r"`([^`]+)`", guard_line))
  missing = [token for token in STYLE_SYNTAX_GUARD_TOKENS if token not in guard_code_spans]
  assert not missing, (
      f"agents/style.md Structured-Syntax Guard missing backticked tokens: {missing}"
  )
  assert "Continue auditing" in guard_line, (
      "agents/style.md Structured-Syntax Guard must keep surrounding natural-language prose auditing active"
  )
  for action in ("DROP", "CALIBRATE", "RELOCATE", "KEEP"):
    assert action in guard_code_spans, (
        f"agents/style.md Structured-Syntax Guard must preserve {action!r} claim-calibration tag"
    )


def test_agents_have_no_openspec_format_coupling() -> None:
  """Verifies canonical agent prompts contain zero format-specific coupling."""
  agent_files = sorted((ROOT / "agents").glob("*.md"))
  assert agent_files
  for agent_file in agent_files:
    lower = agent_file.read_text(encoding="utf-8").lower()
    assert "openspec" not in lower, f"{agent_file.name} must not reference openspec"
    assert "classic.md" not in lower, f"{agent_file.name} must not hardcode classic.md"
    assert "proposal.md" not in lower, f"{agent_file.name} must not reference proposal.md"


def test_agents_multi_file_scope_citation_and_scratch_contract() -> None:
  """Verifies reviewer personas and synthesizer enforce multi-file scope, citations, and ScratchDir safety."""
  citation_format = "<repo-relative-path> (lines X-Y, <section>)"
  for persona_name in REVIEWER_PERSONAS:
    persona_path = ROOT / "agents" / persona_name
    assert persona_path.is_file(), f"Missing reviewer persona: {persona_name}"
    text = persona_path.read_text(encoding="utf-8")
    assert "(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)" in text, (
        f"{persona_name} must accept (ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)"
    )
    assert "outside `ActiveScopeFiles`" in text, (
        f"{persona_name} must scope ReadOnlyContextFiles suppression to ranges outside ActiveScopeFiles"
    )
    assert citation_format in text, (
        f"{persona_name} must require {citation_format!r} citations"
    )

  synth_text = (ROOT / "agents/synthesizer.md").read_text(encoding="utf-8")
  synth_lower = synth_text.lower()
  assert "line range" in synth_lower and "outside `activescopefiles`" in synth_lower, (
      "agents/synthesizer.md must filter ReadOnlyContextFiles by path and line range outside ActiveScopeFiles"
  )
  assert citation_format in synth_text, (
      f"agents/synthesizer.md must require {citation_format!r} citations"
  )
  review_section = synth_text.split("## IF Mode: REVIEW", maxsplit=1)[1]
  spawn_lines = [
      line
      for line in review_section.splitlines()
      if line.startswith("1. **Subagent Spawning**:")
  ]
  assert len(spawn_lines) == 1, "Missing Mode: REVIEW Subagent Spawning step in agents/synthesizer.md"
  assert "caller-supplied `Standards`" in spawn_lines[0], (
      "agents/synthesizer.md Mode: REVIEW Step 1 must explicitly forward caller-supplied Standards"
  )
  assert "`GoldfishContext`" in spawn_lines[0], (
      "agents/synthesizer.md Mode: REVIEW Step 1 must explicitly forward GoldfishContext"
  )
  assert "`ScratchDir`" in spawn_lines[0], (
      "agents/synthesizer.md Mode: REVIEW Step 1 must accept ScratchDir"
  )
  assert synth_text.count("defaulting to the working directory only when `ScratchDir` is omitted") == 2, (
      "agents/synthesizer.md must document the omitted-ScratchDir fallback in both BRAINSTORM and REVIEW modes"
  )
  assert synth_text.count("spawn no subagents, write nothing and notify the Elephant") == 2, (
      "agents/synthesizer.md must fail closed before spawning subagents in both BRAINSTORM and REVIEW modes when the resolved output directory is excluded"
  )
  claude_synth = (ROOT / ".claude-plugin/agents/synthesizer.md").read_text(encoding="utf-8")
  assert "ScratchDir" in claude_synth and "spawn no subagents, write nothing and notify the parent" in claude_synth, (
      ".claude-plugin/agents/synthesizer.md must accept task ScratchDir and fail closed before spawning subagents"
  )
  assert "## Summary" in synth_text and "**Active Scope Files:**" in synth_text, (
      "agents/synthesizer.md must include a severity-by-file Summary table and readable multi-file Active Scope Files layout"
  )
  for readiness_persona in ("implementation_readiness.md", "codebase_details.md"):
    readiness_text = (ROOT / "agents" / readiness_persona).read_text(encoding="utf-8")
    assert "Semantic criteria in `Target Standard`" in readiness_text, (
        f"agents/{readiness_persona} must allow Target Standard semantic criteria across combined ActiveScopeFiles and ReadOnlyContextFiles"
    )
