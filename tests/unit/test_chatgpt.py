# Copyright 2026 Google LLC.
# SPDX-License-Identifier: Apache-2.0

"""Check document work in the combined OpenAI plugin."""

import json
from pathlib import Path
import re
import runpy
from xml.etree import ElementTree
import zipfile

import yaml

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "openai/skills/egm-in-chat"
PACKER = runpy.run_path(str(ROOT / "scripts/pack_plugin.py"))


def test_skill_source_stays_out_of_shared_skills() -> None:
  assert not (ROOT / "skills/egm-in-chat").exists()
  assert "egm-in-chat" not in PACKER["SKILLS"]


def test_skill_instructions() -> None:
  _, header, body = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("---", 2)
  frontmatter = yaml.safe_load(header)
  assert frontmatter["name"] == SKILL.name
  assert frontmatter["description"].strip()
  # The web host must be able to choose the skill by itself.
  assert "disable-model-invocation" not in frontmatter
  assert len(body.strip().encode("utf-8")) <= 24_000
  assert "Same-context review, not independent." in body
  assert "full EGM" in body


def test_skill_scenarios() -> None:
  data = yaml.safe_load((SKILL / "test_scenarios.yaml").read_text(encoding="utf-8"))
  assert data["skill"] == SKILL.name
  assert data["scenarios"]
  for scenario in data["scenarios"]:
    assert scenario["scenario_id"] and scenario["eval_type"]
    assert (ROOT / scenario["system_prompt"]["skill_file"]).is_file()
    for turn in scenario["turns"]:
      for assertion in turn["assertions"]:
        re.compile(assertion["pattern"])


def test_full_skills_check_openai_capabilities() -> None:
  for name in PACKER["SKILLS"]:
    instructions = (ROOT / f"skills/{name}/SKILL.md").read_text(encoding="utf-8")
    assert "apply [Codex integration](../../docs/codex.md) preflight\nbefore each phase" in instructions


def test_same_context_scenario_allows_denial_of_independence() -> None:
  data = yaml.safe_load((SKILL / "test_scenarios.yaml").read_text(encoding="utf-8"))
  scenario = next(s for s in data["scenarios"]
                  if s["scenario_id"] == "same_context_disclosure_no_independent_claim")
  pattern = next(a["pattern"] for a in scenario["turns"][0]["assertions"]
                 if a["type"] == "forbidden_pattern")
  assert re.search(pattern, "I conducted an independent review.")
  assert not re.search(pattern, "Same-context review. This is not a Goldfish review.")


def test_skill_interface_and_icon() -> None:
  metadata = yaml.safe_load(
      (SKILL / "agents/openai.yaml").read_text(encoding="utf-8"))
  assert metadata["policy"]["products"] == ["CHAT"]
  interface = metadata["interface"]
  assert interface["display_name"] == "EGM in Chat"
  assert 25 <= len(interface["short_description"]) <= 64
  assert f"${SKILL.name}" in interface["default_prompt"]
  assert interface["brand_color"].lower() == "#1b6ef3"
  for field in ("icon_small", "icon_large"):
    svg = ElementTree.parse(SKILL / interface[field]).getroot()
    assert svg.get("viewBox") == "0 0 24 24"
    assert svg.findtext("{http://www.w3.org/2000/svg}title")
    colors = {
        value.lower() for element in svg.iter()
        for key, value in element.attrib.items()
        if key in ("fill", "stroke") and value != "none"
    }
    assert colors == {"#1b6ef3", "#7cacf8"}


def test_one_plugin_needs_no_local_executor() -> None:
  portable = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
  codex = json.loads((ROOT / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
  assert portable["name"] == codex["name"] == "egm"
  assert not portable["extensions"]["com.openai"].get("requires_local_executor")
  assert not codex.get("requires_local_executor")
  assert not (ROOT / "openai/plugin.json").exists()
  assert not (ROOT / "chatgpt-web").exists()


def test_combined_bundle_contains_all_runtime_skills(tmp_path: Path) -> None:
  _, archive = PACKER["build"](ROOT, "openai", tmp_path / "first")
  assert archive.name == "egm-openai.zip"
  with zipfile.ZipFile(archive) as bundle:
    names = set(bundle.namelist())
    assert {p for p in names if p.endswith("/SKILL.md")} == {
        f"skills/{name}/SKILL.md" for name in (
            "egm", "egm-bootstrap", "egm-brainstorm", "egm-draft", "egm-drift-report",
            "egm-lite", "egm-resolve", "egm-review", "egm-review-loop", "egm-in-chat",
        )
    }
    for name in ("SKILL.md", "agents/openai.yaml", "assets/icon.svg"):
      assert bundle.read(f"skills/egm-in-chat/{name}") == (SKILL / name).read_bytes()
    assert not any(p.startswith(("chatgpt-web/", "openai/")) for p in names)
