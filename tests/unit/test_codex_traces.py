# Copyright 2026 Google LLC.
# SPDX-License-Identifier: Apache-2.0

"""Offline regression tests for Codex command-read trace evidence."""

from pathlib import Path
import runpy
import shlex

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    ("parsed_command", "exit_code", "output", "expected"),
    [
        (
            lambda path: {
                "type": "unknown",
                "cmd": f"cat {shlex.quote(path)} "
                       f"{shlex.quote(str(Path(path).with_name('missing')))}",
            },
            1,
            "# Installed guide\n" + "guide content " * 20,
            True,
        ),
        (
            lambda path: {
                "type": "unknown",
                "cmd": f"pwd; rg --files -g 'README*' .; cat {shlex.quote(path)}",
            },
            0,
            "# Installed guide\n" + "guide content " * 20,
            True,
        ),
        (
            lambda path: {
                "type": "unknown",
                "cmd": f"cd {shlex.quote(str(Path(path).parent))} && cat {shlex.quote(path)}",
            },
            0,
            "# Installed guide\n" + "guide content " * 20,
            False,
        ),
        (
            lambda path: {
                "type": "unknown",
                "cmd": f"cat {shlex.quote(path)} | head",
            },
            0,
            "# Installed guide\n" + "guide content " * 20,
            False,
        ),
        (
            lambda path: {
                "type": "unknown",
                "cmd": f"cat {shlex.quote(path)} "
                       f"{shlex.quote(str(Path(path).with_name('missing')))}",
            },
            1,
            "cat: /missing: No such file or directory\n",
            False,
        ),
        (
            lambda path: {"type": "read", "path": str(path)},
            1,
            "# Installed guide\n" + "guide content " * 20,
            False,
        ),
        (
            lambda path: {"type": "read", "path": str(path)},
            0,
            "# Installed guide\n" + "guide content " * 20,
            True,
        ),
        (
            lambda path: {"type": "read", "path": str(path)},
            0,
            "",
            False,
        ),
        (
            lambda path: {"type": "read", "path": str(path)},
            0,
            " \t\r\n",
            False,
        ),
        (
            lambda path: {"type": "read", "path": str(path)},
            0,
            "\u00a0\u2003",
            False,
        ),
    ],
    ids=(
        "failed-cat-printed-file", "compound-cat-printed-file",
        "and-separated-cat-rejected", "piped-cat-rejected",
        "failed-cat-no-file-output", "failed-read", "successful-read",
        "empty-read-output", "whitespace-read-output", "unicode-whitespace-read-output",
    ),
)
def test_successful_reads_requires_native_trace_evidence(
    tmp_path: Path, parsed_command, exit_code: int, output: str,
    expected: bool,
) -> None:
    successful_reads = runpy.run_path(
        str(ROOT / "tests/integration/test_codex.py")
    )["successful_reads"]
    guide = tmp_path / "docs" / "codex.md"
    guide.parent.mkdir()
    guide.write_text("# Installed guide\n" + "guide content " * 20)
    command = parsed_command(str(guide))
    trace = [{
        "type": "event_msg",
        "payload": {
            "type": "item_completed",
            "item": {
                "type": "CommandExecution",
                "status": "failed" if exit_code else "completed",
                "exit_code": exit_code,
                "cwd": tmp_path.as_uri(),
                "parsed_cmd": [command],
                "aggregated_output": output,
            },
        },
    }]

    assert (guide.resolve() in successful_reads(trace)) is expected


