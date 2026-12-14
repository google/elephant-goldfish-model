# Copyright 2026 Google LLC.
# SPDX-License-Identifier: Apache-2.0

"""Exercise the workflow's required-result gate without running hosted jobs."""

import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


def workflow() -> dict:
  return yaml.safe_load((ROOT / ".github/workflows/tests.yml").read_text())


def test_ci_waits_for_all_validation_jobs() -> None:
  jobs = workflow()["jobs"]
  assert set(jobs["ci"]["needs"]) == set(jobs) - {"ci"}
  assert jobs["ci"]["name"] == "CI"
  assert jobs["ci"]["if"] == "${{ always() }}"
  assert jobs["unit"]["strategy"]["fail-fast"] is False
  assert set(jobs["unit"]["strategy"]["matrix"]["os"]) == {
      "ubuntu-24.04", "windows-2025",
  }


def test_release_installs_test_group_before_tag_checkout() -> None:
  release = yaml.safe_load(
      (ROOT / ".github/workflows/release.yml").read_text())
  release_steps = release["jobs"]["build"]["steps"]
  release_install = "python -m pip install --group test"
  ci_install = (
      "python -m pip install --require-hashes --only-binary=:all: "
      "-r requirements/ci-test.txt")
  unit_steps = workflow()["jobs"]["unit"]["steps"]
  assert ci_install in [step.get("run") for step in unit_steps]
  install_index = next(i for i, step in enumerate(release_steps)
                       if step.get("run") == release_install)
  tag_index = next(i for i, step in enumerate(release_steps)
                   if step.get("id") == "source")
  assert install_index < tag_index, "Older tags may not define the test group"


def test_release_publishes_provenance_bundle() -> None:
  release = yaml.safe_load(
      (ROOT / ".github/workflows/release.yml").read_text())
  build = release["jobs"]["build"]["steps"]
  attest = next(step for step in build if step.get("id") == "attest")
  copy = next(step for step in build
              if "intoto.jsonl" in step.get("run", ""))
  assert copy["env"]["BUNDLE_PATH"] == "${{ steps.attest.outputs.bundle-path }}"
  assert build.index(attest) < build.index(copy)
  upload = next(step for step in build
                if step.get("uses", "").startswith("actions/upload-artifact"))
  assert "release/*.intoto.jsonl" in upload["with"]["path"]
  stage = release["jobs"]["draft"]["steps"][-1]["run"]
  assert '"release/egm-${RELEASE_TAG}.intoto.jsonl"' in stage
  assert 'cp release/RELEASE_NOTES.md "${STAGE_DIR}/EXIT_GATE_CHANGELOG"' in stage


def test_release_drafts_only_when_a_tag_is_selected() -> None:
  release = yaml.safe_load(
      (ROOT / ".github/workflows/release.yml").read_text())
  triggers = release[True]  # PyYAML interprets the unquoted GitHub key on as True.
  assert triggers["push"] == {"branches": ["main"], "paths": ["plugin.json"]}
  assert "workflow_dispatch" in triggers
  build_steps = release["jobs"]["build"]["steps"]
  checkout = next(step for step in build_steps
                  if step.get("uses", "").startswith("actions/checkout@"))
  source = next(step for step in build_steps if step.get("id") == "source")
  assert checkout["with"]["fetch-depth"] == 0
  assert build_steps.index(checkout) < build_steps.index(source)
  assert source["env"]["PREVIOUS_COMMIT"] == "${{ github.event.before }}"
  assert 'git show-ref --verify --quiet "refs/tags/$RELEASE_TAG"' in source["run"]
  assert 'test "$(git rev-parse "refs/tags/$RELEASE_TAG^{commit}")"' in source["run"]
  draft = release["jobs"]["draft"]
  assert draft["needs"] == "build"
  assert draft["if"] == "needs.build.outputs.tag != ''"
  draft_steps = draft["steps"]
  verify_idx, verify_step = next(
      (i, step) for i, step in enumerate(draft_steps)
      if "sha256sum -c" in step.get("run", "")
  )
  stage_idx, stage_step = next(
      (i, step) for i, step in enumerate(draft_steps)
      if "gcloud artifacts generic upload" in step.get("run", "")
  )
  verify_run = verify_step["run"]
  assert verify_run.index("sha256sum -c") < verify_run.index("git/refs")
  assert 'test "$(gh api "repos/$GH_REPO/commits/$RELEASE_TAG" --jq .sha)" = "$SOURCE_COMMIT"' in verify_run
  assert verify_idx < stage_idx
  stage_run = stage_step["run"]
  assert "publish_all: false" in stage_run
  assert "is_draft: true" in stage_run


@pytest.mark.parametrize("results,success", [
    ({"unit": "success"}, True),
    ({"unit": "failure"}, False),
    ({"unit": "cancelled"}, False),
    ({"unit": "skipped"}, False),
    ({"unit": "success", "site-validation": "success"}, True),
    ({"unit": "success", "site-validation": "failure"}, False),
    ({"unit": "success", "site-validation": "cancelled"}, False),
    ({"unit": "success", "site-validation": "skipped"}, False),
])
def test_ci_requires_successful_results(results: dict, success: bool) -> None:
  step = workflow()["jobs"]["ci"]["steps"][0]
  assert step["env"]["NEEDS_JSON"] == "${{ toJSON(needs) }}"
  shell = shutil.which("bash")
  assert shell, "POSIX bash is required for workflow shell checks"
  completed = subprocess.run(
      [shell, "-e", "-c", step["run"]],
      env={**os.environ, "NEEDS_JSON": json.dumps({
          name: {"result": result} for name, result in results.items()
      })},
      text=True, capture_output=True, timeout=10,
  )
  assert (completed.returncode == 0) is success, (
      completed.stdout + completed.stderr
  )


def test_every_workflow_job_has_timeout() -> None:
  for path in sorted((ROOT / ".github/workflows").glob("*.yml")):
    jobs = yaml.safe_load(path.read_text())["jobs"]
    for name, job in jobs.items():
      assert "timeout-minutes" in job, f"{path.name}: {name} has no timeout"
