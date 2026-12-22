# Copyright 2026 Google LLC.
# SPDX-License-Identifier: Apache-2.0

"""Keep Python dependency installation in audited CI jobs hash-verified."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_test_harness_and_release_workflows_use_hash_locked_python_dependencies() -> None:
  workflows = (
      ROOT / ".github/workflows/tests.yml",
      ROOT / ".github/workflows/harness-probes.yml",
      ROOT / ".github/workflows/openspec-fixtures.yml",
      ROOT / ".github/workflows/release.yml",
  )
  installs = []
  for workflow in workflows:
    text = workflow.read_text(encoding="utf-8")
    assert 'pip install --upgrade "pip>=25.1"' not in text
    assert "pip install --group" not in text
    installs.extend(
        line.strip() for line in text.splitlines()
        if "python -m pip install" in line)

  assert installs
  assert all("--require-hashes" in line for line in installs)
  assert all("--only-binary=:all:" in line for line in installs)
  assert (ROOT / "requirements/ci-lint.txt").is_file()
  assert (ROOT / "requirements/ci-test.txt").is_file()
