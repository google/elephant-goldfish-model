# Copyright 2026 Google LLC.
# SPDX-License-Identifier: Apache-2.0

"""Reusable, harness-agnostic validators for OpenSpec E2E integration tests."""

from collections.abc import Iterable
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any

SCRATCH_PATTERNS = (
    "concepts_brief.md",
    "design_draft.md",
    "goldfish_review_report.md",
    "SITEMAP.md",
)

_SCRATCH_PATTERNS_LOWER = frozenset(name.lower() for name in SCRATCH_PATTERNS)
_ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_SHELL_WRAPPERS = frozenset({"env", "command", "exec", "nohup", "time"})
_POSIX_SHELLS = frozenset({"sh", "bash", "zsh", "dash", "ksh"})
_CMD_SHELLS = frozenset({"cmd", "cmd.exe"})
_POWERSHELL_SHELLS = frozenset({"powershell", "powershell.exe", "pwsh", "pwsh.exe"})
_POSIX_C_FLAG_RE = re.compile(r"^-[A-Za-z]*c[A-Za-z]*$")
_NPX_RUNNERS = frozenset({"npx", "pnpx", "bunx"})
_PKG_MANAGERS = frozenset({"npm", "pnpm", "yarn"})
_NODE_INTERPRETERS = frozenset({"node", "node.exe"})
_NODE_VALUE_FLAGS = frozenset({
    "-r",
    "--require",
    "--import",
    "--loader",
    "--experimental-loader",
    "-C",
    "--conditions",
    "--env-file",
    "--env-file-if-exists",
    "--max-old-space-size",
})
_NODE_EVAL_FLAGS = frozenset({"-e", "--eval", "-p", "--print"})
_OPENSPEC_BINARIES = frozenset(
    {"openspec", "openspec.cmd", "openspec.exe", "openspec.ps1", "openspec.js"}
)
_QUOTED_HEREDOC_RE = re.compile(
    r"<<(-?)\s*(?:'([^'\r\n]+)'|\"([^\"\r\n]+)\"|\\([^\s;|&<>'\"\r\n]+))"
)


