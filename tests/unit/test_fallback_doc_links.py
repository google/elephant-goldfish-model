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

"""Unit tests for human-only fallback doc links and zero-tracking invariants."""

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]

FALLBACK_LINK_FILES = (
    ROOT / "resources" / "execution_instructions.md",
    ROOT / "skills" / "egm-brainstorm" / "SKILL.md",
    ROOT / "skills" / "egm-review" / "SKILL.md",
    ROOT / "skills" / "egm-review-loop" / "SKILL.md",
    ROOT / "openai" / "skills" / "egm-in-chat" / "SKILL.md",
)

BUNDLED_CONTENT_DIRS = (
    ROOT / "skills",
    ROOT / "openai" / "skills",
    ROOT / "agents",
    ROOT / "resources",
)

TRACKING_PARAM_RE = re.compile(r"[?&]utm_[a-z0-9_]+=", re.IGNORECASE)


def test_unsupported_harness_stops_link_to_install_guide_without_fetch() -> None:
  """Verifies unsupported-harness stop paths include clean human-only install link."""
  for path in FALLBACK_LINK_FILES:
    text = path.read_text(encoding="utf-8")
    assert "https://egm.dev/install" in text, (
        f"Missing https://egm.dev/install fallback link in {path.relative_to(ROOT)}"
    )
    assert "do not fetch" in text.lower(), (
        f"Missing no-fetch guardrail in {path.relative_to(ROOT)}"
    )


def test_bundled_plugin_content_contains_no_utm_tracking_parameters() -> None:
  """Verifies bundled skills, agents, and resources contain zero UTM parameters."""
  offenders = []
  for base in BUNDLED_CONTENT_DIRS:
    for path in sorted(base.rglob("*")):
      if not path.is_file():
        continue
      text = path.read_text(encoding="utf-8", errors="ignore")
      if TRACKING_PARAM_RE.search(text):
        offenders.append(str(path.relative_to(ROOT)))
  assert not offenders, f"Found UTM tracking parameters in bundled files: {offenders}"
