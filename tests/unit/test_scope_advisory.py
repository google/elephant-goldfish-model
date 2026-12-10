# Copyright 2026 Google LLC.
# SPDX-License-Identifier: Apache-2.0

"""Run the actual scope workflow against an offline GitHub API harness."""

import os
from pathlib import Path
import subprocess
import sys

import yaml


def test_scope_advisory() -> None:
  root = Path(__file__).resolve().parents[2]
  workflow = yaml.safe_load(
      (root / ".github/workflows/pr-scope-advisory.yml").read_text()
  )
  steps = workflow["jobs"]["scope-advisory"]["steps"]
  script = next(step["with"]["script"] for step in steps
                if step.get("uses", "").startswith("actions/github-script@"))
  result = subprocess.run(
      ["node", str(root / "tests/scope_advisory.cjs")],
      input=script, capture_output=True, text=True, timeout=120,
      env={**os.environ, "PYTHON": sys.executable},
  )
  assert result.returncode == 0, result.stdout + result.stderr


def test_template_job_runs_shared_validator_from_trusted_checkout() -> None:
  root = Path(__file__).resolve().parents[2]
  raw = (root / ".github/workflows/pr-scope-advisory.yml").read_text()
  jobs = yaml.safe_load(raw)["jobs"]
  assert raw.count("zizmor: ignore[dangerous-triggers]") == 1

  template = jobs["template"]
  assert template["permissions"] == {"contents": "read"}
  checkout, check = template["steps"]
  assert checkout["uses"].startswith("actions/checkout@")
  assert checkout["with"]["ref"] == "${{ github.event.repository.default_branch }}"
  assert checkout["with"]["persist-credentials"] is False
  assert check["run"] == "python3 .github/scripts/pr_template.py"
  assert check["env"] == {"PR_BODY": "${{ github.event.pull_request.body }}"}

  scope = jobs["scope-advisory"]
  assert scope["needs"] == "template"
  assert scope["permissions"] == {"pull-requests": "write", "issues": "write"}
  assert not any(
      step.get("uses", "").startswith("actions/checkout@")
      for step in scope["steps"]
  )
