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

"""Keeps quickstart install commands in step with the harness guide.

The install section of docs/harnesses.md is the one place for full native
install steps and host limits. The README, the website install page, and the
home page show a few of its commands. Each copy must still match the guide and
link to it.
"""

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
GUIDE = ROOT / "docs" / "harnesses.md"
GUIDE_URL = (
    "https://github.com/google/elephant-goldfish-model/blob/main/"
    "docs/harnesses.md#install"
)
SH_BLOCK = re.compile(r"```sh\n(.*?)```", re.DOTALL)
HOME_COPY = re.compile(r"copy: (['`])(.*?)\1")


def _guide_commands() -> set[str]:
  """Returns each command in the guide's install table, split on `&&`."""
  text = GUIDE.read_text(encoding="utf-8")
  section = text.split("## Install", 1)[1].split("\n## ", 1)[0]
  commands = set()
  rows = [line for line in section.splitlines() if line.startswith("|")]
  for cell in re.findall(r"`([^`]+)`", "\n".join(rows)):
    commands.update(part.strip() for part in cell.split("&&"))
  return commands


def _shell_lines(text: str) -> list[str]:
  """Returns the lines of every sh block in a Markdown file."""
  return [
      line.strip()
      for block in SH_BLOCK.findall(text)
      for line in block.splitlines()
      if line.strip()
  ]


def _home_commands() -> list[str]:
  """Returns the copy-button commands on the website home page."""
  source = (ROOT / "site" / "src" / "components" / "Home.astro").read_text(
      encoding="utf-8")
  repo = re.search(r"const repo = '([^']+)'", source).group(1)
  commands = []
  for _, value in HOME_COPY.findall(source):
    value = value.replace("${repo}", repo).replace("\\\\\\n", "&&")
    commands.extend(part.strip(" &") for part in value.split("&&"))
  return [command for command in commands if " " in command]


def test_quickstart_commands_match_the_install_guide() -> None:
  """Every copied install command appears in the harness guide's table."""
  guide = _guide_commands()
  readme = (ROOT / "README.md").read_text(encoding="utf-8")
  readme_install = readme.split("## Install", 1)[1].split("\n## ", 1)[0]
  site = (ROOT / "docs" / "site" / "install.md").read_text(encoding="utf-8")
  copies = {
      "README.md": _shell_lines(readme_install),
      "docs/site/install.md": _shell_lines(site),
      "site/src/components/Home.astro": _home_commands(),
  }
  for source, commands in copies.items():
    assert commands, f"{source}: no install commands found"
    for command in commands:
      assert command in guide, (
          f"{source}: `{command}` is not in docs/harnesses.md#install")


def test_quickstarts_link_to_the_install_guide() -> None:
  """README and website install page point to the full install guide."""
  readme = (ROOT / "README.md").read_text(encoding="utf-8")
  readme_install = readme.split("## Install", 1)[1].split("\n## ", 1)[0]
  assert "](docs/harnesses.md#install)" in readme_install
  site = (ROOT / "docs" / "site" / "install.md").read_text(encoding="utf-8")
  assert f"]({GUIDE_URL})" in site