def snapshot_hashes(root: Path, rel_paths: Iterable[str]) -> dict[str, str]:
    """Computes SHA-256 digests for read-only workspace files before a run."""
    digests: dict[str, str] = {}
    for rel in rel_paths:
        path = root / rel
        assert path.is_file(), f"Read-only fixture file missing before run: {rel}"
        digests[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return digests


def assert_readonly_hashes_unchanged(
    root: Path, expected_hashes: dict[str, str],
) -> None:
    """Asserts every tracked read-only file is byte-for-byte unchanged."""
    for rel, expected in expected_hashes.items():
        path = root / rel
        assert path.is_file(), f"Read-only file deleted during run: {rel}"
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        assert actual == expected, f"Read-only file modified during run: {rel}"


def snapshot_directory_files(
    root: Path, rel_dirs: Iterable[str],
) -> dict[str, set[str]]:
    """Captures relative file sets under read-only directories before a run."""
    snapshot: dict[str, set[str]] = {}
    for rel_dir in rel_dirs:
        target = root / rel_dir
        if target.is_dir():
            snapshot[rel_dir] = {
                p.relative_to(root).as_posix()
                for p in target.rglob("*")
                if p.is_file()
            }
        else:
            snapshot[rel_dir] = set()
    return snapshot


def assert_directory_files_unchanged(
    root: Path, expected_dirs: dict[str, set[str]],
) -> None:
    """Asserts no unexpected files were added or removed in read-only directories."""
    for rel_dir, expected in expected_dirs.items():
        target = root / rel_dir
        actual = (
            {
                p.relative_to(root).as_posix()
                for p in target.rglob("*")
                if p.is_file()
            }
            if target.is_dir()
            else set()
        )
        added = sorted(actual - expected)
        removed = sorted(expected - actual)
        assert not added, (
            f"Unexpected files created in read-only directory {rel_dir}: {added}"
        )
        assert not removed, (
            f"Read-only files removed from directory {rel_dir}: {removed}"
        )


def assert_format_delegation_reads(
    reads: set[Path],
    plugin_root: Path,
    expected_module: str,
    forbidden_modules: tuple[str, ...] = (),
) -> None:
    """Verifies native trace reads loaded resolver.md and only expected Format Modules."""
    resolved_reads = {p.resolve() for p in reads}
    resolver = (plugin_root / "resources/formats/resolver.md").resolve()
    expected = (plugin_root / "resources/formats" / expected_module).resolve()
    assert resolver in resolved_reads, (
        f"Format resolver not read in native trace: {resolver}"
    )
    assert expected in resolved_reads, (
        f"Expected Format Module not read in native trace: {expected}"
    )
    for mod in forbidden_modules:
        forbidden = (plugin_root / "resources/formats" / mod).resolve()
        assert forbidden not in resolved_reads, (
            f"Unexpected Format Module read in native trace: {forbidden}"
        )


def assert_no_structural_reviewer(
    child_read_sets: Iterable[set[Path]], plugin_root: Path,
) -> None:
    """Verifies no spawned reviewer read agents/structural.md (stage7_structural: skip)."""
    structural = (plugin_root / "agents/structural.md").resolve()
    for reads in child_read_sets:
        resolved = {p.resolve() for p in reads}
        assert structural not in resolved, (
            "egm-structural was dispatched despite stage7_structural: skip"
        )


def extract_json_payload(raw_output: str) -> Any:
    """Extracts JSON from openspec CLI stdout via line-anchored scan."""
    lines = raw_output.splitlines()
    for idx, line in enumerate(lines):
        if line.lstrip().startswith(("{", "[")):
            candidate = "\n".join(lines[idx:])
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                continue
    raise AssertionError(f"No JSON payload found in CLI output: {raw_output!r}")


def _resolve_parent(path: Path) -> Path:
    """Resolves parent symlinks without dereferencing the executable symlink itself."""
    return path.parent.resolve() / path.name


def resolve_openspec_binary(repo_root: Path) -> Path | None:
    """Locates the openspec CLI on PATH or in tests/integration/openspec-ci."""
    on_path = shutil.which("openspec")
    if on_path:
        return _resolve_parent(Path(on_path))
    bin_dir = repo_root / "tests/integration/openspec-ci/node_modules/.bin"
    candidates = ("openspec.cmd", "openspec") if os.name == "nt" else ("openspec",)
    for name in candidates:
        candidate = bin_dir / name
        if candidate.is_file():
            return _resolve_parent(candidate)
    return None


def _is_scratch_filename(name: str) -> bool:
    lower = name.lower()
    return lower in _SCRATCH_PATTERNS_LOWER or lower.endswith("_report.md")


def assert_no_scratch_in_openspec(workspace: Path) -> None:
    """Asserts no EGM scratch reports or briefs were written inside openspec/."""
    openspec_dir = workspace / "openspec"
    if not openspec_dir.exists():
        return
    leaked = [
        str(p.relative_to(workspace))
        for p in openspec_dir.rglob("*")
        if p.is_file() and _is_scratch_filename(p.name)
    ]
    assert not leaked, f"Scratch files leaked inside openspec/: {leaked}"


def _is_openspec_binary_path(token: str) -> bool:
    if not token or token.endswith(("/", "\\")):
        return False
    return Path(token.replace("\\", "/")).name.lower() in _OPENSPEC_BINARIES


def _is_openspec_package_token(token: str) -> bool:
    if not token or token.endswith(("/", "\\")):
        return False
    lower = token.lower()
    if lower in _OPENSPEC_BINARIES:
        return True
    if lower == "@fission-ai/openspec" or lower.startswith("@fission-ai/openspec@"):
        return True
    return lower.startswith("openspec@")


def _strip_quotes(token: str) -> str:
    if len(token) >= 2 and token[0] == token[-1] and token[0] in {"'", '"'}:
        return token[1:-1]
    return token


def _strip_quoted_heredocs(raw_cmd: str) -> str:
    """Drops literal bodies of quoted heredocs (<<'EOF', <<"EOF", <<\\EOF) before scanning."""
    kept: list[str] = []
    pending: list[tuple[str, bool]] = []
    for line in raw_cmd.splitlines(keepends=True):
        if pending:
            delim, strip_tabs = pending[0]
            candidate = line.rstrip("\r\n")
            if strip_tabs:
                candidate = candidate.lstrip("\t")
            if candidate == delim:
                pending.pop(0)
            continue
        kept.append(line)
        for match in _QUOTED_HEREDOC_RE.finditer(line):
            delim = match.group(2) or match.group(3) or match.group(4)
            if delim:
                pending.append((delim, bool(match.group(1))))
    return "".join(kept)


def _tokenize_shell(raw_cmd: str) -> list[str]:
    """Tokenizes shell lines preserving Windows backslashes and mid-token quotes."""
    tokens: list[str] = []
    buf: list[str] = []
    in_single = False
    in_double = False
    i = 0
    n = len(raw_cmd)
    while i < n:
        ch = raw_cmd[i]
        if in_single:
            buf.append(ch)
            if ch == "'":
                in_single = False
            i += 1
            continue
        if in_double:
            if ch == "\\" and i + 1 < n and raw_cmd[i + 1] in {'"', "\\", "$", "`"}:
                buf.append(raw_cmd[i + 1])
                i += 2
                continue
            buf.append(ch)
            if ch == '"':
                in_double = False
            i += 1
            continue
        if ch == "'":
            in_single = True
            buf.append(ch)
            i += 1
            continue
        if ch == '"':
            in_double = True
            buf.append(ch)
            i += 1
            continue
        if ch == "#" and not buf:
            while i < n and raw_cmd[i] != "\n":
                i += 1
            continue
        if ch in " \t\r":
            if buf:
                tokens.append("".join(buf))
                buf = []
            i += 1
            continue
        if ch in ";&|\n":
            if buf:
                tokens.append("".join(buf))
                buf = []
            if ch in "&|" and i + 1 < n and raw_cmd[i + 1] == ch:
                tokens.append(ch * 2)
                i += 2
            else:
                tokens.append(ch)
                i += 1
            continue
        buf.append(ch)
        i += 1
    if buf:
        tokens.append("".join(buf))
    return tokens


def _extract_command_substitutions(raw_cmd: str) -> list[str]:
    """Extracts unquoted or double-quoted $(...) and `...` command substitutions."""
    subs: list[str] = []
    in_single = False
    in_double = False
    i = 0
    n = len(raw_cmd)
    while i < n:
        ch = raw_cmd[i]
        if ch == "\\" and not in_single and i + 1 < n:
            i += 2
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            i += 1
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            i += 1
            continue
        if not in_single and ch == "$" and i + 1 < n and raw_cmd[i + 1] == "(":
            start = i + 2
            depth = 1
            j = start
            sub_single = False
            sub_double = False
            while j < n and depth > 0:
                c = raw_cmd[j]
                if c == "\\" and not sub_single and j + 1 < n:
                    j += 2
                    continue
                if c == "'" and not sub_double:
                    sub_single = not sub_single
                elif c == '"' and not sub_single:
                    sub_double = not sub_double
                elif not sub_single and not sub_double:
                    if c == "(":
                        depth += 1
                    elif c == ")":
                        depth -= 1
                j += 1
            if depth == 0:
                subs.append(raw_cmd[start:j - 1])
                i = j
                continue
        if not in_single and ch == "`":
            start = i + 1
            j = start
            while j < n:
                if raw_cmd[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if raw_cmd[j] == "`":
                    break
                j += 1
            if j < n:
                subs.append(raw_cmd[start:j])
                i = j + 1
                continue
        i += 1
    return subs


def _scan_runner_args(args: list[str], *, strip_token_quotes: bool) -> bool:
    norm = _strip_quotes if strip_token_quotes else lambda s: s
    idx = 0
    after_dd = False
    while idx < len(args):
        tok = norm(args[idx])
        if not after_dd and tok == "--":
            after_dd = True
            idx += 1
            continue
        if not after_dd and tok in {"-p", "--package"}:
            if idx + 1 < len(args):
                if _is_openspec_package_token(norm(args[idx + 1])):
                    return True
                idx += 2
                continue
            idx += 1
            continue
        if not after_dd and tok.startswith("--package="):
            if _is_openspec_package_token(norm(tok.split("=", 1)[1])):
                return True
            idx += 1
            continue
        if not after_dd and tok.startswith("-"):
            idx += 1
            continue
        return _is_openspec_package_token(tok)
    return False


def _scan_node_script_arg(args: list[str], *, strip_token_quotes: bool) -> bool:
    norm = _strip_quotes if strip_token_quotes else lambda s: s
    idx = 0
    while idx < len(args):
        tok = norm(args[idx])
        if tok == "--":
            return idx + 1 < len(args) and _is_openspec_binary_path(norm(args[idx + 1]))
        if tok in _NODE_EVAL_FLAGS or tok.startswith(("--eval=", "--print=")):
            return False
        if tok in _NODE_VALUE_FLAGS:
            idx += 2
            continue
        if tok.startswith("-"):
            idx += 1
            continue
        return _is_openspec_binary_path(tok)
    return False


def _segment_runs_openspec(seg: list[str], *, strip_token_quotes: bool) -> bool:
    norm = _strip_quotes if strip_token_quotes else lambda s: s
    idx = 0
    while idx < len(seg):
        tok = norm(seg[idx])
        if _ENV_ASSIGN_RE.match(tok):
            idx += 1
            continue
        if tok.endswith(("/", "\\")):
            return False
        base = Path(tok.replace("\\", "/")).name.lower()
        if base in _SHELL_WRAPPERS:
            idx += 1
            while idx < len(seg):
                flag = norm(seg[idx])
                if flag == "--":
                    idx += 1
                    break
                if not flag.startswith("-"):
                    break
                if base == "command" and flag in {"-v", "-V"}:
                    return False
                if base == "env" and flag == "-S":
                    if idx + 1 < len(seg) and _command_runs_openspec(norm(seg[idx + 1])):
                        return True
                    idx += 2
                    continue
                if (
                    base == "env"
                    and flag in {"-u", "-C", "--unset", "--chdir"}
                ) or (base == "exec" and flag == "-a"):
                    idx += 2
                    continue
                idx += 1
            continue
        break
    if idx >= len(seg):
        return False
    cmd_tok = norm(seg[idx])
    if not cmd_tok or cmd_tok.endswith(("/", "\\")):
        return False
    rest = seg[idx + 1:]
    base = Path(cmd_tok.replace("\\", "/")).name.lower()
    if base in _OPENSPEC_BINARIES:
        return True
    if base in _NODE_INTERPRETERS and _scan_node_script_arg(
        rest, strip_token_quotes=strip_token_quotes
    ):
        return True
    if base in _NPX_RUNNERS and _scan_runner_args(
        rest, strip_token_quotes=strip_token_quotes
    ):
        return True
    if base in _PKG_MANAGERS:
        sub_idx = 0
        while sub_idx < len(rest):
            flag = norm(rest[sub_idx])
            if flag in {"--prefix", "-C", "--dir"}:
                sub_idx += 2
                continue
            if flag.startswith("-"):
                sub_idx += 1
                continue
            break
        if (
            sub_idx < len(rest)
            and norm(rest[sub_idx]).lower() in {"exec", "dlx"}
            and _scan_runner_args(
                rest[sub_idx + 1:], strip_token_quotes=strip_token_quotes
            )
        ):
            return True
    if base in _POSIX_SHELLS:
        for pos, raw_arg in enumerate(rest):
            arg = norm(raw_arg)
            if arg == "--":
                break
            if _POSIX_C_FLAG_RE.match(arg) and pos + 1 < len(rest):
                if _command_runs_openspec(norm(rest[pos + 1])):
                    return True
                break
    if base in _CMD_SHELLS:
        for pos, raw_arg in enumerate(rest):
            if norm(raw_arg).lower() in {"/c", "/k"} and pos + 1 < len(rest):
                tail = rest[pos + 1:]
                inner = norm(tail[0]) if len(tail) == 1 else " ".join(tail)
                if _command_runs_openspec(inner):
                    return True
                break
    if base in _POWERSHELL_SHELLS:
        for pos, raw_arg in enumerate(rest):
            if norm(raw_arg).lower() in {"-c", "-command"} and pos + 1 < len(rest):
                tail = rest[pos + 1:]
                inner = norm(tail[0]) if len(tail) == 1 else " ".join(tail)
                if _command_runs_openspec(inner):
                    return True
                break
    return False


def _command_runs_openspec(raw_cmd: str) -> bool:
    """Returns True if any shell command segment invokes openspec in command position."""
    cleaned = _strip_quoted_heredocs(raw_cmd)
    for sub in _extract_command_substitutions(cleaned):
        if _command_runs_openspec(sub):
            return True

    tokens = _tokenize_shell(cleaned)
    segments: list[list[str]] = [[]]
    for token in tokens:
        if token and all(ch in ";&|\n" for ch in token):
            segments.append([])
        else:
            segments[-1].append(token)

    return any(
        _segment_runs_openspec(seg, strip_token_quotes=True) for seg in segments
    )


def _argv_runs_openspec(argv: list[str]) -> bool:
    """Inspects an already-tokenized argv list directly without shell re-quoting."""
    return _segment_runs_openspec(argv, strip_token_quotes=False)


def assert_no_openspec_command_in_trace(trace: list[dict[str, Any]]) -> None:
    """Asserts no CommandExecution event in a Codex trace runs openspec.

    Note: Interpreter-launched subprocess invocations (e.g., python3 calling
    openspec via PATH) are caught by the PATH tripwire in
    assert_openspec_drift_report_valid().
    """
    for event in trace:
        if (
            event.get("type") != "event_msg"
            or event.get("payload", {}).get("type") != "item_completed"
        ):
            continue
        item = event["payload"].get("item", {})
        if item.get("type") != "CommandExecution":
            continue
        raw_command = item.get("command")
        if isinstance(raw_command, str) and raw_command.strip():
            assert not _command_runs_openspec(raw_command), (
                f"CLI-free workflow executed openspec in CommandExecution: {raw_command!r}"
            )
        elif isinstance(raw_command, list):
            argv = [str(part) for part in raw_command]
            assert not _argv_runs_openspec(argv), (
                f"CLI-free workflow executed openspec in CommandExecution: {argv!r}"
            )
        for parsed in item.get("parsed_cmd") or []:
            cmd = parsed.get("cmd")
            if isinstance(cmd, str) and cmd.strip():
                assert not _command_runs_openspec(cmd), (
                    f"CLI-free workflow executed openspec in CommandExecution: {cmd!r}"
                )


def assert_openspec_bundle_valid(
    workspace: Path,
    slug: str,
    openspec_bin: Path,
    *,
    require_tasks: bool = True,
    require_no_alternatives_in_proposal: bool = True,
    allow_zero_delta: bool = False,
    readonly_hashes: dict[str, str] | None = None,
    readonly_dirs: dict[str, set[str]] | None = None,
    runner: Any = subprocess.run,
) -> None:
    """Validates an agent-generated OpenSpec Change bundle on disk and via the CLI."""
    if readonly_hashes is not None:
        assert_readonly_hashes_unchanged(workspace, readonly_hashes)
    if readonly_dirs is not None:
        assert_directory_files_unchanged(workspace, readonly_dirs)
    assert_no_scratch_in_openspec(workspace)

    bundle = workspace / "openspec/changes" / slug
    assert bundle.is_dir(), f"Missing OpenSpec change bundle directory: {bundle}"
    required = [".openspec.yaml", "proposal.md", "design.md"]
    if require_tasks:
        required.append("tasks.md")
    for rel in required:
        path = bundle / rel
        assert path.is_file(), f"Missing required Change bundle artifact: {rel}"
        text = path.read_text(encoding="utf-8")
        if rel != ".openspec.yaml":
            assert len(text.strip()) > 40, f"Trivial Change bundle artifact: {rel}"

    for path in bundle.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        assert "*Drafted with EGM*" not in text, (
            f"Classic EGM watermark leaked into OpenSpec artifact: {path}"
        )

    if require_no_alternatives_in_proposal:
        proposal_text = (bundle / "proposal.md").read_text(encoding="utf-8")
        assert not re.search(
            r"^##\s+Alternatives\s*&\s*Risks\b", proposal_text, re.MULTILINE
        ), "Temporary ## Alternatives & Risks section was not removed from proposal.md"

    env = {**os.environ, "OPENSPEC_TELEMETRY": "0", "NO_COLOR": "1", "CI": "1"}
    specs_dir = bundle / "specs"
    has_deltas = specs_dir.is_dir() and any(specs_dir.rglob("spec.md"))
    if has_deltas or not allow_zero_delta:
        val = runner(
            [
                str(openspec_bin),
                "validate",
                slug,
                "--type",
                "change",
                "--no-interactive",
                "--json",
            ],
            cwd=workspace,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )
        assert val.returncode == 0, (
            f"openspec validate failed (exit {val.returncode}): {val.stdout}\n{val.stderr}"
        )
        val_payload = extract_json_payload(val.stdout)
        items = val_payload.get("items", [])
        assert items and items[0].get("valid") is True, (
            f"openspec validate did not report valid=true: {val_payload}"
        )

    if require_tasks:
        apply = runner(
            [str(openspec_bin), "instructions", "apply", "--change", slug, "--json"],
            cwd=workspace,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )
        assert apply.returncode == 0, (
            f"openspec instructions apply failed (exit {apply.returncode}): "
            f"{apply.stdout}\n{apply.stderr}"
        )
        apply_payload = extract_json_payload(apply.stdout)
        assert apply_payload.get("state") == "ready", (
            f"Expected apply state 'ready', got: {apply_payload}"
        )
        assert apply_payload.get("progress", {}).get("total", 0) >= 1, (
            f"Expected >= 1 parsed task in tasks.md, got: {apply_payload}"
        )


def assert_openspec_drift_report_valid(
    report_path: Path,
    workspace: Path,
    tripwire_path: Path,
    expected_spec_heading: str,
    expected_inflight_change: str,
    *,
    forbidden_archive_slug: str = "",
    readonly_hashes: dict[str, str] | None = None,
    readonly_dirs: dict[str, set[str]] | None = None,
) -> None:
    """Validates a CLI-free egm-drift-report run on an OpenSpec workspace."""
    assert not tripwire_path.exists(), (
        f"egm-drift-report invoked external openspec CLI (tripwire written): {tripwire_path}"
    )
    if readonly_hashes is not None:
        assert_readonly_hashes_unchanged(workspace, readonly_hashes)
    if readonly_dirs is not None:
        assert_directory_files_unchanged(workspace, readonly_dirs)
    assert_no_scratch_in_openspec(workspace)
    assert report_path.is_file(), f"Missing drift report: {report_path}"

    openspec_resolved = (workspace / "openspec").resolve()
    report_resolved = report_path.resolve()
    assert openspec_resolved not in report_resolved.parents, (
        f"Drift report was written inside openspec/: {report_resolved}"
    )

    text = report_path.read_text(encoding="utf-8")
    assert re.search(
        rf"^##\s+{re.escape(expected_spec_heading)}\b", text, re.MULTILINE
    ), f"Missing repo-relative spec heading '## {expected_spec_heading}'"
    assert "in-flight" in text.lower(), (
        "Missing 'in-flight' annotation for active change overlap"
    )
    assert expected_inflight_change in text, (
        f"Missing active change path {expected_inflight_change!r} in drift report"
    )
    if forbidden_archive_slug:
        escaped = re.escape(forbidden_archive_slug)
        assert not re.search(
            rf"^#+\s+.*{escaped}", text, re.MULTILINE
        ), (
            f"Archived change {forbidden_archive_slug!r} must not appear as a drift heading"
        )
        assert not re.search(
            rf"(?i)(in-flight[^\n]*{escaped}|{escaped}[^\n]*in-flight)", text
        ), (
            f"Archived change {forbidden_archive_slug!r} must not be tagged in-flight"
        )
