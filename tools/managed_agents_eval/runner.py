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

"""Managed Agents evaluation runner for EGM behavioral scenario suites.

Packages an EGM plugin repository into a rubric-free tarball, runs
`test_scenarios.yaml` suites against Google Cloud Managed Agents (`gcp`) in
`multiagent` and/or `single-agent` harness modes, grades outcomes plus
deterministic regex assertions, uploads raw reports directly from memory to
private GCS when configured, and writes sanitized Markdown summaries.
"""

from __future__ import annotations

import argparse
from concurrent import futures
import dataclasses
import datetime
import gzip
import http.client
import importlib
import io
import json
import os
import pathlib
import re
import sys
import tarfile
import threading
import time
from typing import Any, Callable
import urllib.error
import urllib.parse
import urllib.request
import uuid

import yaml

try:
  from tools.managed_agents_eval import client as ma_client
except ImportError:
  ma_client = importlib.import_module(
      f"{__package__}.client" if __package__ else "client"
  )

try:
  from scripts import pack_plugin
except ImportError:
  _repo_parent = str(pathlib.Path(__file__).resolve().parents[2])
  if _repo_parent not in sys.path:
    sys.path.insert(0, _repo_parent)
  from scripts import pack_plugin


# Single-shot outcome grading without retry coaching ensures regressions surface
# on the first agent attempt instead of being masked by multi-turn grader hints.
DEFAULT_MAX_ITERATIONS = 1

# Default Claude model ID supported by Google Cloud Managed Agents.
DEFAULT_MODEL = "claude-sonnet-4-6"

# Default thinking effort level matching standard interactive EGM usage.
DEFAULT_EFFORT = "high"

# Default sequential concurrency; CI overrides with --max-parallel=6.
DEFAULT_MAX_PARALLEL = 1

# GCS JSON API upload endpoint and retry policy.
_GCS_UPLOAD_URL_TEMPLATE = (
    "https://storage.googleapis.com/upload/storage/v1/b/{bucket}/o"
    "?uploadType=media&name={object_name}&ifGenerationMatch=0"
)
_GCS_UPLOAD_TIMEOUT_SECONDS = 60
_MAX_GCS_UPLOAD_RETRIES = 3
_RETRYABLE_GCS_STATUS_CODES = frozenset({429, 500, 502, 503, 504})

# Directories excluded from plugin bundles to prevent leakage or bloat.
EXCLUDED_DIR_NAMES = frozenset({
    ".git",
    "__pycache__",
    "eval_results",
    ".pytest_cache",
})

# Evaluation rubric, test, and OS metadata files excluded so sandboxed agents
# cannot read grading criteria or regex patterns at runtime.
EXCLUDED_FILE_NAMES = frozenset({
    "test_scenarios.yaml",
    "TEST.md",
    ".DS_Store",
})

_BUNDLE_MOUNT_PATH = "/mnt/session/uploads/egm_plugin.tar.gz"
_RUN_ID_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
_GCS_BUCKET_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,220}[a-z0-9]$")
_ALLOWED_OUTCOME_VERDICTS = frozenset({
    "satisfied",
    "unsatisfied",
    "needs_revision",
    "max_iterations_reached",
    "dry_run",
    "error",
    "missing",
})


@dataclasses.dataclass
class Assertion:
  """Deterministic assertion matching test_scenarios.yaml schema."""

  type: str
  pattern: str
  message: str = ""


@dataclasses.dataclass
class ScenarioEvalResult:
  """Evaluation outcome for a single scenario and harness mode."""

  scenario_id: str
  skill: str
  description: str
  harness_mode: str
  eval_type: str
  passed: bool
  outcome_verdict: str
  judge_explanation: str
  assertion_passed: bool
  assertion_errors: list[str] = dataclasses.field(default_factory=list)
  input_tokens: int = 0
  output_tokens: int = 0
  cache_read_input_tokens: int = 0
  cache_creation_input_tokens: int = 0
  total_tokens: int = 0
  duration_ms: int = 0
  tool_use_count: int = 0
  tool_error_count: int = 0
  session_id: str = ""
  agent_id: str = ""
  final_response: str = ""
  trajectory_events: list[dict[str, Any]] = dataclasses.field(
      default_factory=list
  )


@dataclasses.dataclass
class EvalRunReport:
  """Full evaluation report across scenarios and harness modes."""

  egm_version: str
  model: str
  effort: str
  project_id: str
  workspace_id: str
  max_iterations: int
  dry_run: bool
  timestamp_utc: str
  bundle_bytes: int
  bundle_file_count: int
  results: list[ScenarioEvalResult] = dataclasses.field(default_factory=list)
  run_id: str = ""


def detect_egm_version(repo_root: pathlib.Path) -> str:
  """Reads plugin version from standard manifest paths, defaulting to 0.0.0-dev."""
  candidates = (
      repo_root / ".claude-plugin" / "plugin.json",
      repo_root / ".plugin" / "plugin.json",
      repo_root / "plugin.json",
  )
  for manifest in candidates:
    if not manifest.is_file():
      continue
    try:
      data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
      continue
    if isinstance(data, dict):
      version = str(data.get("version", "")).strip()
      if version:
        return version
  return "0.0.0-dev"


def _is_excluded_rel_path(rel_path: pathlib.PurePosixPath) -> bool:
  """Returns True when a bundle candidate path must be excluded."""
  if any(part in EXCLUDED_DIR_NAMES for part in rel_path.parts):
    return True
  if rel_path.name in EXCLUDED_FILE_NAMES:
    return True
  if rel_path.name.endswith(".pyc"):
    return True
  return False


