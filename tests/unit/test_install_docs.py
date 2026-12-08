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
SH_BLOCK = re.compile(r"^```(?:sh|bash|shell)\n(.*?)^```$", re.DOTALL | re.MULTILINE)
HOME_COPY = re.compile(r"""\bcopy:\s*(['"`])(.*?)\1""")


def _guide_commands() -> dict[str, set[str]]:
  """Returns the shell commands listed for each host in the install table."""
  text = GUIDE.read_text(encoding="utf-8")
  section = text.split("## Install", 1)[1].split("\n## ", 1)[0]
  commands = {}
  for host, shell in re.findall(r"^\| ([^|]+) \| `([^`]+)` \|$", section, re.M):
    commands[host] = {part.strip() for part in shell.split("&&")}
  return commands


def _shell_lines(text: str) -> list[str]:
  """Returns the lines of every shell block in a Markdown file."""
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
  """Each common quickstart copies the full command set from the guide."""
  guide = _guide_commands()
  common = guide["Claude Code"] | guide["Codex CLI"] | guide["Antigravity CLI"]
  readme = (ROOT / "README.md").read_text(encoding="utf-8")
  readme_install = readme.split("## Install", 1)[1].split("\n## ", 1)[0]
  site = (ROOT / "docs" / "site" / "install.md").read_text(encoding="utf-8")
  copies = {
      "README.md": _shell_lines(readme_install),
      "docs/site/install.md": _shell_lines(site),
      "site/src/components/Home.astro": _home_commands(),
  }
  for source, commands in copies.items():
    assert set(commands) == common, source

  for filename, heading, host in (
      ("claude.md", "## Invocation and resources", "Claude Code"),
      ("codex.md", "## Install and locate the plugin", "Codex CLI"),
      ("muse.md", "## Install and locate the plugin", "Muse"),
  ):
    text = (ROOT / "docs" / filename).read_text(encoding="utf-8")
    section = text.split(heading, 1)[1].split("\n## ", 1)[0]
    assert set(_shell_lines(section)) == guide[host], filename


def test_quickstarts_link_to_the_install_guide() -> None:
  """README and website install page point to the full install guide."""
  readme = (ROOT / "README.md").read_text(encoding="utf-8")
  readme_install = readme.split("## Install", 1)[1].split("\n## ", 1)[0]
  assert "](docs/harnesses.md#install)" in readme_install
  site = (ROOT / "docs" / "site" / "install.md").read_text(encoding="utf-8")
  assert f"]({GUIDE_URL})" in site
