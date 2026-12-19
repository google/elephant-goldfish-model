# Copyright 2026 Google LLC.
# SPDX-License-Identifier: Apache-2.0

"""Check the read-only install diagnostic against whole and partial installs."""

import json
import os
from pathlib import Path
import runpy
import shutil
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = runpy.run_path(str(ROOT / "scripts/check_install.py"))
main = SCRIPT["main"]
PLUGIN = ("plugin.json", "LICENSE", "README.md", "skills", "agents", "resources",
          "docs", "assets")
CLAUDE_HOST = (".claude-plugin",)
posix_only = pytest.mark.skipif(sys.platform == "win32", reason="needs shell scripts")


def install(tmp_path: Path, names: tuple[str, ...] = PLUGIN) -> Path:
  root = tmp_path / "egm"
  root.mkdir()
  for name in names:
    source = ROOT / name
    if source.is_dir():
      shutil.copytree(source, root / name)
    else:
      shutil.copyfile(source, root / name)
  return root


def run(root: Path, capsys: pytest.CaptureFixture[str], *flags: str) -> tuple[int, str]:
  code = main(["--root", str(root), "--no-exec", *flags])
  return code, capsys.readouterr().out


def fake_claude(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: str) -> None:
  """Put a small `claude` executable first on PATH."""
  bin_dir = tmp_path / "bin"
  bin_dir.mkdir()
  script = bin_dir / "claude"
  script.write_text(f"#!/bin/sh\n{body}\n")
  script.chmod(0o755)
  monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")


def test_complete_install_passes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
  code, out = run(install(tmp_path), capsys)
  assert code == 0
  assert "[FAIL]" not in out
  assert "[PASS] resource: All" in out


