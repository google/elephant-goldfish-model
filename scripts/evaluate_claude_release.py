# Copyright 2026 Google LLC. SPDX-License-Identifier: Apache-2.0
"""Credential-free verification and comparison of published Claude releases."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import zipfile

from prepare_release import tag_version

DEFAULT_CASES = ("scoped-read", "denied-persona", "known-blocker", "sound-plan", "insufficient-evidence")
VALID_STATUSES = frozenset({"passed", "failed", "missing"})


def select_release_pair(tags: list[str], target_tag: str | None = None) -> tuple[str, str | None]:
    """Select the target stable tag and its preceding stable tag."""
    stable: list[tuple[tuple[int, int, int], str]] = []
    for tag in tags:
        try:
            ver = tuple(int(part) for part in tag_version(tag).split("."))
        except ValueError:
            continue
        stable.append(((ver[0], ver[1], ver[2]), tag))
    stable.sort(key=lambda item: item[0])
    if not stable:
        raise ValueError("No valid stable vMAJOR.MINOR.PATCH tags found")
    ordered = [tag for _, tag in stable]
    chosen = target_tag if target_tag is not None else ordered[-1]
    if chosen not in ordered:
        raise ValueError(f"Target tag {chosen!r} not found in stable tags")
    idx = ordered.index(chosen)
    return chosen, ordered[idx - 1] if idx > 0 else None


def _check_provenance(bundle_path: Path, expected_sha256: str) -> str:
    """Verify an in-toto/Sigstore JSONL provenance bundle against the archive digest."""
    if not bundle_path.is_file():
        return "missing"
    saw_record = False
    try:
        for line in bundle_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            saw_record = True
            record = json.loads(line)
            envelope = record.get("dsseEnvelope", record)
            statement = json.loads(base64.b64decode(envelope["payload"]).decode("utf-8"))
            digests = [s.get("digest", {}).get("sha256") for s in statement.get("subject", [])]
            if expected_sha256 in digests:
                return "verified"
    except Exception:
        return "invalid"
    return "mismatch" if saw_record else "invalid"


def verify_claude_archive(release_dir: Path, tag: str) -> dict:
    """Verify Claude ZIP integrity, SHA256SUMS entry, and provenance bundle."""
    version = tag_version(tag)
    archive_name = f"egm-claude-{version}.zip"
    archive_path = release_dir / archive_name
    if not archive_path.is_file():
        raise FileNotFoundError(f"Missing Claude archive: {archive_path}")
    sha256 = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    with zipfile.ZipFile(archive_path) as bundle:
        if bundle.testzip() is not None:
            raise ValueError(f"Corrupt ZIP archive: {archive_name}")
        manifest_name = ".claude-plugin/plugin.json" if ".claude-plugin/plugin.json" in bundle.namelist() else "plugin.json"
        if json.loads(bundle.read(manifest_name)).get("version") != version:
            raise ValueError(f"{archive_name}: manifest version does not match {tag}")
    sums_path = release_dir / "SHA256SUMS"
    recorded = {}
    if sums_path.is_file():
        for line in sums_path.read_text(encoding="utf-8").splitlines():
            if "  " in line:
                digest, name = line.split("  ", 1)
                recorded[name.strip()] = digest.strip()
    checksum_ok = recorded.get(archive_name) == sha256
    provenance_status = _check_provenance(release_dir / f"egm-{tag}.intoto.jsonl", sha256)
    notes_path = release_dir / "RELEASE_NOTES.md"
    tag_sha = None
    if notes_path.is_file():
        match = re.search(r"Declared source:\s*`([0-9a-f]{40})`", notes_path.read_text(encoding="utf-8"))
        tag_sha = match.group(1) if match else None
    return {
        "tag": tag, "version": version, "tag_sha": tag_sha, "archive_name": archive_name,
        "sha256": sha256, "checksum_ok": checksum_ok, "provenance_status": provenance_status,
    }


def _normalize_case(entry: str | dict | None) -> dict:
    """Normalize a string status or rich case record into status + metadata."""
    if entry is None:
        return {"status": "missing"}
    if isinstance(entry, str):
        if entry not in VALID_STATUSES:
            raise ValueError(f"Unsupported case status: {entry!r}")
        return {"status": entry}
    status = entry.get("status", "missing")
    if status not in VALID_STATUSES:
        raise ValueError(f"Unsupported case status: {status!r}")
    return {
        "status": status,
        "session_id": entry.get("session_id"),
        "elapsed_seconds": entry.get("elapsed_seconds"),
        "token_usage": entry.get("token_usage"),
        "infra_error": entry.get("infra_error"),
    }


def compare_case_results(
    cases: list[str] | tuple[str, ...],
    target_results: dict[str, str | dict],
    previous_results: dict[str, str | dict] | None = None,
) -> dict:
    """Compare target vs. previous results while keeping missing distinct from failed."""
    prev = previous_results or {}
    rows, counts = [], {"passed": 0, "failed": 0, "missing": 0}
    for case in cases:
        t_rec = _normalize_case(target_results.get(case))
        p_rec = _normalize_case(prev.get(case))
        t_stat, p_stat = t_rec["status"], p_rec["status"]
        counts[t_stat] += 1
        delta = "missing_coverage" if t_stat == "missing" else (
            "regressed" if p_stat == "passed" and t_stat == "failed" else (
                "fixed" if p_stat == "failed" and t_stat == "passed" else t_stat
            )
        )
        rows.append({"case": case, "previous": p_stat, "target": t_stat, "delta": delta, "target_detail": t_rec})
    return {"cases": rows, "summary": counts}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-dir", type=Path, required=True)
    parser.add_argument("--target-tag", required=True)
    parser.add_argument("--previous-dir", type=Path)
    parser.add_argument("--previous-tag")
    parser.add_argument("--target-results", type=Path, help="Optional JSON map of case results.")
    parser.add_argument("--previous-results", type=Path, help="Optional JSON map of prior case results.")
    parser.add_argument("--dry-run", action="store_true", help="Report missing cases without running live probes.")
    args = parser.parse_args()
    t_res = json.loads(args.target_results.read_text(encoding="utf-8")) if args.target_results else {}
    p_res = json.loads(args.previous_results.read_text(encoding="utf-8")) if args.previous_results else {}
    report = {
        "dry_run": args.dry_run,
        "target": verify_claude_archive(args.target_dir, args.target_tag),
        "previous": verify_claude_archive(args.previous_dir, args.previous_tag)
        if args.previous_dir and args.previous_tag else None,
        "comparison": compare_case_results(DEFAULT_CASES, t_res, p_res),
    }
    print(json.dumps(report, indent=2))
    return 0 if report["target"]["checksum_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
