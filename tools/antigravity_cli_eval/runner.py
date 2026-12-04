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

"""Headless Antigravity CLI (`agy`) evaluation runner for EGM scenario suites.

Stages a rubric-free EGM plugin into an isolated per-scenario `HOME` under
`.gemini/config/plugins/egm/`, executes `test_scenarios.yaml` suites via
`antigravity` / `agy` (`--output-format stream-json`), evaluates deterministic
per-turn assertions plus Gemini rubric grading, and writes JSON and Markdown
summaries.
"""

from __future__ import annotations

import argparse
from concurrent import futures
import dataclasses
import datetime
import json
import os
import pathlib
import random
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Callable, Sequence

# Allow direct invocation via `python3 tools/antigravity_cli_eval/runner.py`.
_REPO_ROOT_CANDIDATE = pathlib.Path(__file__).resolve().parents[2]
if str(_REPO_ROOT_CANDIDATE) not in sys.path:
  sys.path.insert(0, str(_REPO_ROOT_CANDIDATE))

from tools.antigravity_cli_eval import grader as agy_grader  # noqa: E402
from tools.managed_agents_eval.runner import (  # noqa: E402
    EXCLUDED_DIR_NAMES,
    EXCLUDED_FILE_NAMES,
    Assertion,
    EvalRunReport,
    ScenarioEvalResult,
    _evaluate_turn_assertions,
    _extract_turn_prompts,
    _filter_suites,
    build_outcome_rubric,
    detect_egm_version,
    evaluate_assertions,
    load_scenarios,
    render_markdown_summary,
)

__all__ = [
    "ANTIGRAVITY_CLI_VERSION",
    "EXCLUDED_DIR_NAMES",
    "EXCLUDED_FILE_NAMES",
    "DEFAULT_BACKEND",
    "DEFAULT_JUDGE_BACKEND",
    "DEFAULT_JUDGE_MODEL",
    "DEFAULT_MAX_PARALLEL",
    "DEFAULT_MODEL",
    "DEFAULT_TURN_TIMEOUT_SECONDS",
    "HARNESS_MODE",
    "SUPPORTED_BACKENDS",
    "SUPPORTED_JUDGE_BACKENDS",
    "AntigravityScenarioEvalResult",
    "Assertion",
    "EvalRunReport",
    "ScenarioEvalResult",
    "StreamTurnResult",
    "assert_no_rubric_leaks",
    "build_isolated_env",
    "build_outcome_rubric",
    "detect_egm_version",
    "evaluate_assertions",
    "load_scenarios",
    "main",
    "parse_stream_json_output",
    "render_antigravity_markdown_summary",
    "render_markdown_summary",
    "resolve_agy_command",
    "resolve_judge_backend",
    "run_eval_suite",
    "run_scenario",
    "scenario_has_rubric",
    "stage_antigravity_home",
]

ANTIGRAVITY_CLI_VERSION = "1.5.21"
SUPPORTED_BACKENDS = frozenset({"gemini-api", "adc"})
SUPPORTED_JUDGE_BACKENDS = frozenset({"auto", "gemini-api", "vertex"})
DEFAULT_BACKEND = "gemini-api"
DEFAULT_JUDGE_BACKEND = "auto"
DEFAULT_MODEL = "gemini-4-hydrogen-medium"
DEFAULT_JUDGE_MODEL = agy_grader.DEFAULT_JUDGE_MODEL
DEFAULT_MAX_PARALLEL = 4
DEFAULT_TURN_TIMEOUT_SECONDS = 180
HARNESS_MODE = "antigravity-cli"

_ADC_ENV_KEYS_TO_STRIP = (
    "GCP_TOKEN",
    "GCP_ACCESS_TOKEN",
    "GOOGLE_OAUTH_ACCESS_TOKEN",
    "CLOUDSDK_AUTH_ACCESS_TOKEN_FILE",
    "GOOGLE_APPLICATION_CREDENTIALS",
    "AGY_ADC_AUTH",
    "GEMINI_API_KEY_SECRET",
    "GOOGLE_GENAI_USE_VERTEXAI",
    "GOOGLE_CLOUD_PROJECT",
    "GOOGLE_CLOUD_LOCATION",
)

_GEMINI_API_ENV_KEYS_TO_STRIP = (
    "GEMINI_API_KEY",
    "GEMINI_API_KEY_SECRET",
    "GOOGLE_API_KEY",
    "GOOGLE_GEMINI_BASE_URL",
)

_SUBAGENT_TOOL_NAMES = frozenset(
    {"invoke_subagent", "invoke_agent", "delegate_to_agent"}
)


@dataclasses.dataclass
class AntigravityScenarioEvalResult(ScenarioEvalResult):
  """Scenario evaluation outcome extended with subagent invocation counts."""

  subagent_call_count: int = 0


@dataclasses.dataclass
class StreamTurnResult:
  """Parsed output and metrics for a single headless Antigravity CLI turn."""

  response: str = ""
  conversation_id: str = ""
  input_tokens: int = 0
  output_tokens: int = 0
  cache_read_input_tokens: int = 0
  total_tokens: int = 0
  tool_use_count: int = 0
  tool_error_count: int = 0
  subagent_call_count: int = 0
  error_message: str = ""


