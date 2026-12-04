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

"""Unit tests for the headless Antigravity CLI evaluation harness."""

from __future__ import annotations

import io
import json
import pathlib
import subprocess
import urllib.error
import urllib.request

import pytest

from tools.antigravity_cli_eval import grader, runner

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


class _FakeHttpResponse:
  """Minimal context-manager HTTP response stub for urllib.request.urlopen."""

  def __init__(self, payload: object) -> None:
    self._body = json.dumps(payload).encode("utf-8")

  def read(self) -> bytes:
    return self._body

  def __enter__(self) -> _FakeHttpResponse:
    return self

  def __exit__(self, *args: object) -> None:
    return None


def _make_mini_repo(tmp_path: pathlib.Path) -> pathlib.Path:
  """Creates a minimal EGM plugin repo fixture with rubrics and agents."""
  repo = tmp_path / "repo"
  skill_dir = repo / "skills" / "sample-skill"
  skill_dir.mkdir(parents=True)
  (skill_dir / "SKILL.md").write_text("# Sample Skill\n", encoding="utf-8")
  (skill_dir / "test_scenarios.yaml").write_text(
      """
skill: "sample-skill"
scenarios:
  - scenario_id: "det_only"
    description: "Deterministic scenario without rubric."
    eval_type: "deterministic"
    turns:
      - user_input: "Turn 1 prompt"
        assertions:
          - type: "required_pattern"
            pattern: "ALPHA"
            message: "Must include ALPHA."
  - scenario_id: "multi_turn_rubric"
    description: "Two-turn scenario with rubric."
    eval_type: "llm_judge"
    turns:
      - user_input: "Remember code BLUE"
        assertions:
          - type: "contains"
            pattern: "BLUE"
      - user_input: "Repeat the code"
        assertions:
          - type: "contains"
            pattern: "BLUE"
        rubric:
          prompt: "Check that the assistant recalled BLUE."
          passing_criteria: "Assistant states BLUE."
""".lstrip(),
      encoding="utf-8",
  )
  (skill_dir / "EVAL.txtpb").write_text("secret rubric\n", encoding="utf-8")
  (skill_dir / "EVAL.textproto").write_text("secret\n", encoding="utf-8")
  cache_dir = skill_dir / "__pycache__"
  cache_dir.mkdir()
  (cache_dir / "x.pyc").write_bytes(b"pyc")

  agents_dir = repo / "agents"
  agents_dir.mkdir()
  (agents_dir / "design_critic.md").write_text(
      "---\n"
      "name: egm-design\n"
      "description: Hostile Design Critic\n"
      "license: Apache-2.0\n"
      "---\n\n"
      "# Role\nDesign Critic\n",
      encoding="utf-8",
  )

  resources_dir = repo / "resources"
  resources_dir.mkdir()
  (resources_dir / "guide.md").write_text("# Guide\n", encoding="utf-8")

  (repo / "plugin.json").write_text(
      json.dumps({"name": "egm", "version": "1.2.3"}), encoding="utf-8"
  )
  return repo


