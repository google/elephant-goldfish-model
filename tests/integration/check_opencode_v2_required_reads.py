# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Compare exported OpenCode reviewer dispatches with their stage requirements."""

import argparse
import json
from pathlib import Path
import re
from typing import Any

INVENTORY = Path(__file__).with_name("opencode_v2_required_reads.json")


def tool_records(export: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"name": part.get("name"), **part.get("state", {})}
        for message in export.get("messages", []) if message.get("type") == "assistant"
        for part in message.get("content", []) if part.get("type") == "tool"
    ]


def declared_reads(prompt: str) -> list[str] | None:
    _, header, tail = prompt.rpartition("EGM required reads:")
    if not header:
        return None
    heading, *lines = tail.split("\n")
    if not re.fullmatch(r"[*_\s]*", heading):
        return None
    paths = []
    for line in lines:
        if not line.strip():
            continue
        bullet = re.fullmatch(r"[-*]\s+[`\"']?(.+?)[`\"']?", line.strip())
        if not bullet:
            return None
        paths.append(bullet[1].strip())
    return paths


def compare(
    export: dict[str, Any], plan: list[dict[str, Any]], bundle: Path,
) -> list[dict[str, Any]]:
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    calls = [record for record in tool_records(export) if record["name"] == "subagent"]
    if not calls or len(calls) != len(plan):
        raise ValueError(f"Expected {len(plan)} dispatches, found {len(calls)}")
    report = []
    for number, (call, row) in enumerate(zip(calls, plan, strict=True), 1):
        stage, reviewer = str(row["stage"]), row["reviewer"]
        invocation = call.get("input") or {}
        paths = declared_reads(invocation.get("prompt") or "")
        entries = inventory[stage][reviewer]
        # Prompt rules omit the reviewer's own persona because the guard requires it; accept either form.
        required = {str(bundle / path) for path in entries if not path.startswith("agents/")}
        supplied = [Path(path) for path in row["files"]]
        if not bundle.is_absolute() or any(not path.is_absolute() for path in supplied):
            raise ValueError("The bundle and all supplied files require absolute paths")
        required.update(str(path) for path in supplied)
        expected = {str(bundle / path) for path in entries} | required
        actual = {str(Path(path)) for path in paths or []}
        missing, extra = sorted(required - actual), sorted(actual - expected)
        report.append({
            "dispatch": number, "stage": stage, "reviewer": reviewer,
            "actual_reviewer": invocation.get("agent"), "declared_reads": paths,
            "missing": missing, "extra": extra,
            "passed": invocation.get("agent") == reviewer and paths is not None and not (missing or extra),
        })
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path, help="Exported orchestrator session JSON")
    parser.add_argument("plan", type=Path, help="Expected dispatches in export order")
    parser.add_argument("--bundle", type=Path, required=True, help="Absolute candidate bundle path")
    args = parser.parse_args()
    try:
        report = compare(
            json.loads(args.session.read_text(encoding="utf-8")),
            json.loads(args.plan.read_text(encoding="utf-8")),
            args.bundle,
        )
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))
    return 0 if all(row["passed"] for row in report) else 1


if __name__ == "__main__":
    raise SystemExit(main())