def _is_excluded_rel_path(rel_path: pathlib.PurePosixPath) -> bool:
  """Returns True when a staged plugin path must be excluded."""
  if any(part in EXCLUDED_DIR_NAMES for part in rel_path.parts):
    return True
  if rel_path.name in EXCLUDED_FILE_NAMES:
    return True
  if rel_path.name.endswith(".pyc"):
    return True
  return False


def _copy_tree_filtered(
    src_root: pathlib.Path,
    dst_root: pathlib.Path,
    repo_root: pathlib.Path,
) -> list[pathlib.Path]:
  """Copies regular non-excluded files from src_root into dst_root."""
  copied: list[pathlib.Path] = []
  if not src_root.is_dir() or src_root.is_symlink():
    return copied

  resolved_repo = repo_root.resolve()
  for child in sorted(src_root.rglob("*")):
    if child.is_symlink() or not child.is_file():
      continue
    resolved_child = child.resolve()
    if not resolved_child.is_relative_to(resolved_repo):
      continue
    rel_under_src = pathlib.PurePosixPath(child.relative_to(src_root).as_posix())
    if _is_excluded_rel_path(rel_under_src):
      continue
    dst_path = dst_root / pathlib.Path(*rel_under_src.parts)
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(resolved_child, dst_path)
    copied.append(dst_path)
  return copied


def assert_no_rubric_leaks(root_dir: pathlib.Path) -> None:
  """Fail-closed guard ensuring zero rubric files exist under root_dir."""
  leaked: list[str] = []
  for path in root_dir.rglob("*"):
    if path.name in EXCLUDED_FILE_NAMES:
      leaked.append(path.relative_to(root_dir).as_posix())
  if leaked:
    raise RuntimeError(
        "Rubric leak guard failed; excluded files present under "
        f"{root_dir}: {', '.join(sorted(leaked))}"
    )


def stage_antigravity_home(
    repo_root: pathlib.Path,
    home_dir: pathlib.Path,
    workspace_dir: pathlib.Path,
    *,
    backend: str = DEFAULT_BACKEND,
) -> list[str]:
  """Stages a clean, rubric-free EGM plugin into an isolated Antigravity HOME.

  Populates:
    - `<home_dir>/.gemini/config/plugins/egm/` with `plugin.json`, `skills/`,
      `agents/`, `resources/`, and `rules/` (rubric-free, unmodified agents)
    - `<home_dir>/.gemini/antigravity-cli/settings.json` with non-workspace
      access, skills enabled, and `"modelProvider": "gemini"` on `gemini-api`
    - fresh empty `<workspace_dir>`

  Args:
    repo_root: Root directory of the EGM plugin repository.
    home_dir: Fresh isolated HOME directory for the scenario.
    workspace_dir: Fresh empty working directory for the scenario.
    backend: Antigravity CLI auth backend (`gemini-api` or `adc`).

  Returns:
    Sorted list of relative POSIX file paths staged under `home_dir`.
  """
  if backend not in SUPPORTED_BACKENDS:
    supported = ", ".join(sorted(SUPPORTED_BACKENDS))
    raise ValueError(
        f"Unsupported backend {backend!r}; expected one of: {supported}."
    )

  resolved_repo = repo_root.resolve()
  home_dir.mkdir(parents=True, exist_ok=True)
  workspace_dir.mkdir(parents=True, exist_ok=True)

  plugin_dir = home_dir / ".gemini" / "config" / "plugins" / "egm"
  plugin_dir.mkdir(parents=True, exist_ok=True)

  for subdir in ("skills", "agents", "resources", "rules"):
    src_dir = resolved_repo / subdir
    if src_dir.is_dir() and not src_dir.is_symlink():
      _copy_tree_filtered(src_dir, plugin_dir / subdir, resolved_repo)

  plugin_manifest = resolved_repo / "plugin.json"
  if plugin_manifest.is_file() and not plugin_manifest.is_symlink():
    resolved_manifest = plugin_manifest.resolve()
    if resolved_manifest.is_relative_to(resolved_repo):
      shutil.copy2(resolved_manifest, plugin_dir / "plugin.json")

  settings_dir = home_dir / ".gemini" / "antigravity-cli"
  settings_dir.mkdir(parents=True, exist_ok=True)
  settings: dict[str, Any] = {
      "allowNonWorkspaceAccess": True,
      "experimental": {"skills": True},
  }
  if backend == "gemini-api":
    settings["modelProvider"] = "gemini"
  (settings_dir / "settings.json").write_text(
      json.dumps(settings, indent=2) + "\n", encoding="utf-8"
  )

  assert_no_rubric_leaks(home_dir)
  assert_no_rubric_leaks(workspace_dir)

  return sorted(
      p.relative_to(home_dir).as_posix()
      for p in home_dir.rglob("*")
      if p.is_file()
  )


