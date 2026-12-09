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

"""Keep documented EGM commands and canonical skill icons synchronized."""

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
COMMAND = re.compile(r"(?<![\w./:-])/(?:egm:)?(egm-[a-z0-9-]+)\b")


def shipped_skills() -> set[str]:
  return {
      path.name
      for path in (ROOT / "skills").iterdir()
      if path.is_dir() and (path / "SKILL.md").is_file()
  }


def test_shipped_skills_have_canonical_icons_and_metadata() -> None:
  for name in shipped_skills():
    skill = ROOT / "skills" / name
    assert (skill / "assets/icon.svg").is_file(), f"{name}: missing icon.svg"
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    assert re.search(r"^metadata:\n(?:  .*\n)*?  logo: assets/icon\.svg$",
                     text, re.MULTILINE), (
                         f"{name}: metadata.logo must be assets/icon.svg")


def test_documented_commands_name_shipped_skills() -> None:
  documents = [ROOT / "README.md", *(ROOT / "docs/site").rglob("*.md")]
  names = shipped_skills()
  for document in documents:
    commands = set(COMMAND.findall(document.read_text(encoding="utf-8")))
    unknown = commands - names
    assert not unknown, f"{document.relative_to(ROOT)}: unknown commands {unknown}"


def test_command_regex_ignores_urls_and_paths() -> None:
  sample = (
      "Use `/egm-review`, `/egm:egm-brainstorm`, and (/egm-lite), "
      "not https://github.com/n3wth/egm-dashboard or /skills/egm-removed."
  )
  assert COMMAND.findall(sample) == ["egm-review", "egm-brainstorm", "egm-lite"]


def test_unknown_documented_command_is_detected() -> None:
  unknown = set(COMMAND.findall("Run `/egm-unknown` for details.")) - shipped_skills()
  assert unknown == {"egm-unknown"}