def build_clean_plugin_bundle(
    repo_root: pathlib.Path,
) -> tuple[bytes, list[str]]:
  """Packs plugin assets into deterministic gzipped tar bytes without rubrics.

  Reuses `scripts.pack_plugin` (`SHARED + HOST["claude"]`) for runtime file
  selection while rejecting symlinks, path escapes, and rubric/test files.

  Args:
    repo_root: Root directory of the EGM plugin repository.

  Returns:
    Tuple of (gzip_tar_bytes, sorted_included_relative_paths).
  """
  resolved_root = repo_root.resolve()
  candidates_by_rel: dict[str, pathlib.Path] = {}

  for pattern in pack_plugin.SHARED + pack_plugin.HOST["claude"]:
    for match_path in resolved_root.glob(pattern):
      if not match_path.is_file():
        continue
      rel = pathlib.PurePosixPath(
          match_path.relative_to(resolved_root).as_posix()
      )
      if any(
          (resolved_root / pathlib.Path(*rel.parts[:i])).is_symlink()
          for i in range(1, len(rel.parts) + 1)
      ):
        continue
      resolved_match = match_path.resolve()
      if not resolved_match.is_relative_to(resolved_root):
        continue
      if _is_excluded_rel_path(rel):
        continue
      candidates_by_rel.setdefault(rel.as_posix(), resolved_match)

  candidates = sorted(candidates_by_rel.items(), key=lambda item: item[0])
  included_paths = [rel for rel, _ in candidates]

  buf = io.BytesIO()
  with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
    with tarfile.open(fileobj=gz, mode="w") as tar:
      for rel_str, abs_path in candidates:
        data = abs_path.read_bytes()
        info = tarfile.TarInfo(name=rel_str)
        info.size = len(data)
        info.mtime = 0
        info.mode = 0o644
        info.uid = 0
        info.gid = 0
        info.uname = ""
        info.gname = ""
        tar.addfile(info, io.BytesIO(data))

  return buf.getvalue(), included_paths


def evaluate_assertions(
    response: str, assertions: list[Assertion]
) -> tuple[bool, list[str]]:
  """Evaluates deterministic assertions against a model response."""
  errors: list[str] = []
  for assertion in assertions:
    if assertion.type == "required_pattern":
      if not re.search(assertion.pattern, response):
        errors.append(
            assertion.message
            or f"Required pattern '{assertion.pattern}' did not match."
        )
    elif assertion.type == "forbidden_pattern":
      if re.search(assertion.pattern, response):
        errors.append(
            assertion.message
            or f"Forbidden pattern '{assertion.pattern}' matched."
        )
    elif assertion.type == "contains":
      if assertion.pattern not in response:
        errors.append(
            assertion.message
            or f"Required substring '{assertion.pattern}' not found."
        )
    elif assertion.type == "not_contains":
      if assertion.pattern in response:
        errors.append(
            assertion.message
            or f"Forbidden substring '{assertion.pattern}' found."
        )
    else:
      errors.append(f"Unknown assertion type: {assertion.type}")
  return len(errors) == 0, errors


def _resolve_repo_relative_file(
    repo_root: pathlib.Path, rel_path: str
) -> pathlib.Path:
  """Resolves skill/rule paths safely inside repo_root without traversal."""
  resolved_root = repo_root.resolve()
  posix_rel = pathlib.PurePosixPath(rel_path)
  if posix_rel.is_absolute() or pathlib.Path(rel_path).is_absolute():
    raise ValueError(f"Configured prompt path must be relative: {rel_path}")

  candidates: list[pathlib.Path] = [resolved_root / rel_path]
  prefix = "plugins/egm/"
  if rel_path.startswith(prefix):
    candidates.append(resolved_root / rel_path[len(prefix) :])

  for candidate in candidates:
    if candidate.is_symlink():
      raise ValueError(
          f"Configured prompt path cannot be a symlink: {rel_path}"
      )
    resolved_candidate = candidate.resolve()
    if not resolved_candidate.is_relative_to(resolved_root):
      raise ValueError(f"Prompt path escapes repo_root: {rel_path}")
    if resolved_candidate.is_file():
      return resolved_candidate

  raise FileNotFoundError(
      f"Configured prompt file not found: {resolved_root / rel_path}"
  )


def assemble_system_prompt(
    repo_root: pathlib.Path, prompt_config: dict[str, Any]
) -> str:
  """Assembles system prompt from relative skill_file and rules entries."""
  parts: list[str] = []
  skill_file = prompt_config.get("skill_file")
  if skill_file:
    parts.append(
        _resolve_repo_relative_file(repo_root, str(skill_file)).read_text(
            encoding="utf-8"
        )
    )
  for rule_file in prompt_config.get("rules", []) or []:
    parts.append(
        _resolve_repo_relative_file(repo_root, str(rule_file)).read_text(
            encoding="utf-8"
        )
    )
  return "\n\n".join(parts)


def load_scenarios(
    repo_root: pathlib.Path, target_skill: str | None = None
) -> list[tuple[pathlib.Path, dict[str, Any]]]:
  """Loads all test_scenarios.yaml suites under repo_root/skills."""
  skills_dir = repo_root / "skills"
  results: list[tuple[pathlib.Path, dict[str, Any]]] = []
  if not skills_dir.is_dir():
    return results

  for skill_dir in sorted(skills_dir.iterdir()):
    if not skill_dir.is_dir():
      continue
    if target_skill and skill_dir.name != target_skill:
      continue
    scenario_file = skill_dir / "test_scenarios.yaml"
    if scenario_file.is_file():
      data = yaml.safe_load(scenario_file.read_text(encoding="utf-8"))
      if isinstance(data, dict):
        results.append((scenario_file, data))
  return results


def _turn_assertions(turn: dict[str, Any]) -> list[Assertion]:
  """Parses deterministic Assertion objects for a single turn."""
  return [
      Assertion(
          type=str(raw.get("type", "")),
          pattern=str(raw.get("pattern", "")),
          message=str(raw.get("message", "")),
      )
      for raw in turn.get("assertions", []) or []
  ]


def _evaluate_turn_assertions(
    turns: list[dict[str, Any]],
    turn_responses: list[str],
) -> tuple[bool, list[str]]:
  """Evaluates each turn's deterministic assertions against its own response."""
  errors: list[str] = []
  for idx, turn in enumerate(turns):
    assertions = _turn_assertions(turn)
    if not assertions:
      continue
    if idx >= len(turn_responses):
      errors.append(
          f"Turn {idx + 1}: no response received for turn assertions."
      )
      continue
    passed, turn_errors = evaluate_assertions(turn_responses[idx], assertions)
    if not passed:
      if len(turns) > 1:
        errors.extend(f"Turn {idx + 1}: {err}" for err in turn_errors)
      else:
        errors.extend(turn_errors)
  return len(errors) == 0, errors