def resolve_agy_command(agy_bin: str | None = None) -> list[str]:
  """Resolves the base command used to invoke Antigravity CLI."""
  explicit = (
      agy_bin if agy_bin is not None else os.environ.get("AGY_BIN", "")
  ).strip()
  if explicit:
    return shlex.split(explicit)
  if shutil.which("agy"):
    return ["agy"]
  if shutil.which("antigravity"):
    return ["antigravity"]
  return ["agy"]


def resolve_judge_backend(backend: str, judge_backend: str) -> str:
  """Resolves --judge-backend='auto' to 'gemini-api' or 'vertex'."""
  if judge_backend not in SUPPORTED_JUDGE_BACKENDS:
    supported = ", ".join(sorted(SUPPORTED_JUDGE_BACKENDS))
    raise ValueError(
        f"Unsupported judge_backend {judge_backend!r}; expected one of: "
        f"{supported}."
    )
  if judge_backend == "auto":
    return "gemini-api" if backend == "gemini-api" else "vertex"
  return judge_backend


def build_isolated_env(
    *,
    home_dir: pathlib.Path,
    backend: str,
    base_env: dict[str, str] | None = None,
) -> dict[str, str]:
  """Builds a per-scenario environment isolating HOME and backend secrets."""
  if backend not in SUPPORTED_BACKENDS:
    supported = ", ".join(sorted(SUPPORTED_BACKENDS))
    raise ValueError(
        f"Unsupported backend {backend!r}; expected one of: {supported}."
    )

  env = dict(base_env if base_env is not None else os.environ)
  orig_home = env.get("HOME", "")

  if backend == "adc":
    for key in _GEMINI_API_ENV_KEYS_TO_STRIP:
      env.pop(key, None)
    if not env.get("GOOGLE_APPLICATION_CREDENTIALS") and orig_home:
      adc_path = (
          pathlib.Path(orig_home)
          / ".config"
          / "gcloud"
          / "application_default_credentials.json"
      )
      if adc_path.is_file():
        env["GOOGLE_APPLICATION_CREDENTIALS"] = str(adc_path)
    env["AGY_ADC_AUTH"] = "true"
  else:
    for key in _ADC_ENV_KEYS_TO_STRIP:
      env.pop(key, None)

  env["HOME"] = str(home_dir)
  env["XDG_CONFIG_HOME"] = str(home_dir / ".config")
  return env


def _extract_step_text(step: dict[str, Any]) -> str:
  """Extracts assistant response text from a PLANNER_RESPONSE step payload."""
  planner = step.get("plannerResponse") or step.get("planner_response")
  if isinstance(planner, dict):
    for key in ("modifiedResponse", "modified_response", "response", "text"):
      val = planner.get(key)
      if isinstance(val, str) and val.strip():
        return val
  for key in ("response", "content", "text"):
    val = step.get(key)
    if isinstance(val, str) and val.strip():
      return val
  return ""


def _extract_usage_dict(usage: dict[str, Any]) -> tuple[int, int, int, int]:
  """Extracts (input, output, cache_read, total) tokens from a usage dict."""
  inp = int(usage.get("input_tokens", usage.get("inputTokens", 0)) or 0)
  out = int(usage.get("output_tokens", usage.get("outputTokens", 0)) or 0)
  thinking = int(
      usage.get("thinking_tokens", usage.get("thinkingTokens", 0)) or 0
  )
  cache_read = int(
      usage.get("cache_read_tokens", usage.get("cacheReadTokens", 0)) or 0
  )
  default_total = inp + out + thinking
  tot = int(
      usage.get("total_tokens", usage.get("totalTokens", default_total)) or 0
  )
  return inp, out, cache_read, tot