def test_stage_antigravity_home_native_plugin_and_settings(
    tmp_path: pathlib.Path,
) -> None:
  repo = _make_mini_repo(tmp_path)
  home_api = tmp_path / "home_api"
  ws_api = tmp_path / "ws_api"
  staged = runner.stage_antigravity_home(
      repo, home_api, ws_api, backend="gemini-api"
  )

  assert ".gemini/config/plugins/egm/plugin.json" in staged
  assert ".gemini/config/plugins/egm/skills/sample-skill/SKILL.md" in staged
  assert ".gemini/config/plugins/egm/agents/design_critic.md" in staged
  assert ".gemini/config/plugins/egm/resources/guide.md" in staged
  assert ".gemini/antigravity-cli/settings.json" in staged
  assert ws_api.is_dir()

  # Zero frontmatter hacks: agent markdown is preserved verbatim.
  agent_text = (
      home_api / ".gemini/config/plugins/egm/agents/design_critic.md"
  ).read_text(encoding="utf-8")
  assert "license: Apache-2.0" in agent_text

  # Rubrics and cache directories are excluded.
  for excluded in runner.EXCLUDED_FILE_NAMES:
    assert not any(p.endswith(excluded) for p in staged)
  assert not any("__pycache__" in p for p in staged)

  api_settings = json.loads(
      (home_api / ".gemini/antigravity-cli/settings.json").read_text(
          encoding="utf-8"
      )
  )
  assert api_settings["modelProvider"] == "gemini"
  assert api_settings["allowNonWorkspaceAccess"] is True
  assert api_settings["experimental"]["skills"] is True

  # ADC backend must NOT set modelProvider="gemini".
  home_adc = tmp_path / "home_adc"
  ws_adc = tmp_path / "ws_adc"
  runner.stage_antigravity_home(repo, home_adc, ws_adc, backend="adc")
  adc_settings = json.loads(
      (home_adc / ".gemini/antigravity-cli/settings.json").read_text(
          encoding="utf-8"
      )
  )
  assert "modelProvider" not in adc_settings


def test_assert_no_rubric_leaks_fails_closed(tmp_path: pathlib.Path) -> None:
  root = tmp_path / "staged"
  (root / ".gemini/config/plugins/egm/skills/s").mkdir(parents=True)
  (root / ".gemini/config/plugins/egm/skills/s/test_scenarios.yaml").write_text(
      "leaked", encoding="utf-8"
  )
  with pytest.raises(RuntimeError, match="Rubric leak guard failed"):
    runner.assert_no_rubric_leaks(root)


def test_build_isolated_env_strict_cross_backend_isolation(
    tmp_path: pathlib.Path,
) -> None:
  orig_home = tmp_path / "orig_home"
  adc = orig_home / ".config/gcloud/application_default_credentials.json"
  adc.parent.mkdir(parents=True)
  adc.write_text("{}", encoding="utf-8")

  dirty_env = {
      "HOME": str(orig_home),
      "GEMINI_API_KEY": "api-key-val",
      "GEMINI_API_KEY_SECRET": "secret-val",
      "GOOGLE_API_KEY": "google-key-val",
      "GOOGLE_GEMINI_BASE_URL": "https://example.invalid",
      "GCP_TOKEN": "tok1",
      "GCP_ACCESS_TOKEN": "tok2",
      "GOOGLE_OAUTH_ACCESS_TOKEN": "tok3",
      "CLOUDSDK_AUTH_ACCESS_TOKEN_FILE": "/tmp/tok",
      "GOOGLE_APPLICATION_CREDENTIALS": str(adc),
      "AGY_ADC_AUTH": "true",
      "GOOGLE_GENAI_USE_VERTEXAI": "true",
      "GOOGLE_CLOUD_PROJECT": "proj",
      "GOOGLE_CLOUD_LOCATION": "global",
  }

  iso_api = tmp_path / "iso_api"
  env_api = runner.build_isolated_env(
      home_dir=iso_api, backend="gemini-api", base_env=dirty_env
  )
  assert env_api["HOME"] == str(iso_api)
  assert env_api["GEMINI_API_KEY"] == "api-key-val"
  for forbidden in (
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
  ):
    assert forbidden not in env_api

  iso_adc = tmp_path / "iso_adc"
  env_adc = runner.build_isolated_env(
      home_dir=iso_adc,
      backend="adc",
      base_env={k: v for k, v in dirty_env.items() if k != "GOOGLE_APPLICATION_CREDENTIALS"},
  )
  assert env_adc["HOME"] == str(iso_adc)
  assert env_adc["AGY_ADC_AUTH"] == "true"
  assert env_adc["GOOGLE_APPLICATION_CREDENTIALS"] == str(adc)
  for forbidden in (
      "GEMINI_API_KEY",
      "GEMINI_API_KEY_SECRET",
      "GOOGLE_API_KEY",
      "GOOGLE_GEMINI_BASE_URL",
  ):
    assert forbidden not in env_adc


