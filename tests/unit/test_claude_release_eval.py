# Copyright 2026 Google LLC. SPDX-License-Identifier: Apache-2.0
"""Offline tests for published Claude release checksum, provenance, and dry-run checks."""

import base64
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def release_eval(monkeypatch: pytest.MonkeyPatch) -> dict:
  monkeypatch.syspath_prepend(str(ROOT / "scripts"))
  return runpy.run_path(str(ROOT / "scripts/evaluate_claude_release.py"))


@pytest.fixture
def release_prep(monkeypatch: pytest.MonkeyPatch) -> dict:
  monkeypatch.syspath_prepend(str(ROOT / "scripts"))
  return runpy.run_path(str(ROOT / "scripts/prepare_release.py"))


def _write_provenance(path: Path, sha256: str) -> None:
  statement = {"subject": [{"name": "archive.zip", "digest": {"sha256": sha256}}]}
  payload = base64.b64encode(json.dumps(statement).encode("utf-8")).decode("ascii")
  path.write_text(json.dumps({"dsseEnvelope": {"payload": payload}}) + "\n", encoding="utf-8")


def test_select_release_pair_orders_stable_tags(release_eval: dict) -> None:
  select = release_eval["select_release_pair"]
  tags = ["v0.1.0", "v0.2.0-rc.1", "v0.10.0", "v0.2.0", "not-a-tag"]
  assert select(tags) == ("v0.10.0", "v0.2.0")
  assert select(tags, "v0.2.0") == ("v0.2.0", "v0.1.0")
  assert select(tags, "v0.1.0") == ("v0.1.0", None)


def test_verify_claude_archive_checksum_and_provenance(
    release_eval: dict, release_prep: dict, tmp_path: Path,
) -> None:
  version = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))["version"]
  tag = f"v{version}"
  commit = "b" * 40
  out = tmp_path / "rel"
  release_prep["prepare"](ROOT, tag, out, commit)

  archive = out / f"egm-claude-{version}.zip"
  digest = hashlib.sha256(archive.read_bytes()).hexdigest()
  _write_provenance(out / f"egm-{tag}.intoto.jsonl", digest)

  verified = release_eval["verify_claude_archive"](out, tag)
  assert verified["checksum_ok"] is True
  assert verified["provenance_status"] == "verified"
  assert verified["tag_sha"] == commit
  assert verified["sha256"] == digest

  # Multi-line bundle where the Claude digest appears on a later record.
  other_payload = base64.b64encode(
      json.dumps({"subject": [{"name": "other.zip", "digest": {"sha256": "1" * 64}}]}).encode("utf-8")
  ).decode("ascii")
  claude_payload = base64.b64encode(
      json.dumps({"subject": [{"name": archive.name, "digest": {"sha256": digest}}]}).encode("utf-8")
  ).decode("ascii")
  (out / f"egm-{tag}.intoto.jsonl").write_text(
      json.dumps({"dsseEnvelope": {"payload": other_payload}}) + "\n"
      + json.dumps({"dsseEnvelope": {"payload": claude_payload}}) + "\n",
      encoding="utf-8",
  )
  multi_verified = release_eval["verify_claude_archive"](out, tag)
  assert multi_verified["provenance_status"] == "verified"

  # Mismatched provenance digest is caught explicitly.
  _write_provenance(out / f"egm-{tag}.intoto.jsonl", "0" * 64)
  mismatched = release_eval["verify_claude_archive"](out, tag)
  assert mismatched["provenance_status"] == "mismatch"

  # Corrupted SHA256SUMS entry fails checksum_ok.
  (out / "SHA256SUMS").write_text(f"{'0' * 64}  {archive.name}\n", encoding="utf-8")
  bad_sum = release_eval["verify_claude_archive"](out, tag)
  assert bad_sum["checksum_ok"] is False


def test_compare_case_results_separates_missing_from_failed(release_eval: dict) -> None:
  compare = release_eval["compare_case_results"]
  result = compare(
      ["scoped-read", "denied-persona", "known-blocker", "sound-plan"],
      target_results={"scoped-read": "passed", "denied-persona": "failed", "known-blocker": "passed"},
      previous_results={"scoped-read": "passed", "denied-persona": "passed", "known-blocker": "failed"},
  )
  assert result["summary"] == {"passed": 2, "failed": 1, "missing": 1}
  by_case = {row["case"]: row for row in result["cases"]}
  assert by_case["denied-persona"]["delta"] == "regressed"
  assert by_case["known-blocker"]["delta"] == "fixed"
  assert by_case["sound-plan"]["delta"] == "missing_coverage"


def test_cli_dry_run_exits_zero_and_marks_missing_cases(
    release_prep: dict, tmp_path: Path,
) -> None:
  version = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))["version"]
  tag = f"v{version}"
  out = tmp_path / "rel"
  release_prep["prepare"](ROOT, tag, out, "c" * 40)
  archive = out / f"egm-claude-{version}.zip"
  _write_provenance(out / f"egm-{tag}.intoto.jsonl", hashlib.sha256(archive.read_bytes()).hexdigest())

  proc = subprocess.run(
      [
          sys.executable, str(ROOT / "scripts/evaluate_claude_release.py"),
          "--target-dir", str(out), "--target-tag", tag, "--dry-run",
      ],
      capture_output=True, text=True, check=True,
  )
  report = json.loads(proc.stdout)
  assert report["dry_run"] is True
  assert report["target"]["checksum_ok"] is True
  assert report["target"]["provenance_status"] == "verified"
  assert report["comparison"]["summary"] == {"passed": 0, "failed": 0, "missing": 5}


def test_cli_with_case_metadata_records_session_and_usage(
    release_prep: dict, tmp_path: Path,
) -> None:
  version = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))["version"]
  tag = f"v{version}"
  out = tmp_path / "rel"
  release_prep["prepare"](ROOT, tag, out, "d" * 40)
  results_file = tmp_path / "results.json"
  results_file.write_text(
      json.dumps({
          "scoped-read": {"status": "passed", "session_id": "sess_1", "elapsed_seconds": 12.4, "token_usage": 900},
          "denied-persona": {"status": "failed", "infra_error": "timeout"},
      }),
      encoding="utf-8",
  )
  proc = subprocess.run(
      [
          sys.executable, str(ROOT / "scripts/evaluate_claude_release.py"),
          "--target-dir", str(out), "--target-tag", tag,
          "--target-results", str(results_file), "--dry-run",
      ],
      capture_output=True, text=True, check=True,
  )
  report = json.loads(proc.stdout)
  assert report["comparison"]["summary"] == {"passed": 1, "failed": 1, "missing": 3}
  by_case = {row["case"]: row for row in report["comparison"]["cases"]}
  assert by_case["scoped-read"]["target_detail"]["session_id"] == "sess_1"
  assert by_case["denied-persona"]["target_detail"]["infra_error"] == "timeout"