def parse_stream_json_output(stdout: str) -> StreamTurnResult:
  """Parses NDJSON `stream-json` output from Antigravity CLI."""
  stripped = stdout.strip()
  if not stripped:
    raise ValueError("Antigravity CLI produced empty stdout.")

  turn = StreamTurnResult()
  valid_events = 0
  has_result_usage = False
  fallback_planner_response = ""
  seen_step_usage: dict[str, tuple[int, int, int, int]] = {}
  seen_tool_ids: set[str] = set()
  seen_tool_error_ids: set[str] = set()
  seen_subagent_ids: set[str] = set()

  for line_idx, raw_line in enumerate(stripped.splitlines()):
    line = raw_line.strip()
    if not line or not line.startswith("{"):
      continue
    try:
      obj = json.loads(line)
    except json.JSONDecodeError:
      continue
    if not isinstance(obj, dict):
      continue
    valid_events += 1

    event_type = str(obj.get("event", obj.get("type", ""))).strip().lower()
    if event_type == "result":
      res = obj.get("result")
      res_dict = res if isinstance(res, dict) else obj
      if res_dict.get("conversation_id"):
        turn.conversation_id = str(res_dict["conversation_id"])
      elif res_dict.get("conversationId"):
        turn.conversation_id = str(res_dict["conversationId"])
      if isinstance(res_dict.get("response"), str):
        turn.response = res_dict["response"]
      usage = res_dict.get("usage")
      if isinstance(usage, dict):
        (
            turn.input_tokens,
            turn.output_tokens,
            turn.cache_read_input_tokens,
            turn.total_tokens,
        ) = _extract_usage_dict(usage)
        has_result_usage = True
      if res_dict.get("is_error") or res_dict.get("error"):
        turn.error_message = str(
            res_dict.get("error") or res_dict.get("message") or "CLI error"
        )
    elif event_type == "error":
      turn.error_message = str(
          obj.get("error") or obj.get("message") or "Stream error event"
      )
    elif event_type == "step_update":
      if obj.get("conversation_id") and not turn.conversation_id:
        turn.conversation_id = str(obj["conversation_id"])
      step = obj.get("step")
      step_dict = step if isinstance(step, dict) else obj
      step_id = str(
          obj.get("step_index", step_dict.get("id", f"line-{line_idx}"))
      )
      step_type = str(
          step_dict.get("type", step_dict.get("stepType", ""))
      ).upper()

      if "PLANNER_RESPONSE" in step_type:
        candidate_text = _extract_step_text(step_dict)
        if candidate_text:
          fallback_planner_response = candidate_text

      usage = step_dict.get("usage") or obj.get("usage")
      if isinstance(usage, dict):
        seen_step_usage[step_id] = _extract_usage_dict(usage)

      tool_name = str(
          step_dict.get("tool_name")
          or step_dict.get("toolName")
          or step_dict.get("name")
          or ""
      ).strip()
      is_tool_event = (
          bool(tool_name)
          or "TOOL" in step_type
          or "SUBAGENT" in step_type
      )
      if is_tool_event:
        if step_id not in seen_tool_ids:
          seen_tool_ids.add(step_id)
          turn.tool_use_count += 1
        status = str(step_dict.get("status", "")).upper()
        if (
            "ERROR" in status or "FAILED" in status or step_dict.get("error")
        ) and step_id not in seen_tool_error_ids:
          seen_tool_error_ids.add(step_id)
          turn.tool_error_count += 1
      if (
          tool_name in _SUBAGENT_TOOL_NAMES or "SUBAGENT" in step_type
      ) and step_id not in seen_subagent_ids:
        seen_subagent_ids.add(step_id)
        turn.subagent_call_count += 1

  if valid_events == 0:
    raise ValueError(
        "Unable to locate any valid stream-json objects in Antigravity CLI "
        "stdout."
    )

  if not turn.response and fallback_planner_response:
    turn.response = fallback_planner_response

  if not has_result_usage and seen_step_usage:
    turn.input_tokens = sum(u[0] for u in seen_step_usage.values())
    turn.output_tokens = sum(u[1] for u in seen_step_usage.values())
    turn.cache_read_input_tokens = sum(u[2] for u in seen_step_usage.values())
    turn.total_tokens = sum(u[3] for u in seen_step_usage.values())

  return turn


def scenario_has_rubric(scenario_data: dict[str, Any]) -> bool:
  """Returns True if any turn defines a non-empty rubric block."""
  for turn in scenario_data.get("turns", []) or []:
    rubric = turn.get("rubric")
    if isinstance(rubric, dict):
      if str(rubric.get("prompt", "")).strip() or str(
          rubric.get("passing_criteria", "")
      ).strip():
        return True
  return False


def _default_subprocess_runner(
    cmd: Sequence[str],
    *,
    cwd: pathlib.Path,
    env: dict[str, str],
    timeout_seconds: int,
) -> subprocess.CompletedProcess[str]:
  """Executes a headless Antigravity CLI turn command with stdin=DEVNULL."""
  return subprocess.run(
      list(cmd),
      cwd=cwd,
      env=env,
      stdin=subprocess.DEVNULL,
      capture_output=True,
      text=True,
      timeout=timeout_seconds,
      check=False,
  )