def test_parse_stream_json_output_extracts_result_usage_and_subagents() -> None:
  ndjson = "\n".join([
      "non-json startup banner",
      json.dumps({
          "event": "step_update",
          "step_index": 1,
          "step": {"type": "TOOL_CALL", "tool_name": "read_file", "status": "DONE"},
      }),
      json.dumps({
          "event": "step_update",
          "step_index": 2,
          "step": {
              "type": "SUBAGENT_CALL",
              "tool_name": "invoke_subagent",
              "status": "DONE",
          },
      }),
      json.dumps({
          "event": "step_update",
          "step_index": 3,
          "step": {
              "type": "TOOL_CALL",
              "tool_name": "run_command",
              "status": "FAILED",
          },
      }),
      json.dumps({
          "event": "result",
          "result": {
              "conversation_id": "conv-abc-123",
              "response": "Final answer with ALPHA",
              "usage": {
                  "input_tokens": 500,
                  "output_tokens": 120,
                  "thinking_tokens": 30,
                  "cache_read_tokens": 200,
                  "total_tokens": 650,
              },
          },
      }),
  ])
  parsed = runner.parse_stream_json_output(ndjson)
  assert parsed.conversation_id == "conv-abc-123"
  assert parsed.response == "Final answer with ALPHA"
  assert parsed.input_tokens == 500
  assert parsed.output_tokens == 120
  assert parsed.cache_read_input_tokens == 200
  assert parsed.total_tokens == 650
  assert parsed.tool_use_count == 3
  assert parsed.tool_error_count == 1
  assert parsed.subagent_call_count == 1


def test_parse_stream_json_output_planner_and_step_usage_fallback() -> None:
  ndjson = "\n".join([
      json.dumps({
          "event": "step_update",
          "step_index": 1,
          "conversation_id": "conv-fallback",
          "step": {
              "type": "PLANNER_RESPONSE",
              "plannerResponse": {"modifiedResponse": "Recovered text"},
              "usage": {"input_tokens": 40, "output_tokens": 10},
          },
      }),
      # Duplicate step_index should deduplicate token counts.
      json.dumps({
          "event": "step_update",
          "step_index": 1,
          "step": {
              "type": "PLANNER_RESPONSE",
              "plannerResponse": {"modifiedResponse": "Recovered text"},
              "usage": {"input_tokens": 40, "output_tokens": 10},
          },
      }),
  ])
  parsed = runner.parse_stream_json_output(ndjson)
  assert parsed.conversation_id == "conv-fallback"
  assert parsed.response == "Recovered text"
  assert parsed.input_tokens == 40
  assert parsed.output_tokens == 10
  assert parsed.total_tokens == 50


def test_grader_defensive_parsing_and_code_fences() -> None:
  # Markdown code-fenced JSON should parse cleanly.
  fenced_body = json.dumps({
      "candidates": [
          {
              "content": {
                  "parts": [
                      {
                          "text": '```json\n{"verdict": "satisfied", "explanation": "Clean."}\n```'
                      }
                  ]
              }
          }
      ],
      "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5},
  })
  res = grader._parse_grade_response(fenced_body)
  assert res.verdict == "satisfied"
  assert res.explanation == "Clean."
  assert res.total_tokens == 15

  # Safety-blocked candidate without content must return error, never crash.
  safety_body = json.dumps({
      "candidates": [{"finishReason": "SAFETY"}],
  })
  res_safety = grader._parse_grade_response(safety_body)
  assert res_safety.verdict == "error"
  assert "SAFETY" in res_safety.explanation

  # Malformed candidate / parts / non-dict JSON must return error, never crash.
  for malformed in (
      json.dumps([1, 2, 3]),
      json.dumps({"candidates": ["not-a-dict"]}),
      json.dumps({"candidates": [{"content": {"parts": "not-a-list"}}]}),
      json.dumps({"candidates": [{"content": {"parts": [{"text": "[1, 2]"}]}}]}),
  ):
    err = grader._parse_grade_response(malformed)
    assert err.verdict == "error"