def build_outcome_rubric(scenario_data: dict[str, Any]) -> tuple[str, str]:
  """Synthesizes Managed Agents outcome description and rubric text."""
  scenario_id = str(scenario_data.get("scenario_id", "unnamed_scenario"))
  description = str(
      scenario_data.get("description", "")
      or f"Complete scenario {scenario_id} cleanly."
  )
  rubric_lines: list[str] = [f"Scenario: {scenario_id}", f"Goal: {description}"]

  for idx, turn in enumerate(scenario_data.get("turns", []) or [], start=1):
    rubric = turn.get("rubric")
    if isinstance(rubric, dict):
      prompt_text = str(rubric.get("prompt", "")).strip()
      criteria_text = str(rubric.get("passing_criteria", "")).strip()
      if prompt_text:
        rubric_lines.append(f"Turn {idx} evaluation focus:\n{prompt_text}")
      if criteria_text:
        rubric_lines.append(f"Turn {idx} passing criteria: {criteria_text}")

    assertions = turn.get("assertions", []) or []
    if assertions:
      rubric_lines.append(f"Turn {idx} deterministic requirements:")
      for raw in assertions:
        a_type = str(raw.get("type", ""))
        pattern = str(raw.get("pattern", ""))
        msg = str(raw.get("message", "")).strip()
        detail = f" ({msg})" if msg else ""
        rubric_lines.append(f"- {a_type}: `{pattern}`{detail}")

  return description, "\n\n".join(rubric_lines)


def _extract_turn_prompts(scenario_data: dict[str, Any]) -> list[str]:
  """Extracts ordered user prompts for sequential turn execution."""
  turns = scenario_data.get("turns", []) or []
  return [str(t.get("user_input", "")).strip() for t in turns]


def _validate_scenario(
    resolved_root: pathlib.Path, sc: dict[str, Any]
) -> tuple[str, str, str, str, list[dict[str, Any]], list[str], str, str]:
  """Validates prompt files, turns, and regex assertions before execution."""
  scenario_id = str(sc.get("scenario_id", "unnamed_scenario"))
  description = str(sc.get("description", ""))
  eval_type = str(sc.get("eval_type", "deterministic"))
  base_system = assemble_system_prompt(
      resolved_root, sc.get("system_prompt", {}) or {}
  )
  turns_list = list(sc.get("turns", []) or [])
  if not turns_list:
    raise ValueError(f"Scenario {scenario_id!r} defines no turns.")
  turn_prompts: list[str] = []
  for turn_idx, turn in enumerate(turns_list, start=1):
    if not isinstance(turn, dict):
      raise ValueError(
          f"Scenario {scenario_id!r} turn {turn_idx} must be a mapping."
      )
    raw_input = turn.get("user_input")
    user_input = "" if raw_input is None else str(raw_input).strip()
    if not user_input:
      raise ValueError(
          f"Scenario {scenario_id!r} turn {turn_idx} has empty user_input."
      )
    turn_prompts.append(user_input)
    for assertion in _turn_assertions(turn):
      if assertion.type in ("required_pattern", "forbidden_pattern"):
        try:
          re.compile(assertion.pattern)
        except re.error as exc:
          raise ValueError(
              f"Scenario {scenario_id!r} turn {turn_idx} has invalid regex "
              f"{assertion.pattern!r}: {exc}"
          ) from exc
  outcome_desc, rubric_text = build_outcome_rubric(sc)
  return (
      scenario_id,
      description,
      eval_type,
      base_system,
      turns_list,
      turn_prompts,
      outcome_desc,
      rubric_text,
  )


def _build_agent_system_prompt(
    base_system_prompt: str, harness_mode: str, has_bundle: bool
) -> str:
  """Formats runtime instructions around the assembled skill/rule prompt."""
  sections: list[str] = []
  if base_system_prompt:
    sections.append(base_system_prompt)
  runtime_notes = [
      f"Harness mode: {harness_mode}.",
  ]
  if has_bundle:
    runtime_notes.append(
        "The clean EGM plugin repository bundle is mounted at "
        f"`{_BUNDLE_MOUNT_PATH}` if you need to inspect reference files."
    )
  sections.append("\n".join(runtime_notes))
  return "\n\n".join(sections)


def _expand_harness_modes(harness_mode: str) -> list[str]:
  """Expands CLI harness mode selector into ordered execution modes."""
  if harness_mode == "both":
    return ["multiagent", "single-agent"]
  return [harness_mode]


def _default_run_id(now_utc: datetime.datetime | None = None) -> str:
  """Generates a compact, path-safe run identifier."""
  ts = (now_utc or datetime.datetime.now(datetime.timezone.utc)).strftime(
      "%Y%m%dT%H%M%SZ"
  )
  return f"{ts}-{uuid.uuid4().hex[:8]}"


def _validate_run_id(run_id: str) -> str:
  """Validates that run_id contains only safe path characters."""
  cleaned = run_id.strip()
  if not cleaned or cleaned in (".", "..") or ".." in cleaned:
    raise ValueError(f"Invalid run_id: {run_id!r}")
  if not _RUN_ID_RE.match(cleaned):
    raise ValueError(
        f"Invalid run_id {run_id!r}: must match {_RUN_ID_RE.pattern}."
    )
  return cleaned


def _sanitize_run_id_for_markdown(run_id: str) -> str:
  """Sanitizes run_id for safe Markdown output."""
  cleaned = run_id.strip()
  if not cleaned:
    return ""
  if _RUN_ID_RE.match(cleaned) and ".." not in cleaned:
    return cleaned
  return re.sub(r"[^A-Za-z0-9_.-]", "-", cleaned)


def _normalize_outcome_verdict(verdict: str) -> str:
  """Maps outcome_verdict to a strict allowlist for public summaries."""
  cleaned = str(verdict or "").strip().lower()
  if cleaned in _ALLOWED_OUTCOME_VERDICTS:
    return cleaned
  return "unknown"


def _validate_gcs_bucket(bucket: str) -> str:
  """Validates a GCS bucket name (stripping an optional gs:// prefix)."""
  cleaned = bucket.strip()
  if cleaned.startswith("gs://"):
    cleaned = cleaned[len("gs://") :]
  if not _GCS_BUCKET_RE.match(cleaned) or ".." in cleaned:
    raise ValueError(
        f"Invalid GCS bucket name {bucket!r}: must match "
        f"{_GCS_BUCKET_RE.pattern}."
    )
  return cleaned


def _env_truthy(name: str) -> bool:
  """Returns True when an environment flag is explicitly enabled."""
  return os.environ.get(name, "").strip().lower() in ("1", "true", "yes")


def _validate_gcs_upload_url(upload_url: str) -> str:
  """Ensures GCS upload URLs target storage.googleapis.com or test loopback."""
  parsed = urllib.parse.urlsplit(upload_url)
  if parsed.username is not None or parsed.password is not None:
    raise ValueError(
        "GCS upload URL must not contain embedded credentials."
    )
  if (
      parsed.scheme == "https"
      and parsed.hostname == "storage.googleapis.com"
  ):
    return upload_url
  if (
      parsed.scheme == "http"
      and parsed.hostname in ("127.0.0.1", "localhost", "::1")
  ):
    return upload_url
  raise ValueError(
      f"Disallowed GCS upload URL {upload_url!r}: only "
      "https://storage.googleapis.com (or http:// loopback for tests) is "
      "permitted."
  )