def run_scenario(
    *,
    repo_root: pathlib.Path,
    skill_name: str,
    scenario_data: dict[str, Any],
    backend: str,
    model: str,
    cli_command: Sequence[str],
    timeout_seconds: int,
    grader_instance: agy_grader.GeminiRubricGrader | None,
    command_runner: Callable[..., subprocess.CompletedProcess[str]]
    | None = None,
    base_env: dict[str, str] | None = None,
) -> AntigravityScenarioEvalResult:
  """Runs a single scenario in an isolated Antigravity HOME and grades it."""
  scenario_id = str(scenario_data.get("scenario_id", "unnamed_scenario"))
  description = str(scenario_data.get("description", ""))
  eval_type = str(scenario_data.get("eval_type", "deterministic"))
  turns_list = list(scenario_data.get("turns", []) or [])
  turn_prompts = _extract_turn_prompts(scenario_data)

  if not turns_list or not any(prompt.strip() for prompt in turn_prompts):
    return AntigravityScenarioEvalResult(
        scenario_id=scenario_id,
        skill=skill_name,
        description=description,
        harness_mode=HARNESS_MODE,
        eval_type=eval_type,
        passed=False,
        outcome_verdict="error",
        judge_explanation="Scenario defines no executable turns.",
        assertion_passed=False,
        assertion_errors=["Scenario defines no executable turns."],
        agent_id=model,
    )

  skill_file = (scenario_data.get("system_prompt") or {}).get("skill_file")
  first_prompt = turn_prompts[0]
  if skill_file == f"skills/{skill_name}/SKILL.md" and first_prompt:
    short_command = f"/{skill_name}"
    native_command = f"/egm:{skill_name}"
    if first_prompt.split(maxsplit=1)[0] == short_command:
      turn_prompts[0] = native_command + first_prompt[len(short_command):]
    elif not first_prompt.startswith("/"):
      turn_prompts[0] = f"{native_command} {first_prompt}"
    turn_prompts[0] += (
        "\n\nThis session runs in Antigravity print mode without an interactive "
        "question UI. Present any choices in plain chat and wait for my reply "
        "when the workflow requires a decision."
    )

  _, rubric_text = build_outcome_rubric(scenario_data)
  runner_fn = command_runner or _default_subprocess_runner

  turn_responses: list[str] = []
  total_input_tokens = 0
  total_output_tokens = 0
  total_cached_tokens = 0
  total_tokens = 0
  total_tool_uses = 0
  total_tool_errors = 0
  total_subagent_calls = 0
  conversation_id = ""
  cli_error = ""

  start_time = time.monotonic()

  # The CLI can leave helpers writing to the isolated HOME after a turn
  # returns, so removing the directory is best-effort.
  with tempfile.TemporaryDirectory(
      prefix="egm_agy_eval_", ignore_cleanup_errors=True
  ) as tmp_dir:
    tmp_path = pathlib.Path(tmp_dir)
    home_dir = tmp_path / "home"
    workspace_dir = tmp_path / "workspace"
    stage_antigravity_home(
        repo_root, home_dir, workspace_dir, backend=backend
    )
    fixtures_root = repo_root.resolve() / "tools/antigravity_cli_eval/fixtures"
    scenario_fixture = (fixtures_root / skill_name / scenario_id).resolve()
    if scenario_fixture.parent.parent == fixtures_root:
      _copy_tree_filtered(scenario_fixture, workspace_dir, fixtures_root)
    assert_no_rubric_leaks(workspace_dir)
    env = build_isolated_env(
        home_dir=home_dir,
        backend=backend,
        base_env=base_env,
    )

    for turn_idx, prompt in enumerate(turn_prompts):
      cmd = [
          *cli_command,
          "--dangerously-skip-permissions",
          "--print-timeout",
          f"{max(1, timeout_seconds - 2)}s",
          "--output-format",
          "stream-json",
          "--add-dir",
          str(workspace_dir),
          "--model",
          model,
          f"--prompt={prompt}",
      ]
      if turn_idx > 0:
        if conversation_id:
          cmd.extend(["--resume", conversation_id])
        else:
          cmd.append("--continue")

      try:
        proc = runner_fn(
            cmd,
            cwd=workspace_dir,
            env=env,
            timeout_seconds=timeout_seconds,
        )
      except subprocess.TimeoutExpired:
        cli_error = (
            f"Turn {turn_idx + 1} timed out after {timeout_seconds}s."
        )
        break
      except OSError as exc:
        cli_error = (
            f"Turn {turn_idx + 1} failed to launch Antigravity CLI: {exc}"
        )
        break

      if proc.returncode != 0:
        stderr_snippet = (proc.stderr or proc.stdout or "").strip()[:300]
        cli_error = (
            f"Turn {turn_idx + 1} exited with code {proc.returncode}: "
            f"{stderr_snippet}"
        )
        break

      try:
        parsed_turn = parse_stream_json_output(proc.stdout)
      except ValueError as exc:
        cli_error = f"Turn {turn_idx + 1} stream-json parse error: {exc}"
        break

      if parsed_turn.error_message:
        cli_error = f"Turn {turn_idx + 1} error: {parsed_turn.error_message}"
        break

      turn_responses.append(parsed_turn.response)
      if parsed_turn.conversation_id:
        conversation_id = parsed_turn.conversation_id

      total_input_tokens += parsed_turn.input_tokens
      total_output_tokens += parsed_turn.output_tokens
      total_cached_tokens += parsed_turn.cache_read_input_tokens
      total_tokens += parsed_turn.total_tokens
      total_tool_uses += parsed_turn.tool_use_count
      total_tool_errors += parsed_turn.tool_error_count
      total_subagent_calls += parsed_turn.subagent_call_count

  duration_ms = int((time.monotonic() - start_time) * 1000)
  assertion_passed, assertion_errors = _evaluate_turn_assertions(
      turns_list, turn_responses
  )

  if cli_error:
    outcome_verdict = "error"
    judge_explanation = cli_error
  elif scenario_has_rubric(scenario_data):
    if grader_instance is None:
      outcome_verdict = "error"
      judge_explanation = "Rubric scenario requires a configured grader."
    else:
      transcript = list(zip(turn_prompts, turn_responses))
      grade_res = grader_instance.grade(rubric_text, transcript)
      outcome_verdict = grade_res.verdict
      judge_explanation = grade_res.explanation
      total_input_tokens += grade_res.input_tokens
      total_output_tokens += grade_res.output_tokens
      total_tokens += grade_res.total_tokens
  else:
    if assertion_passed:
      outcome_verdict = "satisfied"
      judge_explanation = "Deterministic assertions passed (no rubric)."
    else:
      outcome_verdict = "unsatisfied"
      judge_explanation = "Deterministic assertions failed (no rubric)."

  if not assertion_passed and assertion_errors:
    error_summary = "; ".join(assertion_errors)
    if judge_explanation:
      judge_explanation = (
          f"{judge_explanation} | Assertion errors: {error_summary}"
      )
    else:
      judge_explanation = f"Assertion errors: {error_summary}"

  overall_passed = assertion_passed and (outcome_verdict == "satisfied")

  return AntigravityScenarioEvalResult(
      scenario_id=scenario_id,
      skill=skill_name,
      description=description,
      harness_mode=HARNESS_MODE,
      eval_type=eval_type,
      passed=overall_passed,
      outcome_verdict=outcome_verdict,
      judge_explanation=judge_explanation,
      assertion_passed=assertion_passed,
      assertion_errors=assertion_errors,
      input_tokens=total_input_tokens,
      output_tokens=total_output_tokens,
      cache_read_input_tokens=total_cached_tokens,
      total_tokens=total_tokens,
      duration_ms=duration_ms,
      tool_use_count=total_tool_uses,
      tool_error_count=total_tool_errors,
      session_id=conversation_id,
      agent_id=model,
      final_response=turn_responses[-1] if turn_responses else "",
      subagent_call_count=total_subagent_calls,
  )


