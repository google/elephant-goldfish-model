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

"""Validate the GitHub issue forms and the docs that link to them."""

from pathlib import Path
import re

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_DIR = ROOT / ".github/ISSUE_TEMPLATE"
FORMS = {
    "bug_report.yml": "Bug",
    "feature_proposal.yml": "Feature",
    "task.yml": "Task",
}
DOCS_LINKING_TEMPLATES = (
    "CONTRIBUTING.md",
    "AI_POLICY.md",
    "ACCESSIBILITY.md",
    "docs/getting_started.md",
)
IGNORED_DIRS = {
    ".git", ".astro", ".claude", ".venv", "node_modules", "dist", "__pycache__"}


def form(name: str) -> dict:
  return yaml.safe_load((TEMPLATE_DIR / name).read_text(encoding="utf-8"))


def fields(name: str) -> list:
  return [item for item in form(name)["body"] if item["type"] != "markdown"]


def test_only_yaml_forms_and_chooser_config_exist() -> None:
  assert {p.name for p in TEMPLATE_DIR.iterdir()} == set(FORMS) | {"config.yml"}
  assert yaml.safe_load((TEMPLATE_DIR / "config.yml").read_text(encoding="utf-8"))[
      "blank_issues_enabled"] is False


@pytest.mark.parametrize("name,issue_type", FORMS.items())
def test_forms_keep_native_type_and_required_core_fields(
    name: str, issue_type: str) -> None:
  data = form(name)
  assert data["name"] and data["description"]
  assert data["type"] == issue_type
  form_fields = fields(name)
  assert len(form_fields) >= 3
  ids = [item["id"] for item in form_fields]
  assert len(ids) == len(set(ids)), f"{name}: duplicate field ids"
  for item in form_fields:
    assert item["type"] == "textarea"
    assert item["id"] and item["attributes"]["label"]
    assert isinstance(item["validations"]["required"], bool)
  assert all(item["validations"]["required"] for item in form_fields[:3])


def test_bug_evidence_is_optional_and_sanitized() -> None:
  evidence = fields("bug_report.yml")[-1]
  assert evidence["id"] == "evidence"
  assert evidence["validations"]["required"] is False
  assert "Remove secrets" in evidence["attributes"]["description"]


def test_feature_inquiry_keeps_design_gates() -> None:
  notice = form("feature_proposal.yml")["body"][0]
  assert notice["type"] == "markdown"
  for gate in ("design-ready", "pr-ready", "Refs #<issue>", "Closes #<issue>"):
    assert gate in notice["attributes"]["value"]


@pytest.mark.parametrize("doc", DOCS_LINKING_TEMPLATES)
def test_docs_link_to_existing_forms(doc: str) -> None:
  text = (ROOT / doc).read_text(encoding="utf-8")
  referenced = set(re.findall(r"template=([\w.-]*[\w-])", text))
  referenced |= set(re.findall(r"ISSUE_TEMPLATE/([\w.-]*[\w-])", text))
  assert referenced, f"{doc} should link to an issue form"
  assert referenced <= set(FORMS), referenced


def test_all_markdown_docs_use_existing_forms() -> None:
  for path in sorted(ROOT.rglob("*.md")):
    if any(part in IGNORED_DIRS for part in path.relative_to(ROOT).parts):
      continue
    text = path.read_text(encoding="utf-8")
    referenced = set(re.findall(r"template=([\w.-]*[\w-])", text))
    referenced |= set(re.findall(r"ISSUE_TEMPLATE/([\w.-]*[\w-])", text))
    assert referenced <= set(FORMS), (
        f"{path.relative_to(ROOT)} references unknown issue templates: "
        f"{sorted(referenced - set(FORMS))}"
    )
