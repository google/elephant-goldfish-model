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

"""Static and live CLI contract tests for Format Modules and personas."""

import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests/fixtures/openspec"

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

REQUIRE_OPENSPEC_CLI = pytest.mark.skipif(
    shutil.which("openspec") is None
    and os.environ.get("EGM_REQUIRE_OPENSPEC_CLI") != "1",
    reason="openspec CLI not installed on PATH",
)


def _extract_json(stdout: str) -> dict:
  """Line-anchored JSON extraction matching resources/formats/openspec.md."""
  lines = stdout.splitlines()
  for idx, line in enumerate(lines):
    if line.lstrip().startswith(("{", "[")):
      candidate = "\n".join(lines[idx:])
      try:
        return json.loads(candidate)
      except json.JSONDecodeError:
        continue
  raise AssertionError(f"Could not extract JSON payload from stdout:\n{stdout}")


def _run_openspec(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
  """Invoke the openspec CLI from PATH with telemetry and color disabled."""
  openspec_bin = shutil.which("openspec")
  assert openspec_bin is not None, (
      "openspec CLI not found on PATH while EGM_REQUIRE_OPENSPEC_CLI=1"
  )
  env = {**os.environ, "OPENSPEC_TELEMETRY": "0", "NO_COLOR": "1"}
  return subprocess.run(
      [openspec_bin, *args],
      cwd=cwd,
      shell=False,
      capture_output=True,
      text=True,
      encoding="utf-8",
      env=env,
      timeout=60,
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


def test_format_aware_skills_delegate_symmetrically_to_format_resolver() -> None:
  """Verifies all format-aware skills delegate symmetrically via resolver.md."""
  exec_text = (ROOT / "resources/execution_instructions.md").read_text(
      encoding="utf-8"
  )
  assert "resources/formats/*.md" in exec_text
  classic_text = (ROOT / "resources/formats/classic.md").read_text(
      encoding="utf-8"
  )
  for expected in ("docs/designs/<feature_name>.md", "design_draft.md", "*Drafted with EGM*"):
    assert expected in classic_text, f"classic.md missing {expected!r}"
  for skill in (
      "egm-brainstorm",
      "egm-draft",
      "egm-review",
      "egm-review-loop",
      "egm-resolve",
      "egm-drift-report",
  ):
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
  draft_text = (ROOT / "skills/egm-draft/SKILL.md").read_text(encoding="utf-8")
  assert "ActiveFormatModule" in draft_text
  assert "re-read" in draft_text.lower(), (
      "egm-draft/SKILL.md must re-read the active Format Module across drafting turns"
  )


@REQUIRE_OPENSPEC_CLI
def test_openspec_cli_templates_contract(tmp_path: Path) -> None:
  """Verifies built-in spec-driven templates come from package source."""
  shutil.copytree(FIXTURES / "change_lite/openspec", tmp_path / "openspec")
  result = _run_openspec(
      ["templates", "--schema", "spec-driven", "--json"], cwd=tmp_path
  )
  assert result.returncode == 0, result.stdout + result.stderr
  payload = _extract_json(result.stdout)
  assert set(payload) == {"proposal", "specs", "design", "tasks"}
  assert all(entry.get("source") == "package" for entry in payload.values())


@REQUIRE_OPENSPEC_CLI
def test_openspec_change_lite_validates(tmp_path: Path) -> None:
  """Verifies sample-lite fixture passes openspec validate."""
  shutil.copytree(FIXTURES / "change_lite/openspec", tmp_path / "openspec")
  result = _run_openspec(
      ["validate", "sample-lite", "--type", "change", "--no-interactive", "--json"],
      cwd=tmp_path,
  )
  assert result.returncode == 0, result.stdout + result.stderr
  payload = _extract_json(result.stdout)
  items = payload["items"]
  assert len(items) == 1
  assert items[0]["id"] == "sample-lite"
  assert items[0]["valid"] is True


@REQUIRE_OPENSPEC_CLI
def test_openspec_change_full_validates_and_apply_ready(tmp_path: Path) -> None:
  """Verifies sample-full validates and reports apply state == ready."""
  shutil.copytree(FIXTURES / "change_lite/openspec", tmp_path / "openspec")
  change_dir = tmp_path / "openspec/changes/sample-full"
  (tmp_path / "openspec/changes/sample-lite").rename(change_dir)
  shutil.copyfile(FIXTURES / "change_full/tasks.md", change_dir / "tasks.md")

  validate_res = _run_openspec(
      ["validate", "sample-full", "--type", "change", "--no-interactive", "--json"],
      cwd=tmp_path,
  )
  assert validate_res.returncode == 0, validate_res.stdout + validate_res.stderr
  validate_payload = _extract_json(validate_res.stdout)
  assert validate_payload["items"][0]["valid"] is True

  apply_res = _run_openspec(
      ["instructions", "apply", "--change", "sample-full", "--json"],
      cwd=tmp_path,
  )
  assert apply_res.returncode == 0, apply_res.stdout + apply_res.stderr
  apply_payload = _extract_json(apply_res.stdout)
  assert apply_payload["state"] == "ready"
  assert apply_payload["progress"]["total"] >= 1


@REQUIRE_OPENSPEC_CLI
def test_openspec_invalid_delta_fails_validation(tmp_path: Path) -> None:
  """Verifies bad-delta fixture fails openspec validate with exit 1."""
  shutil.copytree(FIXTURES / "change_lite/openspec", tmp_path / "openspec")
  change_dir = tmp_path / "openspec/changes/bad-delta"
  (tmp_path / "openspec/changes/sample-lite").rename(change_dir)
  shutil.copyfile(
      FIXTURES / "invalid_delta/spec.md", change_dir / "specs/demo/spec.md"
  )

  result = _run_openspec(
      ["validate", "bad-delta", "--type", "change", "--no-interactive", "--json"],
      cwd=tmp_path,
  )
  assert result.returncode == 1, result.stdout + result.stderr
  payload = _extract_json(result.stdout)
  items = payload["items"]
  assert len(items) == 1
  assert items[0]["valid"] is False
  assert any(issue.get("level") == "ERROR" for issue in items[0].get("issues", []))
