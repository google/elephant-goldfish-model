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

"""One-command version bumps across every versioned manifest."""

import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def bump(monkeypatch: pytest.MonkeyPatch) -> dict:
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    return runpy.run_path(str(ROOT / "scripts/bump_version.py"))


@pytest.fixture
def repo(bump: dict, tmp_path: Path) -> Path:
    for name in bump["HOST_MANIFESTS"]:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, tmp_path / name)
    return tmp_path


def _snapshot(bump: dict, root: Path) -> dict:
    return {name: (root / name).read_text() for name in bump["HOST_MANIFESTS"]}


def _next_tag() -> tuple[str, str]:
    major, minor, _ = json.loads((ROOT / "plugin.json").read_text())["version"].split(".")
    version = f"{major}.{int(minor) + 1}.0"
    return f"v{version}", version


def test_bump_updates_only_version_fields(bump: dict, repo: Path) -> None:
    before = _snapshot(bump, repo)
    tag, version = _next_tag()
    assert bump["bump"](repo, tag) == list(bump["HOST_MANIFESTS"])
    for name, text in before.items():
        updated = (repo / name).read_text()
        old = json.loads(text)
        new = json.loads(updated)
        assert new["version"] == version
        assert {**old, "version": version} == new
        changed = [(a, b) for a, b in zip(text.splitlines(), updated.splitlines()) if a != b]
        assert len(changed) == 1 and len(text.splitlines()) == len(updated.splitlines())
        assert updated.endswith("\n") == text.endswith("\n")


@pytest.mark.parametrize("newline", [b"\n", b"\r\n"])
def test_bump_preserves_line_endings(bump: dict, repo: Path, newline: bytes) -> None:
    original = newline.join([b"{", b'  "version": "0.1.0",', b'  "name": "egm"', b"}", b""])
    for name in bump["HOST_MANIFESTS"]:
        (repo / name).write_bytes(original)

    bump["bump"](repo, "v0.2.0")

    for name in bump["HOST_MANIFESTS"]:
        assert (repo / name).read_bytes() == original.replace(b"0.1.0", b"0.2.0")


def test_bumped_manifests_pass_release_validation(bump: dict, repo: Path) -> None:
    tag, version = _next_tag()
    bump["bump"](repo, tag)
    release = runpy.run_path(str(ROOT / "scripts/prepare_release.py"))
    assert release["version_for_tag"](repo, tag) == version


@pytest.mark.parametrize("tag", ["0.9.0", "v01.1.0", "v0.9.0-rc.1", "v0.9", "v0.9.0\n"])
def test_reject_malformed_tag_without_edits(bump: dict, repo: Path, tag: str) -> None:
    before = _snapshot(bump, repo)
    with pytest.raises(ValueError, match="Tag must"):
        bump["bump"](repo, tag)
    assert _snapshot(bump, repo) == before


def test_reject_same_or_older_version(bump: dict, repo: Path) -> None:
    current = json.loads((repo / "plugin.json").read_text())["version"]
    before = _snapshot(bump, repo)
    for tag in (f"v{current}", "v0.0.0"):
        with pytest.raises(ValueError, match="must be newer"):
            bump["bump"](repo, tag)
    assert _snapshot(bump, repo) == before


def _write_all(bump: dict, root: Path, version: str = "0.1.0") -> None:
    for name in bump["HOST_MANIFESTS"]:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(json.dumps({"name": "egm", "version": version}) + "\n")


@pytest.mark.parametrize("bad, message", [
    ('{"version": "0.2.0"}', "disagree"),
    ('{"version": 1}', "string version"),
    ('["0.1.0"]', "JSON object"),
    ('{"version": "0.1.0",', "invalid JSON"),
    ('{"version": "0.1.0", "meta": {"version": "0.1.0"}}', "exactly one"),
])
def test_reject_inconsistent_or_malformed_manifest_without_edits(
    bump: dict, tmp_path: Path, bad: str, message: str,
) -> None:
    _write_all(bump, tmp_path)
    last = bump["HOST_MANIFESTS"][-1]
    (tmp_path / last).write_text(bad)
    before = _snapshot(bump, tmp_path)
    with pytest.raises(ValueError, match=message):
        bump["bump"](tmp_path, "v0.3.0")
    assert _snapshot(bump, tmp_path) == before


def test_reject_malformed_current_version(bump: dict, tmp_path: Path) -> None:
    _write_all(bump, tmp_path, "0.1")
    with pytest.raises(ValueError, match="not MAJOR.MINOR.PATCH"):
        bump["bump"](tmp_path, "v0.3.0")


def test_reject_missing_manifest(bump: dict, tmp_path: Path) -> None:
    _write_all(bump, tmp_path)
    (tmp_path / bump["HOST_MANIFESTS"][-1]).unlink()
    before = {name: (tmp_path / name).read_text() for name in bump["HOST_MANIFESTS"][:-1]}
    with pytest.raises(FileNotFoundError):
        bump["bump"](tmp_path, "v0.3.0")
    assert {name: (tmp_path / name).read_text() for name in before} == before


def test_cli_exits_nonzero_on_invalid_tag() -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/bump_version.py"), "--tag", "0.3.0"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "error: Tag must" in result.stderr