def run_eval_suite(
    *,
    repo_root: pathlib.Path,
    backend: str = DEFAULT_BACKEND,
    judge_backend: str = DEFAULT_JUDGE_BACKEND,
    project_id: str = agy_grader.DEFAULT_PROJECT_ID,
    location: str = agy_grader.DEFAULT_LOCATION,
    model: str = DEFAULT_MODEL,
    judge_model: str = DEFAULT_JUDGE_MODEL,
    agy_bin: str | None = None,
    max_parallel: int = DEFAULT_MAX_PARALLEL,
    timeout_seconds: int = DEFAULT_TURN_TIMEOUT_SECONDS,
    target_skill: str | None = None,
    target_scenario: str | None = None,
    smoke: bool = False,
    shard_index: int = 0,
    shard_count: int = 1,
    egm_version: str | None = None,
    dry_run: bool = False,
    stop_on_startup_failure: bool = False,
    grader_instance: agy_grader.GeminiRubricGrader | None = None,
    command_runner: Callable[..., subprocess.CompletedProcess[str]]
    | None = None,
    base_env: dict[str, str] | None = None,
    on_progress: Callable[[EvalRunReport, int], None] | None = None,
) -> EvalRunReport:
  """Executes matching scenario suites and returns an EvalRunReport."""
  if backend not in SUPPORTED_BACKENDS:
    supported = ", ".join(sorted(SUPPORTED_BACKENDS))
    raise ValueError(
        f"Unsupported backend {backend!r}; expected one of: {supported}."
    )
  effective_judge_backend = resolve_judge_backend(backend, judge_backend)
  if max_parallel < 1:
    raise ValueError("max_parallel must be >= 1.")
  if timeout_seconds < 1:
    raise ValueError("timeout_seconds must be >= 1.")
  if not 0 <= shard_index < shard_count:
    raise ValueError("Shard index must be between zero and shard count minus one.")

  resolved_root = repo_root.resolve()
  resolved_version = egm_version or detect_egm_version(resolved_root)

  scenario_suites = load_scenarios(resolved_root, target_skill=target_skill)
  if not scenario_suites:
    raise FileNotFoundError(
        "No matching test_scenarios.yaml suites under "
        f"{resolved_root / 'skills'}"
    )
  filtered_suites = _filter_suites(scenario_suites, target_scenario)

  with tempfile.TemporaryDirectory(prefix="egm_agy_stage_check_") as tmp:
    tmp_path = pathlib.Path(tmp)
    staged_home = tmp_path / "home"
    staged_ws = tmp_path / "workspace"
    staged_paths = stage_antigravity_home(
        resolved_root, staged_home, staged_ws, backend=backend
    )
    staged_bytes = sum(
        (staged_home / rel).stat().st_size for rel in staged_paths
    )

  timestamp_utc = datetime.datetime.now(datetime.timezone.utc).strftime(
      "%Y-%m-%dT%H:%M:%SZ"
  )

  work_items: list[tuple[str, dict[str, Any]]] = []
  for _, skill_name, scenarios in filtered_suites:
    for sc in scenarios[:1] if smoke else scenarios:
      work_items.append((skill_name, sc))
  work_items = work_items[shard_index::shard_count]

  report = EvalRunReport(
      egm_version=resolved_version,
      backend=backend,
      model=model,
      effort=judge_model,
      project_id=project_id if effective_judge_backend == "vertex" else "",
      workspace_id=location if effective_judge_backend == "vertex" else "",
      max_iterations=1,
      dry_run=dry_run,
      timestamp_utc=timestamp_utc,
      bundle_bytes=staged_bytes,
      bundle_file_count=len(staged_paths),
  )

  if dry_run:
    for skill_name, sc in work_items:
      build_outcome_rubric(sc)
      report.results.append(
          AntigravityScenarioEvalResult(
              scenario_id=str(sc.get("scenario_id", "unnamed_scenario")),
              skill=skill_name,
              description=str(sc.get("description", "")),
              harness_mode=HARNESS_MODE,
              eval_type=str(sc.get("eval_type", "deterministic")),
              passed=True,
              outcome_verdict="dry_run",
              judge_explanation=(
                  "Dry run: validated staged plugin, agents, and rubric."
              ),
              assertion_passed=True,
          )
      )
    return report

  if effective_judge_backend == "vertex" and not project_id.strip():
    raise ValueError(
        "project_id is required when judge backend resolves to 'vertex'."
    )

  cli_command = resolve_agy_command(agy_bin)
  active_grader = grader_instance or agy_grader.GeminiRubricGrader(
      backend=effective_judge_backend,
      model=judge_model,
      project_id=project_id,
      location=location,
  )

  ordered_results: list[AntigravityScenarioEvalResult | None] = [None] * len(
      work_items
  )
  worker_count = min(max_parallel, max(1, len(work_items)))

  def _record(idx: int, result: AntigravityScenarioEvalResult) -> None:
    ordered_results[idx] = result
    report.results = [res for res in ordered_results if res is not None]
    if on_progress is not None:
      on_progress(report, len(work_items))

  if on_progress is not None:
    on_progress(report, len(work_items))

  def _execute(
      idx: int, skill_name: str, sc: dict[str, Any]
  ) -> tuple[int, AntigravityScenarioEvalResult]:
    result = run_scenario(
        repo_root=resolved_root,
        skill_name=skill_name,
        scenario_data=sc,
        backend=backend,
        model=model,
        cli_command=cli_command,
        timeout_seconds=timeout_seconds,
        grader_instance=active_grader,
        command_runner=command_runner,
        base_env=base_env,
    )
    return idx, result

  def _no_cli_response(result: AntigravityScenarioEvalResult) -> bool:
    return result.outcome_verdict == "error" and not result.final_response

  def _is_transient(result: AntigravityScenarioEvalResult) -> bool:
    return _no_cli_response(result) and any(
        marker in result.judge_explanation
        for marker in (
            "Turn 1 timed out", "print timeout", "Error 503", "Error 429",
        )
    )

  with futures.ThreadPoolExecutor(max_workers=worker_count) as pool:

    def _run_batch(indices: Sequence[int]) -> None:
      pending = [
          pool.submit(_execute, idx, *work_items[idx]) for idx in indices
      ]
      for fut in futures.as_completed(pending):
        idx, result = fut.result()
        _record(idx, result)

    def _retry_batch(indices: list[int]) -> None:
      if indices:
        print(
            f"Retrying {len(indices)} Antigravity scenario(s) after a transient "
            "provider error.",
            file=sys.stderr,
            flush=True,
        )
        time.sleep(random.uniform(10, 20))
        _run_batch(indices)

    if stop_on_startup_failure:
      startup = range(min(worker_count, len(work_items)))
      _run_batch(startup)
      retried: list[int] = []
      if all(map(_no_cli_response, report.results)):
        retried = [idx for idx in startup if _is_transient(report.results[idx])]
        _retry_batch(retried)
      if report.results and all(map(_no_cli_response, report.results)):
        raise RuntimeError(
            f"Antigravity produced no response in the first "
            f"{len(report.results)} scenarios for {backend}/{model}. "
            "See the scenario report for individual errors."
        )
      _run_batch(range(worker_count, len(work_items)))
      _retry_batch([
          idx for idx, result in enumerate(report.results)
          if idx not in retried and _is_transient(result)
      ])
    else:
      _run_batch(range(len(work_items)))

  return report