def test_resolve_vertex_access_token_caches_gcloud_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
  grader.clear_vertex_token_cache()
  for key in (
      "CLOUDSDK_AUTH_ACCESS_TOKEN_FILE",
      "GOOGLE_OAUTH_ACCESS_TOKEN",
      "GCP_ACCESS_TOKEN",
  ):
    monkeypatch.delenv(key, raising=False)

  calls = 0

  def _fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
    del args, kwargs
    nonlocal calls
    calls += 1
    return subprocess.CompletedProcess(
        args=["gcloud"], returncode=0, stdout="cached-tok\n", stderr=""
    )

  monkeypatch.setattr(grader.subprocess, "run", _fake_run)
  assert grader.resolve_vertex_access_token(cache_ttl_seconds=60) == "cached-tok"
  assert grader.resolve_vertex_access_token(cache_ttl_seconds=60) == "cached-tok"
  assert calls == 1
  grader.clear_vertex_token_cache()


def test_grader_vertex_and_gemini_api_requests() -> None:
  captured_requests: list[urllib.request.Request] = []

  def _fake_opener(req: urllib.request.Request, timeout: int = 0) -> object:
    del timeout
    captured_requests.append(req)
    return _FakeHttpResponse({
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": json.dumps({
                                "verdict": "satisfied",
                                "explanation": "All criteria met.",
                            })
                        }
                    ]
                }
            }
        ],
        "usageMetadata": {
            "promptTokenCount": 120,
            "candidatesTokenCount": 30,
            "totalTokenCount": 150,
        },
    })

  vertex_grader = grader.GeminiRubricGrader(
      backend="vertex",
      model="gemini-3.1-pro-preview",
      project_id="egm-triage-bot-247926",
      location="global",
      access_token_provider=lambda: "tok-xyz",
      opener=_fake_opener,
  )
  res = vertex_grader.grade("Rubric text", [("hi", "hello")])
  assert res.verdict == "satisfied"
  assert captured_requests[0].headers["Authorization"] == "Bearer tok-xyz"
  assert "aiplatform.googleapis.com/v1/projects/egm-triage-bot-247926/locations/global" in (
      captured_requests[0].full_url
  )

  api_grader = grader.GeminiRubricGrader(
      backend="gemini-api",
      model="gemini-3.1-pro-preview",
      api_key="api-key-abc",
      opener=_fake_opener,
  )
  res2 = api_grader.grade("Rubric text", [("hi", "hello")])
  assert res2.verdict == "satisfied"
  assert captured_requests[1].headers["X-goog-api-key"] == "api-key-abc"


def test_grader_handles_http_error() -> None:
  def _failing_opener(req: urllib.request.Request, timeout: int = 0) -> object:
    del req, timeout
    raise urllib.error.HTTPError(
        url="https://generativelanguage.googleapis.com",
        code=403,
        msg="Forbidden",
        hdrs={},  # type: ignore[arg-type]
        fp=io.BytesIO(b"permission denied"),
    )

  g = grader.GeminiRubricGrader(
      backend="gemini-api",
      api_key="key",
      opener=_failing_opener,
  )
  res = g.grade("Rubric", [("u", "a")])
  assert res.verdict == "error"
  assert "HTTP 403" in res.explanation


def test_run_scenario_rejects_empty_turns(tmp_path: pathlib.Path) -> None:
  repo = _make_mini_repo(tmp_path)
  res = runner.run_scenario(
      repo_root=repo,
      skill_name="sample-skill",
      scenario_data={
          "scenario_id": "empty_turns",
          "description": "Missing turns.",
          "turns": [],
      },
      backend="gemini-api",
      model="gemini-3-flash-preview",
      cli_command=["agy"],
      timeout_seconds=10,
      grader_instance=None,
  )
  assert not res.passed
  assert res.outcome_verdict == "error"
  assert not res.assertion_passed


