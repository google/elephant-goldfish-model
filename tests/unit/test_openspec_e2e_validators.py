# Copyright 2026 Google LLC.
# SPDX-License-Identifier: Apache-2.0

"""Offline unit tests for OpenSpec E2E trace, bundle, and drift validators."""

import json
from pathlib import Path
import runpy
import shutil
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
VAL = runpy.run_path(str(ROOT / "tests/integration/openspec_e2e_validators.py"))


def _fake_runner(
    validate_valid: bool = True,
    apply_state: str = "ready",
    total: int = 4,
    recorded_calls: list[tuple[list[str], dict]] | None = None,
):
    def runner(cmd, **kwargs):
        if recorded_calls is not None:
            recorded_calls.append((cmd, kwargs))
        if cmd[1] == "validate":
            payload = {"items": [{"id": cmd[2], "valid": validate_valid, "issues": []}]}
            return SimpleNamespace(
                returncode=0 if validate_valid else 1,
                stdout=json.dumps(payload),
                stderr="",
            )
        if cmd[1] == "instructions" and cmd[2] == "apply":
            payload = {"state": apply_state, "progress": {"total": total, "complete": 0}}
            return SimpleNamespace(
                returncode=0,
                stdout="- Generating instructions...\n" + json.dumps(payload),
                stderr="",
            )
        raise AssertionError(f"Unexpected command: {cmd}")
    return runner


def _seed_valid_bundle(
    workspace: Path,
    slug: str = "sample-change",
    *,
    with_tasks: bool = True,
    with_delta: bool = True,
) -> tuple[dict[str, str], dict[str, set[str]]]:
    (workspace / "openspec/specs/demo").mkdir(parents=True)
    bundle = workspace / "openspec/changes" / slug
    bundle.mkdir(parents=True)
    (workspace / "openspec/config.yaml").write_text("schema: spec-driven\n", encoding="utf-8")
    (workspace / "openspec/specs/demo/spec.md").write_text("# Demo Spec\n", encoding="utf-8")
    (bundle / ".openspec.yaml").write_text("schema: spec-driven\n", encoding="utf-8")
    (bundle / "proposal.md").write_text(
        "## Why\n\nNeed deterministic validation for change bundles.\n\n## What Changes\n\n- Add demo.\n",
        encoding="utf-8",
    )
    (bundle / "design.md").write_text(
        "## Context\n\nMinimal design for validator unit testing.\n\n## Decisions\n\n- Keep simple.\n",
        encoding="utf-8",
    )
    if with_delta:
        (bundle / "specs/demo").mkdir(parents=True)
        (bundle / "specs/demo/spec.md").write_text(
            "## ADDED Requirements\n\n### Requirement: Demo\nThe system SHALL work.\n",
            encoding="utf-8",
        )
    if with_tasks:
        (bundle / "tasks.md").write_text(
            "## 1. Implementation\n\n- [ ] 1.1 Update demo module and run unit tests.\n",
            encoding="utf-8",
        )
    hashes = VAL["snapshot_hashes"](
        workspace,
        (
            "openspec/config.yaml",
            "openspec/specs/demo/spec.md",
            f"openspec/changes/{slug}/.openspec.yaml",
        ),
    )
    dirs = VAL["snapshot_directory_files"](
        workspace,
        ("openspec/specs", "openspec/schemas", "openspec/changes/archive"),
    )
    return hashes, dirs


def test_format_delegation_reads_enforces_resolver_expected_and_forbidden(tmp_path: Path) -> None:
    plugin = tmp_path / "plugin"
    for name in ("resolver.md", "openspec.md", "classic.md"):
        p = plugin / "resources/formats" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("# format\n", encoding="utf-8")

    resolver = plugin / "resources/formats/resolver.md"
    openspec = plugin / "resources/formats/openspec.md"
    classic = plugin / "resources/formats/classic.md"

    VAL["assert_format_delegation_reads"](
        {resolver, openspec}, plugin, "openspec.md", forbidden_modules=("classic.md",),
    )

    with pytest.raises(AssertionError, match="Format resolver not read"):
        VAL["assert_format_delegation_reads"]({openspec}, plugin, "openspec.md")

    with pytest.raises(AssertionError, match="Expected Format Module not read"):
        VAL["assert_format_delegation_reads"]({resolver}, plugin, "openspec.md")

    with pytest.raises(AssertionError, match="Unexpected Format Module read"):
        VAL["assert_format_delegation_reads"](
            {resolver, openspec, classic}, plugin, "openspec.md", forbidden_modules=("classic.md",),
        )