def render_antigravity_markdown_summary(report: EvalRunReport) -> str:
  """Renders the shared Markdown summary with Antigravity CLI headers."""
  summary = render_markdown_summary(report)
  summary = summary.replace(
      "# Managed Agents Evaluation Summary",
      "# Antigravity CLI Evaluation Summary",
      1,
  )
  summary = summary.replace("(effort:", "(judge:", 1)
  total_subagents = sum(
      int(getattr(r, "subagent_call_count", 0) or 0) for r in report.results
  )
  summary = summary.replace(
      "- **Max Iterations:**",
      f"- **Subagent Calls:** `{total_subagents}`\n- **Max Iterations:**",
      1,
  )
  return summary


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
  """Parses command-line flags for the Antigravity CLI evaluation runner."""
  parser = argparse.ArgumentParser(
      description="Run EGM headless Antigravity CLI behavioral evaluations."
  )
  parser.add_argument(
      "--repo-root",
      default=".",
      help="Path to EGM plugin repository root containing skills/ and agents/.",
  )
  parser.add_argument(
      "--skill",
      default=None,
      help="Filter to a single skill directory name (for example egm-lite).",
  )
  parser.add_argument(
      "--scenario",
      default=None,
      help="Filter to a single scenario_id.",
  )
  parser.add_argument(
      "--smoke", action="store_true", help="Run one scenario per matching skill."
  )
  parser.add_argument("--shard-index", type=int, default=0)
  parser.add_argument("--shard-count", type=int, default=1)
  parser.add_argument(
      "--stop-on-startup-failure",
      action="store_true",
      help="Stop if the first batch has only CLI errors and retry transient failures.",
  )
  parser.add_argument(
      "--backend",
      choices=sorted(SUPPORTED_BACKENDS),
      default=DEFAULT_BACKEND,
      help="Antigravity CLI auth backend ('gemini-api' or 'adc').",
  )
  parser.add_argument(
      "--judge-backend",
      choices=sorted(SUPPORTED_JUDGE_BACKENDS),
      default=DEFAULT_JUDGE_BACKEND,
      help="Rubric grader backend ('auto', 'gemini-api', or 'vertex').",
  )
  parser.add_argument(
      "--project-id",
      default=os.environ.get(
          "GOOGLE_CLOUD_PROJECT",
          os.environ.get("GCP_PROJECT_ID", agy_grader.DEFAULT_PROJECT_ID),
      ),
      help="GCP project ID when judge backend uses Vertex AI.",
  )
  parser.add_argument(
      "--location",
      default=os.environ.get(
          "GOOGLE_CLOUD_LOCATION", agy_grader.DEFAULT_LOCATION
      ),
      help="Vertex AI location when judge backend uses Vertex AI.",
  )
  parser.add_argument(
      "--model",
      default=DEFAULT_MODEL,
      help="Gemini model ID for the evaluated Antigravity CLI agent.",
  )
  parser.add_argument(
      "--judge-model",
      default=DEFAULT_JUDGE_MODEL,
      help="Gemini model ID for the rubric judge.",
  )
  parser.add_argument(
      "--agy-bin",
      default=None,
      help=(
          "Override Antigravity CLI executable (defaults to `agy` or "
          "`antigravity` on PATH)."
      ),
  )
  parser.add_argument(
      "--max-parallel",
      type=int,
      default=DEFAULT_MAX_PARALLEL,
      help="Maximum concurrent scenarios to run in parallel.",
  )
  parser.add_argument(
      "--timeout-seconds",
      type=int,
      default=DEFAULT_TURN_TIMEOUT_SECONDS,
      help="Per-turn CLI timeout in seconds.",
  )
  parser.add_argument(
      "--egm-version",
      default=None,
      help="Override detected EGM plugin version.",
  )
  parser.add_argument(
      "--output-dir",
      default="eval_results",
      help="Directory for report.json and summary.md outputs.",
  )
  parser.add_argument(
      "--markdown-summary",
      default=None,
      help=(
          "Optional path to write Markdown summary (defaults to "
          "output_dir/summary.md)."
      ),
  )
  parser.add_argument(
      "--dry-run",
      action="store_true",
      help=(
          "Stage plugin into isolated HOME, verify rubric exclusion and "
          "layout, and write reports without calling Antigravity CLI or APIs."
      ),
  )
  return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
  args = _parse_args(argv)
  output_dir = pathlib.Path(args.output_dir)
  summary_path = (
      pathlib.Path(args.markdown_summary)
      if args.markdown_summary
      else output_dir / "summary.md"
  )

  def _write_report(report: EvalRunReport, total: int) -> str:
    completed = len(report.results)
    markdown = render_antigravity_markdown_summary(report)
    if completed < total:
      markdown = (
          f"> Partial evaluation: {completed}/{total} scenarios completed.\n\n"
          + markdown
      )
    payload = dataclasses.asdict(report)
    payload["expected_scenario_count"] = total
    for path, content in (
        (output_dir / "report.json", json.dumps(payload, indent=2) + "\n"),
        (summary_path, markdown),
    ):
      path.parent.mkdir(parents=True, exist_ok=True)
      temporary_path = path.with_suffix(path.suffix + ".tmp")
      temporary_path.write_text(content, encoding="utf-8")
      temporary_path.replace(path)
    return markdown

  try:
    report = run_eval_suite(
        repo_root=pathlib.Path(args.repo_root),
        backend=args.backend,
        judge_backend=args.judge_backend,
        project_id=args.project_id,
        location=args.location,
        model=args.model,
        judge_model=args.judge_model,
        agy_bin=args.agy_bin,
        max_parallel=args.max_parallel,
        timeout_seconds=args.timeout_seconds,
        target_skill=args.skill,
        target_scenario=args.scenario,
        smoke=args.smoke,
        shard_index=args.shard_index,
        shard_count=args.shard_count,
        egm_version=args.egm_version,
        dry_run=args.dry_run,
        stop_on_startup_failure=args.stop_on_startup_failure,
        on_progress=_write_report,
    )
  except (ValueError, FileNotFoundError, RuntimeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 2

  print(_write_report(report, len(report.results)))
  all_passed = bool(report.results) and all(r.passed for r in report.results)
  return 0 if all_passed or (args.shard_count > 1 and not report.results) else 1


if __name__ == "__main__":
  sys.exit(main())