@pytest.mark.parametrize(
    "directory", ["workspace", "workspace # \u00e9 %"], ids=("plain", "encoded"),
)
def test_relative_reads_resolve_file_uri_working_directory(
    tmp_path: Path, directory: str,
) -> None:
    successful_reads = runpy.run_path(
        str(ROOT / "tests/integration/test_codex.py")
    )["successful_reads"]
    workspace = tmp_path / directory
    guide = workspace / "docs" / "codex.md"
    guide.parent.mkdir(parents=True)
    guide.write_text("# Installed guide\n", encoding="utf-8")
    trace = [{
        "type": "event_msg",
        "payload": {
            "type": "item_completed",
            "item": {
                "type": "CommandExecution",
                "status": "completed",
                "exit_code": 0,
                "cwd": workspace.as_uri(),
                "parsed_cmd": [{"type": "read", "path": "docs/codex.md"}],
                "aggregated_output": "# Installed guide\n",
            },
        },
    }]

    assert successful_reads(trace) == {guide.resolve()}


def _cat_trace(cwd: Path, command: str, output: str) -> list[dict]:
    return [{
        "type": "event_msg",
        "payload": {
            "type": "item_completed",
            "item": {
                "type": "CommandExecution",
                "status": "completed",
                "exit_code": 0,
                "cwd": cwd.as_uri(),
                "parsed_cmd": [{"type": "unknown", "cmd": command}],
                "aggregated_output": output,
            },
        },
    }]


def _write_skills(root: Path, names: tuple[str, ...]) -> dict[str, Path]:
    skills = {}
    for name in names:
        skill = root / "skills" / name / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text(f"# {name}\n" + f"{name} content " * 20, encoding="utf-8")
        skills[name] = skill.resolve()
    return skills


def test_brace_expanded_cat_counts_each_printed_file(tmp_path: Path) -> None:
    successful_reads = runpy.run_path(
        str(ROOT / "tests/integration/test_codex.py")
    )["successful_reads"]
    skills = _write_skills(tmp_path, ("egm-brainstorm", "egm-draft", "egm-review"))
    command = (f"pwd; cat {tmp_path.as_posix()}"
               "/skills/{egm-brainstorm,egm-draft,egm-review}/SKILL.md")
    output = "".join(path.read_text(encoding="utf-8") for path in skills.values())

    assert successful_reads(_cat_trace(tmp_path, command, output)) == set(skills.values())


def test_brace_expanded_cat_requires_each_file_in_output(tmp_path: Path) -> None:
    successful_reads = runpy.run_path(
        str(ROOT / "tests/integration/test_codex.py")
    )["successful_reads"]
    skills = _write_skills(tmp_path, ("egm-brainstorm", "egm-draft"))
    command = f"cat {tmp_path.as_posix()}" "/skills/{egm-brainstorm,egm-draft}/SKILL.md"
    output = skills["egm-draft"].read_text(encoding="utf-8")

    assert successful_reads(_cat_trace(tmp_path, command, output)) == {skills["egm-draft"]}


@pytest.mark.parametrize(
    "operand",
    [
        "skills/{egm-draft}/SKILL.md", "skills/egm-{a..c}/SKILL.md",
        "skills/${HOME,egm-draft}/SKILL.md", "'skills/{egm-draft,egm-a}/SKILL.md'",
        "skills/\\{egm-draft,egm-a\\}/SKILL.md",
        "skills/{egm-draft,egm-a}/SKILL.md # both",
        "skills/" + "{egm-draft,egm-a}" * 5 + "/SKILL.md",
        "skills/{egm-draft,egm-a" + ",x" * 16 + "}/SKILL.md",
    ],
    ids=(
        "single-option", "sequence", "parameter-expansion", "quoted", "escaped",
        "comment", "too-many-groups", "too-many-options",
    ),
)
def test_unexpandable_braces_are_rejected(tmp_path: Path, operand: str) -> None:
    successful_reads = runpy.run_path(
        str(ROOT / "tests/integration/test_codex.py")
    )["successful_reads"]
    skills = _write_skills(tmp_path, ("egm-draft", "egm-a"))
    output = "".join(path.read_text(encoding="utf-8") for path in skills.values())

    command = f"cat {tmp_path.as_posix()}/{operand}"

    assert not successful_reads(_cat_trace(tmp_path, command, output))