def upload_report_to_gcs(
    report_bytes: bytes,
    bucket: str,
    run_id: str,
    *,
    token_provider: Callable[[], str] = ma_client.resolve_gcloud_access_token,
    gcs_upload_url_template: str = _GCS_UPLOAD_URL_TEMPLATE,
    timeout_seconds: int = _GCS_UPLOAD_TIMEOUT_SECONDS,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> str:
  """Uploads report.json bytes directly to private GCS via JSON API."""
  validated_bucket = _validate_gcs_bucket(bucket)
  validated_run_id = _validate_run_id(run_id)
  object_rel = f"managed-agents-eval/{validated_run_id}/report.json"
  quoted_object = urllib.parse.quote(object_rel, safe="")
  upload_url = _validate_gcs_upload_url(
      gcs_upload_url_template.format(
          bucket=urllib.parse.quote(validated_bucket, safe=""),
          object_name=quoted_object,
      )
  )
  gcs_uri = f"gs://{validated_bucket}/{object_rel}"

  for attempt in range(_MAX_GCS_UPLOAD_RETRIES + 1):
    token = token_provider().strip()
    if not token:
      raise RuntimeError("GCS token provider returned an empty secret.")
    req = urllib.request.Request(
        url=upload_url,
        data=report_bytes,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
      with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
        _ = resp.read()
      return gcs_uri
    except urllib.error.HTTPError as exc:
      err_body = exc.read().decode("utf-8", errors="replace")
      if (
          exc.code in _RETRYABLE_GCS_STATUS_CODES
          and attempt < _MAX_GCS_UPLOAD_RETRIES
      ):
        sleep_fn(float(1 << attempt))
        continue
      detail = ma_client._sanitize_error_text(
          f"{exc.reason} {err_body}", limit=200
      )
      raise RuntimeError(
          f"Failed to upload report to {gcs_uri} (HTTP {exc.code}): {detail}"
      ) from exc
    except (
        urllib.error.URLError,
        http.client.HTTPException,
        TimeoutError,
        OSError,
    ) as exc:
      if attempt < _MAX_GCS_UPLOAD_RETRIES:
        sleep_fn(float(1 << attempt))
        continue
      detail = ma_client._sanitize_error_text(str(exc), limit=200)
      raise RuntimeError(
          f"Failed to upload report to {gcs_uri}: {detail}"
      ) from exc

  raise RuntimeError(f"Failed to upload report to {gcs_uri}.")


def render_markdown_summary(report: EvalRunReport) -> str:
  """Renders a sanitized regression summary without raw model or judge text."""
  lines: list[str] = [
      "# Managed Agents Evaluation Summary",
      "",
      f"- **EGM Version:** `{report.egm_version}`",
  ]
  if report.run_id:
    safe_run_id = _sanitize_run_id_for_markdown(report.run_id)
    if safe_run_id:
      lines.append(f"- **Run ID:** `{safe_run_id}`")
  lines.extend([
      f"- **Max Iterations:** `{report.max_iterations}`",
      f"- **Mode:** `{'dry-run' if report.dry_run else 'live'}`",
      (
          f"- **Bundle:** `{report.bundle_file_count}` files "
          f"(`{report.bundle_bytes}` bytes)"
      ),
      "",
  ])

  modes_seen: list[str] = []
  for res in report.results:
    if res.harness_mode not in modes_seen:
      modes_seen.append(res.harness_mode)

  lines.append(f"## Version {report.egm_version}")
  lines.append("")
  for mode in modes_seen:
    mode_results = [r for r in report.results if r.harness_mode == mode]
    total = len(mode_results)
    passed_count = sum(1 for r in mode_results if r.passed)
    pass_rate = (passed_count / total * 100.0) if total else 0.0
    total_tokens = sum(r.total_tokens for r in mode_results)
    mean_duration_s = (
        sum(r.duration_ms for r in mode_results) / total / 1000.0
        if total
        else 0.0
    )
    lines.append(f"### Harness Mode: {mode}")
    lines.append("")
    lines.append(
        f"Pass rate is {passed_count}/{total} ({pass_rate:.1f}%), "
        f"total tokens is {total_tokens}, and "
        f"mean round duration is {mean_duration_s:.2f}s."
    )
    lines.append("")
    lines.append(
        "| Scenario | Mode | Outcome Verdict | Assertions | Tokens | "
        "Duration |"
    )
    lines.append("| :--- | :--- | :--- | :--- | ---: | ---: |")
    for r in mode_results:
      verdict_cell = _normalize_outcome_verdict(r.outcome_verdict)
      assertion_cell = "PASS" if r.assertion_passed else "FAIL"
      duration_cell = f"{r.duration_ms / 1000.0:.2f}s"
      lines.append(
          f"| `{r.scenario_id}` | `{r.harness_mode}` | "
          f"`{verdict_cell}` | {assertion_cell} | {r.total_tokens} | "
          f"{duration_cell} |"
      )
    lines.append("")

  return "\n".join(lines).rstrip() + "\n"


def _filter_suites(
    scenario_suites: list[tuple[pathlib.Path, dict[str, Any]]],
    target_scenario: str | None,
) -> list[tuple[pathlib.Path, str, list[dict[str, Any]]]]:
  """Filters discovered suites before creating any cloud resources."""
  filtered: list[tuple[pathlib.Path, str, list[dict[str, Any]]]] = []
  for scenario_file, suite in scenario_suites:
    skill_name = str(suite.get("skill", scenario_file.parent.name))
    scenarios = list(suite.get("scenarios", []) or [])
    if target_scenario:
      scenarios = [
          s for s in scenarios if s.get("scenario_id") == target_scenario
      ]
    if scenarios:
      filtered.append((scenario_file, skill_name, scenarios))

  if not filtered:
    if target_scenario:
      raise ValueError(f"No scenario matched --scenario={target_scenario!r}.")
    raise ValueError(
        "No scenarios found in matching test_scenarios.yaml files."
    )
  return filtered


def _is_bool_value(payload: dict[str, Any], key: str, expected: bool) -> bool:
  val = payload.get(key)
  return isinstance(val, bool) and val == expected


def _retention_flags_status(payload: dict[str, Any]) -> tuple[bool, bool]:
  """Returns (retention_enabled, explicit_zdr_confirmed) from an API mapping."""
  if (
      _is_bool_value(payload, "data_retention", True)
      or _is_bool_value(payload, "data_retention_enabled", True)
      or _is_bool_value(payload, "zdr_enabled", False)
  ):
    return True, False
  confirmed = (
      _is_bool_value(payload, "data_retention", False)
      or _is_bool_value(payload, "data_retention_enabled", False)
      or _is_bool_value(payload, "zdr_enabled", True)
  )
  cyber = payload.get("cyber_requirements")
  if isinstance(cyber, dict) and "data_retention" in cyber:
    val = cyber.get("data_retention")
    if isinstance(val, bool):
      if val:
        return True, False
      confirmed = True
    elif isinstance(val, str):
      low = val.strip().lower()
      if low in ("disabled", "none", "zero", "zero_data_retention", "zdr"):
        confirmed = True
      elif low:
        return True, False
  return False, confirmed


def _verify_zdr_workspace(
    client_instance: ma_client.ClaudeManagedAgentsClient,
    workspace_id: str,
) -> None:
  """Fails closed unless workspace and compliance metadata confirm ZDR."""
  ws_meta = client_instance.get_workspace(workspace_id)
  if not isinstance(ws_meta, dict):
    raise RuntimeError(
        f"Workspace {workspace_id!r} lookup returned invalid metadata; "
        "aborting live run."
    )
  if ws_meta.get("archived_at"):
    raise RuntimeError(
        f"Workspace {workspace_id!r} is archived; aborting live run."
    )
  ws_ret, ws_zdr = _retention_flags_status(ws_meta)
  if ws_ret:
    raise RuntimeError(
        f"Workspace {workspace_id!r} reports data retention enabled or ZDR "
        "disabled; aborting live run."
    )

  confirmed = ws_zdr
  user_profile_id = ws_meta.get("user_profile_id")
  if isinstance(user_profile_id, str) and user_profile_id.strip():
    profile_meta = client_instance.get_user_profile(user_profile_id.strip())
    if not isinstance(profile_meta, dict):
      raise RuntimeError(
          f"User profile {user_profile_id!r} lookup returned invalid metadata; "
          "aborting live run."
      )
    prof_ret, prof_zdr = _retention_flags_status(profile_meta)
    if prof_ret:
      raise RuntimeError(
          f"User profile {user_profile_id!r} reports data retention enabled; "
          "aborting live run."
      )
    confirmed = confirmed or prof_zdr

  if not confirmed:
    comp_meta = client_instance.get_compliance_settings()
    if not isinstance(comp_meta, dict):
      raise RuntimeError(
          "Organization compliance settings lookup returned invalid metadata; "
          "aborting live run."
      )
    comp_ret, comp_zdr = _retention_flags_status(comp_meta)
    if comp_ret or not comp_zdr:
      raise RuntimeError(
          f"Workspace {workspace_id!r} could not confirm ZDR / no data "
          "retention via workspace or compliance settings; aborting live run."
      )


def run_eval_suite(
    *,
    repo_root: pathlib.Path,
    harness_mode: str = "both",
    project_id: str = ma_client.DEFAULT_PROJECT_ID,
    workspace_id: str | None = None,
    location: str = ma_client.DEFAULT_LOCATION,
    model: str = DEFAULT_MODEL,
    effort: str = DEFAULT_EFFORT,
    max_iterations: int = DEFAULT_MAX_ITERATIONS,
    target_skill: str | None = None,
    target_scenario: str | None = None,
    egm_version: str | None = None,
    run_id: str | None = None,
    dry_run: bool = False,
    enable_web: bool = False,
    allowed_hosts: list[str] | None = None,
    upload_skill: bool = False,
    zdr_verified: bool = False,
    discover_workspace: bool = False,
    retain_remote_resources: bool = False,
    max_parallel: int = DEFAULT_MAX_PARALLEL,
    max_sessions: int | None = None,
    max_tokens: int | None = None,
    client_instance: ma_client.ClaudeManagedAgentsClient | None = None,
) -> EvalRunReport:
  """Executes matching scenario suites and returns an EvalRunReport."""
  if max_iterations < 1:
    raise ValueError(
        f"max_iterations must be >= 1, got {max_iterations}."
    )
  if max_parallel < 1:
    raise ValueError(f"max_parallel must be >= 1, got {max_parallel}.")
  if max_sessions is not None and max_sessions < 1:
    raise ValueError(f"max_sessions must be >= 1, got {max_sessions}.")
  if max_tokens is not None and max_tokens < 1:
    raise ValueError(f"max_tokens must be >= 1, got {max_tokens}.")

  resolved_root = repo_root.resolve()
  resolved_version = egm_version or detect_egm_version(resolved_root)
  bundle_bytes, included_paths = build_clean_plugin_bundle(resolved_root)
  if len(bundle_bytes) > ma_client.MAX_BUNDLE_BYTES:
    raise ValueError(
        f"Clean plugin bundle exceeds {ma_client.MAX_BUNDLE_BYTES} bytes."
    )

  scenario_suites = load_scenarios(resolved_root, target_skill=target_skill)
  if not scenario_suites:
    raise FileNotFoundError(
        "No matching test_scenarios.yaml suites under"
        f" {resolved_root / 'skills'}"
    )
  filtered_suites = _filter_suites(scenario_suites, target_scenario)

  validated_items: list[
      tuple[
          pathlib.Path,
          str,
          str,
          str,
          str,
          str,
          list[dict[str, Any]],
          list[str],
          str,
          str,
      ]
  ] = []
  for scenario_file, skill_name, scenarios in filtered_suites:
    for sc in scenarios:
      (
          scenario_id,
          description,
          eval_type,
          base_system,
          turns_list,
          turn_prompts,
          outcome_desc,
          rubric_text,
      ) = _validate_scenario(resolved_root, sc)
      validated_items.append((
          scenario_file,
          skill_name,
          scenario_id,
          description,
          eval_type,
          base_system,
          turns_list,
          turn_prompts,
          outcome_desc,
          rubric_text,
      ))

  modes = _expand_harness_modes(harness_mode)
  now_utc = datetime.datetime.now(datetime.timezone.utc)
  timestamp_utc = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
  resolved_run_id = (
      _validate_run_id(run_id)
      if run_id is not None
      else _default_run_id(now_utc)
  )

  cleaned_workspace_id = workspace_id.strip() if workspace_id else None
  effective_project_id = (
      client_instance.project_id if client_instance is not None else project_id
  )

  if not dry_run:
    if not zdr_verified:
      raise ValueError(
          "Live runs require Zero Data Retention verification "
          "(--zdr-verified or ANTHROPIC_ZDR_VERIFIED=true)."
      )
    if client_instance is None:
      if not project_id.strip():
        raise ValueError(
            "project_id is required for live runs on GCP. "
            "Pass --project-id or set GCP_PROJECT_ID."
        )
      client_instance = ma_client.ClaudeManagedAgentsClient(
          project_id=project_id,
          workspace_id=cleaned_workspace_id,
          location=location,
      )
    elif cleaned_workspace_id and not client_instance.workspace_id:
      client_instance.workspace_id = cleaned_workspace_id

    if not client_instance.workspace_id:
      if not discover_workspace:
        raise ValueError(
            "workspace_id is required for live runs. Pass --workspace-id, set "
            "ANTHROPIC_WORKSPACE_ID, or pass --discover-workspace."
        )
      workspaces = client_instance.list_workspaces()
      if not workspaces:
        raise RuntimeError(
            "No Anthropic workspaces found for project. Pass --workspace-id."
        )
      first_ws = workspaces[0]
      discovered_id = str(
          first_ws.get("id") or first_ws.get("workspace_id") or ""
      )
      if not discovered_id:
        raise RuntimeError(
            "Workspace discovery response did not include an 'id' field."
        )
      client_instance.workspace_id = discovered_id

    effective_workspace_id = client_instance.workspace_id
    _verify_zdr_workspace(client_instance, effective_workspace_id)
  else:
    effective_workspace_id = cleaned_workspace_id or ""

  report = EvalRunReport(
      egm_version=resolved_version,
      model=model,
      effort=effort,
      project_id=effective_project_id,
      workspace_id=effective_workspace_id,
      max_iterations=max_iterations,
      dry_run=dry_run,
      timestamp_utc=timestamp_utc,
      bundle_bytes=len(bundle_bytes),
      bundle_file_count=len(included_paths),
      run_id=resolved_run_id,
  )

  work_items = [
      (item, mode) for item in validated_items for mode in modes
  ]

  if dry_run:
    for item, mode in work_items:
      (
          _,
          skill_name,
          scenario_id,
          description,
          eval_type,
          _,
          _,
          _,
          _,
          _,
      ) = item
      report.results.append(
          ScenarioEvalResult(
              scenario_id=scenario_id,
              skill=skill_name,
              description=description,
              harness_mode=mode,
              eval_type=eval_type,
              passed=True,
              outcome_verdict="dry_run",
              judge_explanation=(
                  "Dry run: validated bundle, prompt, turns, and regexes."
              ),
              assertion_passed=True,
          )
      )
    return report

  assert client_instance is not None
  env_id = ""
  bundle_file_id: str | None = None
  uploaded_skill_ids: dict[str, str] = {}
  agent_cache: dict[tuple[str, str, tuple[str, ...]], str] = {}
  created_sessions: list[str] = []
  created_agents: list[str] = []

  state_lock = threading.Lock()
  budget_state = {"sessions": 0, "tokens": 0}
  ordered_results: list[ScenarioEvalResult | None] = [None] * len(work_items)

  try:
    effective_allowed_hosts = (
        allowed_hosts
        if allowed_hosts is not None
        else (None if enable_web else [])
    )
    pip_packages = ["pyyaml"]
    env_resp = client_instance.create_environment(
        name=f"egm-eval-{resolved_version}",
        pip_packages=pip_packages,
        allowed_hosts=effective_allowed_hosts,
        allow_package_managers=bool(pip_packages),
        metadata={"egm_version": resolved_version, "run_id": resolved_run_id},
    )
    env_id = str(env_resp["id"])

    bundle_resp = client_instance.upload_bundle(bundle_bytes)
    bundle_file_id = str(bundle_resp["id"])

    if upload_skill:
      seen_skills: dict[str, pathlib.Path] = {}
      for item in validated_items:
        scenario_file, skill_name = item[0], item[1]
        if skill_name not in seen_skills:
          seen_skills[skill_name] = scenario_file.parent
      for skill_name, skill_dir in seen_skills.items():
        skill_resp = client_instance.upload_skill_dir(
            skill_dir, display_title=skill_name
        )
        uploaded_skill_ids[skill_name] = str(skill_resp["id"])

    def _get_or_create_agent(
        skill_name: str, system_prompt: str, mode: str, skill_ids: list[str]
    ) -> str:
      cache_key = (system_prompt, mode, tuple(skill_ids))
      with state_lock:
        existing_id = agent_cache.get(cache_key)
      if existing_id is not None:
        return existing_id

      agent_resp = client_instance.create_agent(
          name=f"egm-{skill_name}-{mode}",
          model=model,
          system=system_prompt,
          enable_multiagent=(mode == "multiagent"),
          skill_ids=skill_ids or None,
          effort=effort,
          enable_web=enable_web,
          metadata={
              "egm_version": resolved_version,
              "harness_mode": mode,
              "run_id": resolved_run_id,
          },
      )
      new_agent_id = str(agent_resp["id"])
      with state_lock:
        if cache_key not in agent_cache:
          agent_cache[cache_key] = new_agent_id
          created_agents.append(new_agent_id)
          return new_agent_id
        cached_id = agent_cache[cache_key]
      try:
        client_instance.delete_agent(new_agent_id)
      except Exception:  # pylint: disable=broad-except
        pass
      return cached_id

    def _run_work_item(idx: int) -> None:
      item, mode = work_items[idx]
      (
          _,
          skill_name,
          scenario_id,
          description,
          eval_type,
          base_system,
          turns_list,
          turn_prompts,
          outcome_desc,
          rubric_text,
      ) = item

      with state_lock:
        if (
            max_sessions is not None
            and budget_state["sessions"] >= max_sessions
        ):
          ordered_results[idx] = ScenarioEvalResult(
              scenario_id=scenario_id,
              skill=skill_name,
              description=description,
              harness_mode=mode,
              eval_type=eval_type,
              passed=False,
              outcome_verdict="error",
              judge_explanation=(
                  f"Skipped: session budget exceeded (max_sessions={max_sessions})."
              ),
              assertion_passed=False,
          )
          return
        if max_tokens is not None and budget_state["tokens"] >= max_tokens:
          ordered_results[idx] = ScenarioEvalResult(
              scenario_id=scenario_id,
              skill=skill_name,
              description=description,
              harness_mode=mode,
              eval_type=eval_type,
              passed=False,
              outcome_verdict="error",
              judge_explanation=(
                  f"Skipped: token budget exceeded (max_tokens={max_tokens})."
              ),
              assertion_passed=False,
          )
          return
        budget_state["sessions"] += 1

      skill_ids = (
          [uploaded_skill_ids[skill_name]]
          if upload_skill and skill_name in uploaded_skill_ids
          else []
      )
      system_prompt = _build_agent_system_prompt(
          base_system, mode, has_bundle=bundle_file_id is not None
      )

      def _record_session(sid: str) -> None:
        if not sid:
          return
        with state_lock:
          if sid not in created_sessions:
            created_sessions.append(sid)

      try:
        agent_id = _get_or_create_agent(
            skill_name, system_prompt, mode, skill_ids
        )
        session_outcome = client_instance.run_eval_session(
            agent_id=agent_id,
            environment_id=env_id,
            outcome_description=outcome_desc,
            rubric_text=rubric_text,
            bundle_file_id=bundle_file_id,
            bundle_mount_path=_BUNDLE_MOUNT_PATH,
            max_iterations=max_iterations,
            title=f"{skill_name}:{scenario_id}:{mode}",
            metadata={
                "scenario_id": scenario_id,
                "harness_mode": mode,
                "run_id": resolved_run_id,
            },
            turns=turn_prompts,
            on_session_created=_record_session,
        )
        with state_lock:
          if (
              session_outcome.session_id
              and session_outcome.session_id not in created_sessions
          ):
            created_sessions.append(session_outcome.session_id)
          budget_state["tokens"] += session_outcome.usage.total_tokens
      except Exception as exc:  # pylint: disable=broad-except
        err_msg = ma_client._sanitize_error_text(
            f"{type(exc).__name__}: {exc}", limit=240
        )
        ordered_results[idx] = ScenarioEvalResult(
            scenario_id=scenario_id,
            skill=skill_name,
            description=description,
            harness_mode=mode,
            eval_type=eval_type,
            passed=False,
            outcome_verdict="error",
            judge_explanation=err_msg,
            assertion_passed=False,
        )
        return

      assertion_passed, assertion_errors = _evaluate_turn_assertions(
          turns_list, session_outcome.turn_responses
      )

      outcome_eval = session_outcome.outcome_evaluation
      if session_outcome.error_message:
        verdict = outcome_eval.result if outcome_eval else "error"
        explanation = session_outcome.error_message
        outcome_passed = False
      elif outcome_eval is not None:
        verdict = outcome_eval.result
        explanation = outcome_eval.explanation
        outcome_passed = verdict == "satisfied"
      else:
        verdict = "missing"
        explanation = "No span.outcome_evaluation_end event received."
        outcome_passed = False

      if not assertion_passed and explanation:
        explanation = f"{explanation} | Assertion errors: " + "; ".join(
            assertion_errors
        )
      elif not assertion_passed:
        explanation = "Assertion errors: " + "; ".join(assertion_errors)

      overall_passed = outcome_passed and assertion_passed

      ordered_results[idx] = ScenarioEvalResult(
          scenario_id=scenario_id,
          skill=skill_name,
          description=description,
          harness_mode=mode,
          eval_type=eval_type,
          passed=overall_passed,
          outcome_verdict=verdict,
          judge_explanation=explanation,
          assertion_passed=assertion_passed,
          assertion_errors=assertion_errors,
          input_tokens=session_outcome.usage.input_tokens,
          output_tokens=session_outcome.usage.output_tokens,
          cache_read_input_tokens=(
              session_outcome.usage.cache_read_input_tokens
          ),
          cache_creation_input_tokens=(
              session_outcome.usage.cache_creation_input_tokens
          ),
          total_tokens=session_outcome.usage.total_tokens,
          duration_ms=session_outcome.duration_ms,
          tool_use_count=session_outcome.tool_use_count,
          tool_error_count=session_outcome.tool_error_count,
          session_id=session_outcome.session_id,
          agent_id=agent_id,
          final_response=session_outcome.final_response,
          trajectory_events=session_outcome.trajectory_events,
      )

    if max_parallel == 1 or len(work_items) <= 1:
      for idx in range(len(work_items)):
        _run_work_item(idx)
    else:
      workers = min(max_parallel, len(work_items))
      with futures.ThreadPoolExecutor(max_workers=workers) as executor:
        pending = [
            executor.submit(_run_work_item, idx)
            for idx in range(len(work_items))
        ]
        for fut in pending:
          fut.result()

    report.results = [res for res in ordered_results if res is not None]
  finally:
    if not retain_remote_resources:
      for sid in created_sessions:
        try:
          client_instance.terminate_session(sid)
        except Exception:  # pylint: disable=broad-except
          pass
        try:
          client_instance.delete_session(sid)
        except Exception:  # pylint: disable=broad-except
          pass
      for aid in created_agents:
        try:
          client_instance.delete_agent(aid)
        except Exception:  # pylint: disable=broad-except
          pass
      for skill_id in uploaded_skill_ids.values():
        try:
          client_instance.delete_skill(skill_id)
        except Exception:  # pylint: disable=broad-except
          pass
      if bundle_file_id:
        try:
          client_instance.delete_file(bundle_file_id)
        except Exception:  # pylint: disable=broad-except
          pass
      if env_id:
        try:
          client_instance.delete_environment(env_id)
        except Exception:  # pylint: disable=broad-except
          pass

  return report


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
  """Parses command-line flags for the Managed Agents evaluation runner."""
  parser = argparse.ArgumentParser(
      description="Run EGM Managed Agents behavioral evaluations on GCP."
  )
  parser.add_argument(
      "--repo-root",
      required=True,
      help=(
          "Path to EGM plugin repository root containing skills/ and "
          "resources/."
      ),
  )
  parser.add_argument(
      "--harness-mode",
      choices=["multiagent", "single-agent", "both"],
      default="both",
      help="Agent orchestration mode to evaluate.",
  )
  parser.add_argument(
      "--project-id",
      default=os.environ.get("GCP_PROJECT_ID", ma_client.DEFAULT_PROJECT_ID),
      help=(
          "GCP project ID hosting claude.googleapis.com "
          "(required for live runs)."
      ),
  )
  parser.add_argument(
      "--workspace-id",
      default=(
          os.environ.get("ANTHROPIC_WORKSPACE_ID")
          or os.environ.get("ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID")
          or None
      ),
      help=(
          "Anthropic Managed Agents workspace ID (required for live runs "
          "unless --discover-workspace is set)."
      ),
  )
  parser.add_argument(
      "--discover-workspace",
      action="store_true",
      help="Allow explicit local workspace auto-discovery if workspace_id is unset.",
  )
  parser.add_argument(
      "--location",
      default=ma_client.DEFAULT_LOCATION,
      help="GCP location for claude.googleapis.com gateway.",
  )
  parser.add_argument(
      "--model",
      default=DEFAULT_MODEL,
      help="Claude model ID.",
  )
  parser.add_argument(
      "--effort",
      default=DEFAULT_EFFORT,
      help="Reasoning effort level (low, medium, high, xhigh, max).",
  )
  parser.add_argument(
      "--max-iterations",
      type=int,
      default=DEFAULT_MAX_ITERATIONS,
      help="Max outcome evaluation iterations (default 1 for single-shot).",
  )
  parser.add_argument(
      "--max-parallel",
      type=int,
      default=DEFAULT_MAX_PARALLEL,
      help="Maximum concurrent live scenario evaluations.",
  )
  parser.add_argument(
      "--max-sessions",
      type=int,
      default=None,
      help="Optional cap on live sessions executed per run.",
  )
  parser.add_argument(
      "--max-tokens",
      type=int,
      default=None,
      help="Optional cumulative token budget cap before skipping remaining items.",
  )
  parser.add_argument(
      "--skill",
      default=None,
      help="Filter to a single skill directory name.",
  )
  parser.add_argument(
      "--scenario",
      default=None,
      help="Filter to a single scenario_id.",
  )
  parser.add_argument(
      "--egm-version",
      default=None,
      help="Override detected EGM plugin version.",
  )
  parser.add_argument(
      "--dry-run",
      action="store_true",
      help="Validate bundle, prompts, turns, and regexes without API calls.",
  )
  parser.add_argument(
      "--zdr-verified",
      action="store_true",
      default=_env_truthy("ANTHROPIC_ZDR_VERIFIED"),
      help=(
          "Confirm GCP project workspace retention and ZDR controls are "
          "verified before live runs (defaults from ANTHROPIC_ZDR_VERIFIED=true; "
          "post-run remote cleanup runs by default as defense-in-depth)."
      ),
  )
  parser.add_argument(
      "--retain-remote-resources",
      action="store_true",
      help=(
          "Skip post-run deletion of remote sessions, agents, environments, "
          "and files (local debugging only)."
      ),
  )
  parser.add_argument(
      "--enable-web",
      action="store_true",
      help="Allow web_fetch and web_search tools inside the sandbox.",
  )
  parser.add_argument(
      "--allowed-hosts",
      default=None,
      help=(
          "Optional comma-separated outbound host allowlist for limited"
          " sandbox networking."
      ),
  )
  parser.add_argument(
      "--upload-skill",
      action="store_true",
      help="Upload selected skills via /v1/skills in addition to bundle mount.",
  )
  parser.add_argument(
      "--output-dir",
      default="eval_results",
      help="Directory for JSON report (when local) and summary output.",
  )
  parser.add_argument(
      "--markdown-summary",
      default=None,
      help=(
          "Optional path to write Markdown summary (defaults to"
          " output_dir/summary.md)."
      ),
  )
  parser.add_argument(
      "--run-id",
      default=None,
      help=(
          "Run identifier matching ^[A-Za-z0-9_.-]+$ (defaults to UTC"
          " timestamp + random suffix)."
      ),
  )
  parser.add_argument(
      "--gcs-bucket",
      default=os.environ.get("GCS_EVAL_RESULTS_BUCKET") or None,
      help=(
          "Private GCS bucket for uploading report.json on live runs"
          " (defaults to GCS_EVAL_RESULTS_BUCKET)."
      ),
  )
  parser.add_argument(
      "--keep-local-report",
      action="store_true",
      help="Also write local report.json when uploading to GCS.",
  )
  parser.add_argument(
      "--advisory",
      action="store_true",
      help=(
          "Exit 0 after successful execution and GCS upload even if scenario "
          "assertions fail (config, validation, or upload errors still fail)."
      ),
  )
  return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
  args = _parse_args(argv)
  parsed_allowed_hosts = (
      [h.strip() for h in args.allowed_hosts.split(",") if h.strip()]
      if args.allowed_hosts is not None
      else None
  )

  validated_gcs_bucket: str | None = None
  if args.gcs_bucket and args.gcs_bucket.strip():
    try:
      validated_gcs_bucket = _validate_gcs_bucket(args.gcs_bucket)
    except ValueError as exc:
      print(f"Configuration error: {exc}", file=sys.stderr)
      return 2

  try:
    report = run_eval_suite(
        repo_root=pathlib.Path(args.repo_root),
        harness_mode=args.harness_mode,
        project_id=args.project_id,
        workspace_id=args.workspace_id,
        location=args.location,
        model=args.model,
        effort=args.effort,
        max_iterations=args.max_iterations,
        target_skill=args.skill,
        target_scenario=args.scenario,
        egm_version=args.egm_version,
        run_id=args.run_id,
        dry_run=args.dry_run,
        enable_web=args.enable_web,
        allowed_hosts=parsed_allowed_hosts,
        upload_skill=args.upload_skill,
        zdr_verified=args.zdr_verified,
        discover_workspace=args.discover_workspace,
        retain_remote_resources=args.retain_remote_resources,
        max_parallel=args.max_parallel,
        max_sessions=args.max_sessions,
        max_tokens=args.max_tokens,
    )
  except (ValueError, FileNotFoundError) as exc:
    print(f"Configuration error: {exc}", file=sys.stderr)
    return 2

  output_dir = pathlib.Path(args.output_dir)
  markdown = render_markdown_summary(report)
  summary_path = (
      pathlib.Path(args.markdown_summary)
      if args.markdown_summary
      else output_dir / "summary.md"
  )
  summary_path.parent.mkdir(parents=True, exist_ok=True)
  summary_path.write_text(markdown, encoding="utf-8")

  report_bytes = (
      json.dumps(dataclasses.asdict(report), indent=2) + "\n"
  ).encode("utf-8")

  if validated_gcs_bucket and not args.dry_run:
    upload_report_to_gcs(report_bytes, validated_gcs_bucket, report.run_id)
    if args.keep_local_report:
      output_dir.mkdir(parents=True, exist_ok=True)
      (output_dir / "report.json").write_bytes(report_bytes)
  else:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "report.json").write_bytes(report_bytes)

  print(markdown)
  if args.advisory and report.results:
    return 0
  all_passed = bool(report.results) and all(r.passed for r in report.results)
  return 0 if all_passed else 1


if __name__ == "__main__":
  sys.exit(main())