def test_run_scenario_survives_late_writes_to_isolated_home(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  """A CLI helper that outlives its turn must not fail the scenario."""
  repo = _make_mini_repo(tmp_path)
  real_rmdir = runner.os.rmdir

  def _rmdir_racing_with_cli(path: object, *args: object, **kwargs: object) -> None:
    if pathlib.Path(str(path)).name == ".gemini":
      raise OSError(39, "Directory not empty", str(path))
    real_rmdir(path, *args, **kwargs)

  monkeypatch.setattr(runner.os, "rmdir", _rmdir_racing_with_cli)

  def _fake_cli(
      cmd: list[str],
      *,
      cwd: pathlib.Path,
      env: dict[str, str],
      timeout_seconds: int,
  ) -> subprocess.CompletedProcess[str]:
    del cwd, env, timeout_seconds
    ndjson = json.dumps({
        "event": "result",
        "result": {"conversation_id": "conv-1", "response": "ALPHA"},
    })
    return subprocess.CompletedProcess(
        args=cmd, returncode=0, stdout=ndjson, stderr=""
    )

  res = runner.run_scenario(
      repo_root=repo,
      skill_name="sample-skill",
      scenario_data={
          "scenario_id": "late_write",
          "description": "Cleanup races with the CLI.",
          "turns": [{"user_input": "Turn 1"}],
      },
      backend="gemini-api",
      model="gemini-3-flash-preview",
      cli_command=["agy"],
      timeout_seconds=10,
      grader_instance=None,
      command_runner=_fake_cli,
      base_env={"HOME": str(tmp_path), "GEMINI_API_KEY": "k"},
  )
  assert res.final_response == "ALPHA"


@pytest.mark.parametrize(("skill", "scenario_id", "relative_path", "heading"), [
    ("egm-bootstrap", "bootstrap_code_grounding", "refund_service/string_utils.py",
     "def normalize_label"),
    ("egm-draft", "polymorphic_intake_concepts_brief", "concepts_brief.md",
     "# Concepts Brief"),
    ("egm-lite", "critique_pause_gating", "src/RequestHandler.java",
     "import java.net.SocketTimeoutException;"),
    ("egm-lite", "code_references_and_navigation_links", "src/RequestHandler.java",
     "import java.util.Map;"),
    ("egm-review", "comprehension_without_reimplementation_standard",
     "docs/designs/rate_limit.md", "# Per-tenant export rate limits"),
    ("egm-review", "intake_preset_selection_before_split_discovery",
     "docs/feature_spec_and_plan.md", "# Limit duplicate export requests"),
])
def test_run_scenario_stages_its_workspace_fixture(
    skill: str, scenario_id: str, relative_path: str, heading: str,
) -> None:
  _, suite = runner.load_scenarios(REPO_ROOT, skill)[0]
  scenario = next(item for item in suite["scenarios"] if item["scenario_id"] == scenario_id)

  def _fake_cli(
      cmd: list[str],
      *,
      cwd: pathlib.Path,
      env: dict[str, str],
      timeout_seconds: int,
  ) -> subprocess.CompletedProcess[str]:
    del env, timeout_seconds
    original = scenario["turns"][0]["user_input"]
    user_input = original.removeprefix(f"/{skill} ")
    prompt = next(arg for arg in cmd if arg.startswith("--prompt="))
    assert prompt.startswith(f"--prompt=/egm:{skill} {user_input}\n\n")
    assert "without an interactive question UI" in prompt
    assert {path.relative_to(cwd).as_posix() for path in cwd.rglob("*")
            if path.is_file()} == {relative_path}
    assert (cwd / relative_path).read_text(encoding="utf-8").startswith(heading)
    ndjson = json.dumps({"event": "result", "result": {"response": "Fixture read"}})
    return subprocess.CompletedProcess(cmd, 0, ndjson, "")

  result = runner.run_scenario(
      repo_root=REPO_ROOT,
      skill_name=skill,
      scenario_data=scenario,
      backend="gemini-api",
      model="gemini-4-hydrogen-medium",
      cli_command=["agy"],
      timeout_seconds=10,
      grader_instance=None,
      command_runner=_fake_cli,
      base_env={"GEMINI_API_KEY": "unused"},
  )
  assert result.final_response == "Fixture read"


def test_run_eval_suite_multiturn_resume_and_subagents(
    tmp_path: pathlib.Path,
) -> None:
  repo = _make_mini_repo(tmp_path)
  recorded_cmds: list[list[str]] = []
  judge_calls: list[tuple[str, list[tuple[str, str]]]] = []
  progress: list[tuple[int, int]] = []

  def _fake_cli(
      cmd: list[str],
      *,
      cwd: pathlib.Path,
      env: dict[str, str],
      timeout_seconds: int,
  ) -> subprocess.CompletedProcess[str]:
    del timeout_seconds
    recorded_cmds.append(list(cmd))
    iso_home = pathlib.Path(env["HOME"])
    assert (iso_home / ".gemini/config/plugins/egm/agents/design_critic.md").is_file()
    assert not (
        iso_home / ".gemini/config/plugins/egm/skills/sample-skill/test_scenarios.yaml"
    ).exists()
    assert cwd.is_dir()

    prompt_arg = next(arg for arg in cmd if arg.startswith("--prompt="))
    text = "Response containing ALPHA" if "Turn 1" in prompt_arg else "The code is BLUE."
    ndjson = "\n".join([
        json.dumps({
            "event": "step_update",
            "step_index": 1,
            "step": {"type": "SUBAGENT_CALL", "tool_name": "invoke_subagent"},
        }),
        json.dumps({
            "event": "result",
            "result": {
                "conversation_id": "conv-789",
                "response": text,
                "usage": {"input_tokens": 50, "output_tokens": 10, "total_tokens": 60},
            },
        }),
    ])
    return subprocess.CompletedProcess(
        args=cmd, returncode=0, stdout=ndjson, stderr=""
    )

  class _StubGrader(grader.GeminiRubricGrader):

    def grade(
        self, rubric_text: str, turns: list[tuple[str, str]]
    ) -> grader.GradeResult:
      judge_calls.append((rubric_text, list(turns)))
      return grader.GradeResult(
          verdict="satisfied",
          explanation="Recalled BLUE accurately.",
          input_tokens=20,
          output_tokens=5,
          total_tokens=25,
      )

  report = runner.run_eval_suite(
      repo_root=repo,
      backend="gemini-api",
      model="gemini-3-flash-preview",
      judge_model="gemini-3.1-pro-preview",
      agy_bin="fake-agy",
      max_parallel=1,
      grader_instance=_StubGrader(backend="gemini-api", api_key="k"),
      command_runner=_fake_cli,
      base_env={"HOME": str(tmp_path), "GEMINI_API_KEY": "k"},
      on_progress=lambda current, total: progress.append(
          (len(current.results), total)
      ),
  )
  assert progress == [(0, 2), (1, 2), (2, 2)]

  assert len(report.results) == 2
  assert [r.scenario_id for r in report.results] == [
      "det_only",
      "multi_turn_rubric",
  ]
  assert all(r.passed for r in report.results)
  assert report.results[0].subagent_call_count == 1
  assert report.results[1].subagent_call_count == 2
  assert len(judge_calls) == 1

  # Verify CLI flags and --resume <conversation_id> on Turn 2.
  assert len(recorded_cmds) == 3
  for cmd in recorded_cmds:
    assert "--dangerously-skip-permissions" in cmd
    assert "--output-format" in cmd
    assert "stream-json" in cmd
    assert "--add-dir" in cmd
  assert "--resume" not in recorded_cmds[0]
  assert "--resume" not in recorded_cmds[1]
  assert "--resume" in recorded_cmds[2]
  assert "conv-789" in recorded_cmds[2]

  summary = runner.render_antigravity_markdown_summary(report)
  assert summary.startswith("# Antigravity CLI Evaluation Summary")
  assert "(judge: `gemini-3.1-pro-preview`)" in summary
  assert "(effort:" not in summary
  assert "- **Subagent Calls:** `3`" in summary


@pytest.mark.parametrize(
    ("error", "attempts"),
    [("model unavailable", 1), ("print timeout", 2), ("Error 503", 2), ("Error 429", 2)],
)
def test_startup_failure_stops_after_first_batch(
    tmp_path: pathlib.Path, error: str, attempts: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
  repo = _make_mini_repo(tmp_path)
  prompts: list[str] = []
  delays: list[float] = []
  monkeypatch.setattr(runner.time, "sleep", delays.append)

  def _unavailable(
      cmd: list[str], **kwargs: object
  ) -> subprocess.CompletedProcess[str]:
    del kwargs
    prompts.append(next(arg for arg in cmd if arg.startswith("--prompt=")))
    return subprocess.CompletedProcess(cmd, 1, "", error)

  progress: list[tuple[int, int]] = []
  with pytest.raises(RuntimeError, match="no response in the first 1 scenarios"):
    runner.run_eval_suite(
        repo_root=repo,
        stop_on_startup_failure=True,
        max_parallel=1,
        agy_bin="fake-agy",
        command_runner=_unavailable,
        grader_instance=grader.GeminiRubricGrader(
            backend="gemini-api", api_key="unused"
        ),
        on_progress=lambda current, total: progress.append(
            (len(current.results), total)
        ),
    )

  assert prompts == ["--prompt=Turn 1 prompt"] * attempts
  assert progress == [(0, 2)] + [(1, 2)] * attempts
  assert len(delays) == attempts - 1
  assert all(10 <= delay <= 20 for delay in delays)


def test_dry_run_end_to_end_on_real_repo(tmp_path: pathlib.Path) -> None:
  out_dir = tmp_path / "out"
  md_path = tmp_path / "summary.md"
  exit_code = runner.main([
      "--repo-root",
      str(REPO_ROOT),
      "--dry-run",
      "--output-dir",
      str(out_dir),
      "--markdown-summary",
      str(md_path),
  ])
  assert exit_code == 0

  report_data = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
  assert report_data["dry_run"] is True
  assert len(report_data["results"]) == 71
  assert all("subagent_call_count" in r for r in report_data["results"])
  skills_seen = {r["skill"] for r in report_data["results"]}
  assert len(skills_seen) == 8

  summary_text = md_path.read_text(encoding="utf-8")
  assert summary_text.startswith("# Antigravity CLI Evaluation Summary")
  assert "(judge: `gemini-3.1-pro-preview`)" in summary_text
  assert "(effort:" not in summary_text
  assert "| Scenario | Mode | Outcome Verdict |" in summary_text


def test_cli_exit_code_2_on_config_error(tmp_path: pathlib.Path) -> None:
  exit_code = runner.main([
      "--repo-root",
      str(tmp_path / "does_not_exist"),
      "--dry-run",
  ])
  assert exit_code == 2


def test_parse_stream_json_output_counts_tool_error_after_running_update() -> None:
  ndjson = "\n".join([
      json.dumps({
          "event": "step_update",
          "step_index": 7,
          "step": {
              "type": "TOOL_CALL",
              "tool_name": "run_command",
              "status": "RUNNING",
          },
      }),
      json.dumps({
          "event": "step_update",
          "step_index": 7,
          "step": {
              "type": "TOOL_CALL",
              "tool_name": "run_command",
              "status": "FAILED",
          },
      }),
      json.dumps({
          "event": "step_update",
          "step_index": 7,
          "step": {
              "type": "TOOL_CALL",
              "tool_name": "run_command",
              "status": "FAILED",
          },
      }),
      json.dumps({
          "event": "result",
          "result": {"conversation_id": "conv-err", "response": "done"},
      }),
  ])
  parsed = runner.parse_stream_json_output(ndjson)
  assert parsed.tool_use_count == 1
  assert parsed.tool_error_count == 1