def test_skills_only_install_names_missing_resources(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
  code, out = run(install(tmp_path, ("plugin.json", "skills")), capsys)
  assert code == 1
  assert "Missing agents/style.md" in out
  assert "Missing resources/execution_instructions.md" in out
  assert out.count("fix: Install the whole plugin") == 1


def test_missing_root_reports_folder_not_found(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
  with pytest.raises(SystemExit) as stopped:
    main(["--root", str(tmp_path / "nowhere"), "--no-exec"])
  assert stopped.value.code == 2
  err = capsys.readouterr().err
  assert "folder not found" in err
  assert "install the whole plugin" not in err.lower()


def test_missing_manifest_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
  root = install(tmp_path)
  (root / "plugin.json").unlink()
  code, out = run(root, capsys)
  assert code == 1
  assert "Missing plugin.json" in out


def test_truncated_skill_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
  root = install(tmp_path)
  skill = next(root.glob("skills/*/SKILL.md"))
  skill.write_text("no frontmatter here\n")
  code, out = run(root, capsys)
  assert code == 1
  assert f"{skill.relative_to(root)} lacks name or description" in out


def test_missing_skills_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
  root = install(tmp_path)
  shutil.rmtree(root / "skills")
  code, out = run(root, capsys)
  assert code == 1
  assert "No skills found" in out


def test_symlinked_resource_warns_without_failing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
  root = install(tmp_path)
  target = tmp_path / "elsewhere"
  shutil.move(root / "agents", target)
  (root / "agents").symlink_to(target, target_is_directory=True)
  code, out = run(root, capsys)
  assert code == 0
  assert "[WARN] resource: Symlinked path agents/" in out


def test_undetectable_capabilities_stay_unknown(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
  _, out = run(install(tmp_path), capsys)
  assert "[UNKNOWN] isolation:" in out
  assert "[PASS] isolation" not in out


def test_diagnostic_changes_nothing_and_prints_no_environment(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
  monkeypatch.setenv("EGM_FAKE_SECRET", "s3cr3t-value")
  root = install(tmp_path)
  before = sorted((p.relative_to(root), p.stat().st_mtime_ns) for p in root.rglob("*"))
  _, out = run(root, capsys, "--json")
  after = sorted((p.relative_to(root), p.stat().st_mtime_ns) for p in root.rglob("*"))
  assert before == after
  assert "s3cr3t-value" not in out


def test_json_output_is_machine_readable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
  code, out = run(install(tmp_path, ("plugin.json",)), capsys, "--json")
  report = json.loads(out)
  assert code == 1
  assert report["ok"] is False
  expected_version = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))["version"]
  assert report["version"] == expected_version
  assert {item["status"] for item in report["findings"]} >= {"PASS", "FAIL", "UNKNOWN"}


def test_older_install_is_unknown_not_failed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
  root = install(tmp_path)
  manifest = json.loads((root / "plugin.json").read_text(encoding="utf-8"))
  manifest["version"] = "0.0.1"
  (root / "plugin.json").write_text(json.dumps(manifest), encoding="utf-8")
  (root / "agents/zoom_out.md").unlink()
  code, out = run(root, capsys)
  assert code == 0
  assert "[FAIL]" not in out
  assert "[UNKNOWN] resource: Install is 0.0.1" in out
  assert "the comparison could not run" in out
  assert "[UNKNOWN] host-files: Host files were not checked" in out


def test_host_flag_is_reported_when_versions_differ(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
  root = install(tmp_path, PLUGIN + CLAUDE_HOST)
  manifest = json.loads((root / "plugin.json").read_text(encoding="utf-8"))
  manifest["version"] = "0.0.1"
  (root / "plugin.json").write_text(json.dumps(manifest), encoding="utf-8")
  code, out = run(root, capsys, "--host", "claude", "--json")
  report = json.loads(out)
  assert code == 0
  assert report["files_compared"] is False
  assert report["ok"] is False
  host_files = [item for item in report["findings"] if item["check"] == "host-files"]
  assert [item["status"] for item in host_files] == ["UNKNOWN"]
  assert "--host claude had no effect" in host_files[0]["detail"]


def test_ok_is_true_only_when_files_were_compared(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
  _, out = run(install(tmp_path), capsys, "--json")
  report = json.loads(out)
  assert report["files_compared"] is True
  assert report["ok"] is True


def test_host_flag_fails_when_host_files_are_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
  code, out = run(install(tmp_path), capsys, "--host", "claude")
  assert code == 1
  assert "Missing .claude-plugin/plugin.json for claude" in out
  assert "[PASS] host-files" not in out


def test_host_flag_passes_with_host_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
  code, out = run(install(tmp_path, PLUGIN + CLAUDE_HOST), capsys, "--host", "claude")
  assert code == 0
  assert "[PASS] host-files: Host files are present for claude" in out


def test_missing_reviewer_adapter_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
  root = install(tmp_path, PLUGIN + CLAUDE_HOST)
  (root / ".claude-plugin/agents/style.md").unlink()
  code, out = run(root, capsys, "--host", "claude")
  assert code == 1
  assert "Missing .claude-plugin/agents/style.md for claude" in out
  assert "[PASS] host-files" not in out


def test_host_manifest_version_must_match_plugin_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
  root = install(tmp_path, PLUGIN + CLAUDE_HOST)
  host_manifest = root / ".claude-plugin/plugin.json"
  manifest = json.loads(host_manifest.read_text(encoding="utf-8"))
  manifest["version"] = "0.0.1"
  host_manifest.write_text(json.dumps(manifest), encoding="utf-8")
  code, out = run(root, capsys)
  assert code == 1
  assert ".claude-plugin/plugin.json says 0.0.1, but plugin.json says" in out


def test_missing_host_manifest_is_unknown_without_host_flag(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
  code, out = run(install(tmp_path), capsys)
  assert code == 0
  assert "[UNKNOWN] host-files: No host manifest found" in out
  assert "[PASS] host-files" not in out


def test_present_host_manifest_is_checked_without_host_flag(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
  root = install(tmp_path, PLUGIN + CLAUDE_HOST)
  (root / ".claude-plugin/icon.png").unlink()
  code, out = run(root, capsys)
  assert code == 1
  assert "Missing .claude-plugin/icon.png for claude" in out


@posix_only
def test_cli_on_path_is_not_proof_of_install(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
  fake_claude(tmp_path, monkeypatch, 'echo "9.9.9 (Claude Code)"')
  main(["--root", str(install(tmp_path))])
  out = capsys.readouterr().out
  assert "[UNKNOWN] host: Claude Code 9.9.9 (Claude Code) is on PATH" in out
  assert "does not show that EGM is installed" in out
  assert "[PASS] host" not in out


@posix_only
def test_cli_version_failure_is_unknown(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
  fake_claude(tmp_path, monkeypatch, "echo broken >&2; exit 1")
  code = main(["--root", str(install(tmp_path))])
  out = capsys.readouterr().out
  assert code == 0
  assert "[UNKNOWN] host: Claude Code: `--version` exited with code 1" in out


@posix_only
def test_cli_version_timeout_is_unknown(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
  fake_claude(tmp_path, monkeypatch, "exec sleep 5")
  monkeypatch.setitem(SCRIPT, "HOST_TIMEOUT", 0.2)
  main(["--root", str(install(tmp_path))])
  out = capsys.readouterr().out
  assert "[UNKNOWN] host: Claude Code: `--version` timed out" in out
