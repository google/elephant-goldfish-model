# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Unit tests for the Antigravity CLI headless evaluation workflow and design doc."""

from pathlib import Path
import re

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW_PATH = ROOT / ".github/workflows/antigravity-cli-eval.yml"
SHA_PIN_RE = re.compile(r"^[^@]+@[0-9a-f]{40}$")
EXPECTED_AGY_URL = (
    "https://storage.googleapis.com/antigravity-public/antigravity-cli/"
    "1.5.21-6662629461196800/linux-x64/cli_linux_x64.tar.gz"
)
EXPECTED_AGY_SHA512 = (
    "bc704c0539f15dcf6f9b0661a68a2a5c18d63ef5e87061b677200e0c2f44cb93"
    "ab8920fd3db609cd54b061559620734955112fdc64900ddaa7c48ad621dc06ae"
)


def load_workflow() -> dict:
  return yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))


def test_workflow_triggers_and_paths() -> None:
  wf = load_workflow()
  assert wf["name"] == "Antigravity CLI Eval"
  # PyYAML interprets unquoted GitHub Actions key `on:` as boolean True.
  triggers = wf[True]

  assert triggers["push"] == {"branches": ["main"], "paths": ["plugin.json"]}

  pr_paths = set(triggers["pull_request"]["paths"])
  expected_paths = {
      "skills/**",
      "agents/**",
      "resources/**",
      "plugin.json",
      "tools/managed_agents_eval/**",
      "tools/antigravity_cli_eval/**",
      ".github/workflows/antigravity-cli-eval.yml",
  }
  assert expected_paths.issubset(pr_paths)

  inputs = triggers["workflow_dispatch"]["inputs"]
  assert set(inputs["backend"]["options"]) == {"gemini-api", "adc"}
  assert inputs["backend"]["default"] == "gemini-api"
  assert inputs["model"]["default"] == "gemini-4-hydrogen-medium"
  assert inputs["judge_model"]["default"] == "gemini-3.1-pro-preview"
  assert "skill" in inputs
  assert inputs["shard"]["options"] == ["all", *(str(i) for i in range(8))]


def test_workflow_permissions_and_timeouts() -> None:
  wf = load_workflow()
  assert wf["permissions"] == {"contents": "read"}

  jobs = wf["jobs"]
  assert set(jobs) == {"antigravity-cli-eval", "comment"}
  assert jobs["antigravity-cli-eval"]["timeout-minutes"] == 30
  strategy = jobs["antigravity-cli-eval"]["strategy"]
  assert strategy["max-parallel"] == 2
  assert "'[0,1,2,3,4,5,6,7]'" in strategy["matrix"]["shard"]
  assert jobs["comment"]["timeout-minutes"] == 5
  assert jobs["comment"]["permissions"] == {"pull-requests": "write"}


def test_every_action_is_sha_pinned_and_checkout_disables_credentials() -> None:
  wf = load_workflow()
  found_uses = []
  found_checkout = False

  for job in wf["jobs"].values():
    for step in job["steps"]:
      uses = step.get("uses")
      if uses:
        found_uses.append(uses)
        assert SHA_PIN_RE.match(uses), f"Action not pinned to 40-hex SHA: {uses}"
        if uses.startswith("actions/checkout@"):
          found_checkout = True
          assert step.get("with", {}).get("persist-credentials") is False

  assert found_checkout, "Expected at least one actions/checkout step"
  assert len(found_uses) >= 5


def test_eval_job_verifies_pinned_antigravity_sha512_before_extract() -> None:
  wf = load_workflow()
  steps = wf["jobs"]["antigravity-cli-eval"]["steps"]

  install_step = next(
      step for step in steps if "sha512sum -c -" in step.get("run", "")
  )
  assert install_step["env"]["AGY_TARBALL_URL"] == EXPECTED_AGY_URL
  assert install_step["env"]["AGY_SHA512"] == EXPECTED_AGY_SHA512
  script = install_step["run"]
  assert "pyyaml==6.0.3" in script
  assert script.index("sha512sum -c -") < script.index("tar -xzf")


def test_eval_job_unsets_cross_backend_secrets_and_falls_back_to_dry_run() -> None:
  wf = load_workflow()
  steps = wf["jobs"]["antigravity-cli-eval"]["steps"]

  run_step = next(
      step
      for step in steps
      if "python3 tools/antigravity_cli_eval/runner.py" in step.get("run", "")
  )
  script = run_step["run"]
  assert 'LIVE_ENABLED="false"' in script
  assert "ARGS+=(--dry-run)" in script
  assert 'chmod 600 "${ADC_FILE}"' in script
  assert "trap cleanup EXIT" in script
  assert "unset AGY_ADC_AUTH GOOGLE_APPLICATION_CREDENTIALS" in script
  assert "unset GEMINI_API_KEY GOOGLE_API_KEY GOOGLE_GEMINI_BASE_URL" in script
  assert "unset GEMINI_API_KEY_SECRET GCP_ADC_CREDENTIALS_JSON" in script
  assert "IS_SAME_REPO_PR" in run_step["env"]
  assert run_step["env"]["SHARD_COUNT"] == "${{ (github.event_name == 'pull_request' || inputs.scenario) && 1 || 8 }}"
  assert run_step["env"]["INPUT_MODEL"] == "${{ inputs.model || 'gemini-4-hydrogen-medium' }}"
  assert run_step["env"]["AGY_CLI_DISABLE_AUTO_UPDATE"] == "true"
  assert run_step["env"]["INPUT_JUDGE_MODEL"] == "${{ inputs.judge_model || 'gemini-3.1-pro-preview' }}"


def test_comment_job_is_checkout_free_and_uses_unique_marker() -> None:
  wf = load_workflow()
  comment = wf["jobs"]["comment"]

  assert comment["needs"] == "antigravity-cli-eval"
  assert "github.event.pull_request.head.repo.full_name == github.repository" in comment["if"]

  for step in comment["steps"]:
    assert not step.get("uses", "").startswith("actions/checkout@")

  script_step = next(
      step
      for step in comment["steps"]
      if step.get("uses", "").startswith("actions/github-script@")
  )
  assert "<!-- egm-antigravity-cli-eval -->" in script_step["with"]["script"]


def test_design_doc_exists_and_is_indexed() -> None:
  doc_path = ROOT / "docs/designs/antigravity_cli_eval.md"
  readme_path = ROOT / "docs/designs/README.md"

  assert doc_path.is_file()
  readme_text = readme_path.read_text(encoding="utf-8")
  assert "[antigravity_cli_eval.md](antigravity_cli_eval.md)" in readme_text
  assert "gemini_cli_eval.md" not in readme_text