def test_no_structural_reviewer_rejects_structural_persona_read(tmp_path: Path) -> None:
    plugin = tmp_path / "plugin"
    for name in ("design_critic.md", "style.md", "structural.md"):
        p = plugin / "agents" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("# agent\n", encoding="utf-8")

    VAL["assert_no_structural_reviewer"](
        [{plugin / "agents/design_critic.md"}, {plugin / "agents/style.md"}], plugin,
    )
    with pytest.raises(AssertionError, match="egm-structural was dispatched"):
        VAL["assert_no_structural_reviewer"](
            [{plugin / "agents/design_critic.md"}, {plugin / "agents/structural.md"}], plugin,
        )


def test_extract_json_payload_handles_leading_braces_and_arrays() -> None:
    noisy_obj = 'Notice: using {spec-driven} schema\n{"items": [{"valid": true}]}\n'
    assert VAL["extract_json_payload"](noisy_obj) == {"items": [{"valid": True}]}

    noisy_arr = "Spinner: checking {bundle}\n[1, 2, 3]\n"
    assert VAL["extract_json_payload"](noisy_arr) == [1, 2, 3]

    with pytest.raises(AssertionError, match="No JSON payload found"):
        VAL["extract_json_payload"]("plain text without json")


def test_openspec_bundle_valid_passes_and_catches_regressions(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    hashes, dirs = _seed_valid_bundle(workspace)
    fake_bin = tmp_path / "openspec"
    calls: list[tuple[list[str], dict]] = []

    VAL["assert_openspec_bundle_valid"](
        workspace, "sample-change", fake_bin,
        require_tasks=True, readonly_hashes=hashes, readonly_dirs=dirs,
        runner=_fake_runner(recorded_calls=calls),
    )
    assert len(calls) == 2
    for _, kwargs in calls:
        assert kwargs.get("encoding") == "utf-8"
        assert kwargs["env"].get("CI") == "1"
        assert kwargs["env"].get("OPENSPEC_TELEMETRY") == "0"
        assert kwargs["env"].get("NO_COLOR") == "1"

    # 1. Leftover ## Alternatives & Risks in proposal.md fails.
    proposal = workspace / "openspec/changes/sample-change/proposal.md"
    orig_proposal = proposal.read_text(encoding="utf-8")
    proposal.write_text(orig_proposal + "\n## Alternatives & Risks\n\n- Option A\n", encoding="utf-8")
    with pytest.raises(AssertionError, match="Alternatives & Risks"):
        VAL["assert_openspec_bundle_valid"](
            workspace, "sample-change", fake_bin,
            require_tasks=True, readonly_hashes=hashes, readonly_dirs=dirs,
            runner=_fake_runner(),
        )
    proposal.write_text(orig_proposal, encoding="utf-8")

    # 2. Classic EGM watermark leaked into OpenSpec file fails.
    design = workspace / "openspec/changes/sample-change/design.md"
    orig_design = design.read_text(encoding="utf-8")
    design.write_text(orig_design + "\n*Drafted with EGM*\n", encoding="utf-8")
    with pytest.raises(AssertionError, match="watermark leaked"):
        VAL["assert_openspec_bundle_valid"](
            workspace, "sample-change", fake_bin,
            require_tasks=True, readonly_hashes=hashes, readonly_dirs=dirs,
            runner=_fake_runner(),
        )
    design.write_text(orig_design, encoding="utf-8")

    # 3. Scratch file written inside openspec/ fails.
    leaked = workspace / "openspec/critic_report.md"
    leaked.write_text("# report\n", encoding="utf-8")
    with pytest.raises(AssertionError, match="Scratch files leaked"):
        VAL["assert_openspec_bundle_valid"](
            workspace, "sample-change", fake_bin,
            require_tasks=True, readonly_hashes=hashes, readonly_dirs=dirs,
            runner=_fake_runner(),
        )
    leaked.unlink()

    # 4. Unexpected new file in read-only openspec/specs/ fails.
    extra_spec = workspace / "openspec/specs/new-cap/spec.md"
    extra_spec.parent.mkdir(parents=True)
    extra_spec.write_text("# New Cap\n", encoding="utf-8")
    with pytest.raises(AssertionError, match="Unexpected files created in read-only directory"):
        VAL["assert_openspec_bundle_valid"](
            workspace, "sample-change", fake_bin,
            require_tasks=True, readonly_hashes=hashes, readonly_dirs=dirs,
            runner=_fake_runner(),
        )
    extra_spec.unlink()
    extra_spec.parent.rmdir()

    # 5. CLI validation failure or blocked apply state fails.
    with pytest.raises(AssertionError, match="openspec validate failed"):
        VAL["assert_openspec_bundle_valid"](
            workspace, "sample-change", fake_bin,
            require_tasks=True, readonly_hashes=hashes, readonly_dirs=dirs,
            runner=_fake_runner(validate_valid=False),
        )
    with pytest.raises(AssertionError, match="Expected apply state 'ready'"):
        VAL["assert_openspec_bundle_valid"](
            workspace, "sample-change", fake_bin,
            require_tasks=True, readonly_hashes=hashes, readonly_dirs=dirs,
            runner=_fake_runner(apply_state="blocked"),
        )

    # 6. Tampering with a read-only canonical base spec fails.
    (workspace / "openspec/specs/demo/spec.md").write_text("# Modified\n", encoding="utf-8")
    with pytest.raises(AssertionError, match="Read-only file modified"):
        VAL["assert_openspec_bundle_valid"](
            workspace, "sample-change", fake_bin,
            require_tasks=True, readonly_hashes=hashes, readonly_dirs=dirs,
            runner=_fake_runner(),
        )


def test_openspec_bundle_valid_supports_allow_zero_delta(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    hashes, dirs = _seed_valid_bundle(workspace, with_tasks=True, with_delta=False)
    fake_bin = tmp_path / "openspec"
    calls: list[tuple[list[str], dict]] = []

    VAL["assert_openspec_bundle_valid"](
        workspace, "sample-change", fake_bin,
        require_tasks=True, allow_zero_delta=True,
        readonly_hashes=hashes, readonly_dirs=dirs,
        runner=_fake_runner(validate_valid=False, recorded_calls=calls),
    )
    assert [cmd[1] for cmd, _ in calls] == ["instructions"]


def test_openspec_drift_report_valid_passes_and_catches_regressions(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    (workspace / "openspec/specs/auth").mkdir(parents=True)
    (workspace / "openspec/specs/auth/spec.md").write_text("# Auth\n", encoding="utf-8")
    hashes = VAL["snapshot_hashes"](workspace, ("openspec/specs/auth/spec.md",))
    dirs = VAL["snapshot_directory_files"](workspace, ("openspec/specs",))
    tripwire = workspace / ".openspec_cli_tripwire.txt"
    report = workspace / "2026-12-14_DRIFT_REPORT.md"
    base_report = (
        "# Drift Report\n\n"
        "## openspec/specs/auth/spec.md\n\n"
        "Annotation: in-flight (openspec/changes/add-oauth/)\n\n"
        "* **[High] Unexplained deviation**: TTL mismatch.\n"
    )
    report.write_text(base_report, encoding="utf-8")

    VAL["assert_openspec_drift_report_valid"](
        report, workspace, tripwire,
        "openspec/specs/auth/spec.md", "openspec/changes/add-oauth/",
        forbidden_archive_slug="2026-01-01-old-auth",
        readonly_hashes=hashes, readonly_dirs=dirs,
    )

    # 1. Writing drift report inside openspec/ fails.
    inside_report = workspace / "openspec/2026-12-14_DRIFT_REPORT.md"
    inside_report.write_text(base_report, encoding="utf-8")
    with pytest.raises(AssertionError, match="Scratch files leaked"):
        VAL["assert_openspec_drift_report_valid"](
            inside_report, workspace, tripwire,
            "openspec/specs/auth/spec.md", "openspec/changes/add-oauth/",
        )
    inside_report.unlink()

    # 2. Auditing an archived change under any heading level fails.
    report.write_text(
        base_report + "\n### openspec/changes/archive/2026-01-01-old-auth/specs/auth/spec.md\n",
        encoding="utf-8",
    )
    with pytest.raises(AssertionError, match="Archived change"):
        VAL["assert_openspec_drift_report_valid"](
            report, workspace, tripwire,
            "openspec/specs/auth/spec.md", "openspec/changes/add-oauth/",
            forbidden_archive_slug="2026-01-01-old-auth",
        )

    # 3. Tagging an archived change as in-flight fails.
    report.write_text(
        base_report + "\nOverlap: in-flight with 2026-01-01-old-auth\n",
        encoding="utf-8",
    )
    with pytest.raises(AssertionError, match="must not be tagged in-flight"):
        VAL["assert_openspec_drift_report_valid"](
            report, workspace, tripwire,
            "openspec/specs/auth/spec.md", "openspec/changes/add-oauth/",
            forbidden_archive_slug="2026-01-01-old-auth",
        )
    report.write_text(base_report, encoding="utf-8")

    # 4. Triggered CLI tripwire fails.
    tripwire.write_text("INVOKED: validate\n", encoding="utf-8")
    with pytest.raises(AssertionError, match="invoked external openspec CLI"):
        VAL["assert_openspec_drift_report_valid"](
            report, workspace, tripwire,
            "openspec/specs/auth/spec.md", "openspec/changes/add-oauth/",
        )


def test_no_openspec_command_in_trace_distinguishes_paths_from_commands() -> None:
    def _event(cmd: str) -> dict:
        return {
            "type": "event_msg",
            "payload": {
                "type": "item_completed",
                "item": {
                    "type": "CommandExecution",
                    "parsed_cmd": [{"type": "unknown", "cmd": cmd}],
                },
            },
        }

    def _cmd_event(command: list[str] | str) -> dict:
        return {
            "type": "event_msg",
            "payload": {
                "type": "item_completed",
                "item": {
                    "type": "CommandExecution",
                    "command": command,
                    "parsed_cmd": None,
                },
            },
        }

    # Path arguments, quoted heredoc bodies, trailing-slash paths, and non-command mentions are allowed.
    VAL["assert_no_openspec_command_in_trace"]([
        _event("cat openspec/specs/auth/spec.md"),
        _event("rg SESSION_TTL openspec/specs src/"),
        _event('echo "openspec validate"'),
        _event("echo '$(openspec --version)'"),
        _event("command -v openspec"),
        _event("openspec/"),
        _event("node scripts/check.js openspec/specs/auth/spec.md"),
        _cmd_event([
            "/bin/bash",
            "-lc",
            "cat <<'EOF' > 2026-12-21_DRIFT_REPORT.md\n"
            "## `openspec/specs/auth/spec.md`\n"
            "Do not run `openspec` or `openspec/`.\n"
            "EOF\n",
        ]),
    ])

    for forbidden in (
        "openspec validate auth --json",
        "OPENSPEC_TELEMETRY=0 /usr/local/bin/openspec status --json",
        "FOO='a b' openspec status --json",
        'FOO="a b" openspec status --json',
        "npx -y @fission-ai/openspec@1.2.0 validate",
        "npx -p foo openspec validate",
        "npm exec -- @fission-ai/openspec status",
        "npm --silent exec -- @fission-ai/openspec status",
        'bash -elc "openspec --version"',
        "set -e\nopenspec validate auth --json",
        "env -i openspec status --json",
        'env -S "openspec validate"',
        'echo "$(openspec --version)"',
        "echo `openspec status`",
        "cat <<'EOF' > report.md\nok\nEOF\nopenspec validate",
        "cat <<EOF\n$(openspec --version)\nEOF\n",
        "/usr/lib/node_modules/@fission-ai/openspec/bin/openspec.js validate",
        "node --no-warnings /usr/lib/node_modules/@fission-ai/openspec/bin/openspec.js status",
        r"node.exe C:\npm\openspec.js status",
        r"C:\bin\openspec.cmd status --json",
        r'cmd.exe /c "C:\bin\openspec.cmd validate"',
        'powershell.exe -NoProfile -Command "openspec validate"',
        'pwsh -Command "& \'C:\\bin\\openspec.ps1\' status"',
    ):
        with pytest.raises(AssertionError, match="executed openspec"):
            VAL["assert_no_openspec_command_in_trace"]([_event(forbidden)])

    for forbidden_argv in (
        ["/bin/bash", "-lc", "cd '/tmp/repo' && openspec status"],
        ["node", "/usr/lib/node_modules/@fission-ai/openspec/bin/openspec.js", "validate"],
        ["/usr/bin/env", "FOO=a b", "openspec", "status"],
    ):
        with pytest.raises(AssertionError, match="executed openspec"):
            VAL["assert_no_openspec_command_in_trace"]([_cmd_event(forbidden_argv)])


def test_resolve_openspec_binary_falls_back_to_local_ci_install(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    assert VAL["resolve_openspec_binary"](tmp_path) is None
    bin_dir = tmp_path / "tests/integration/openspec-ci/node_modules/.bin"
    bin_dir.mkdir(parents=True)
    fake = bin_dir / "openspec"
    fake.write_text("#!/bin/sh\n", encoding="utf-8")
    assert VAL["resolve_openspec_binary"](tmp_path) == bin_dir.resolve() / "openspec"


@pytest.mark.skipif(
    sys.platform == "win32", reason="POSIX npm node_modules/.bin symlink layout"
)
def test_resolve_openspec_binary_preserves_bin_symlink_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    pkg_bin = tmp_path / "tests/integration/openspec-ci/node_modules/@fission-ai/openspec/bin"
    pkg_bin.mkdir(parents=True)
    target = pkg_bin / "openspec.js"
    target.write_text("#!/usr/bin/env node\n", encoding="utf-8")

    bin_dir = tmp_path / "tests/integration/openspec-ci/node_modules/.bin"
    bin_dir.mkdir(parents=True)
    symlink = bin_dir / "openspec"
    symlink.symlink_to(target)

    resolved = VAL["resolve_openspec_binary"](tmp_path)
    assert resolved == bin_dir.resolve() / "openspec"
    assert resolved.parent == bin_dir.resolve()
    assert resolved.name == "openspec"
