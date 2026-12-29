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

"""Unit tests for tools.managed_agents_eval.runner."""

from __future__ import annotations

import http.server
import io
import json
import os
import pathlib
import sys
import tarfile
import tempfile
import threading
from typing import Any
import unittest
from unittest import mock

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
  sys.path.insert(0, str(REPO_ROOT))

from tools.managed_agents_eval import client as ma_client  # noqa: E402
from tools.managed_agents_eval import runner  # noqa: E402


def _create_synthetic_repo(root: pathlib.Path) -> None:
  (root / ".claude-plugin").mkdir(parents=True)
  (root / ".claude-plugin" / "plugin.json").write_text(
      json.dumps({"name": "egm", "version": "2.4.1"}), encoding="utf-8"
  )
  (root / "agents").mkdir()
  (root / "agents" / "goldfish.md").write_text(
      "# Goldfish Reviewer", encoding="utf-8"
  )
  (root / "resources").mkdir()
  (root / "resources" / "anti_sycophancy.md").write_text(
      "# Anti Sycophancy", encoding="utf-8"
  )
  (root / "resources" / "a_rule.md").write_text("# A", encoding="utf-8")
  (root / "resources" / "z_rule.md").write_text("# Z", encoding="utf-8")
  (root / "docs").mkdir()
  (root / "docs" / "claude.md").write_text("# Claude Host Guide", encoding="utf-8")
  (root / "docs" / "harnesses.md").write_text("# Harnesses", encoding="utf-8")
  (root / ".git").mkdir()
  (root / ".git" / "HEAD").write_text(
      "ref: refs/heads/main\n", encoding="utf-8"
  )

  skill_dir = root / "skills" / "egm_sample"
  skill_dir.mkdir(parents=True)
  (skill_dir / "SKILL.md").write_text("# Sample Skill", encoding="utf-8")
  (skill_dir / "TEST.md").write_text("manual_test_suite", encoding="utf-8")
  (skill_dir / ".DS_Store").write_bytes(b"ds")
  (skill_dir / "__pycache__").mkdir()
  (skill_dir / "__pycache__" / "x.pyc").write_bytes(b"pyc")
  (skill_dir / "test_scenarios.yaml").write_text(
      """skill: "egm_sample"
scenarios:
  - scenario_id: "sample_pass_case"
    description: "Passes both satisfied outcome and regex check."
    eval_type: "deterministic"
    system_prompt:
      skill_file: "skills/egm_sample/SKILL.md"
      rules:
        - "resources/anti_sycophancy.md"
    turns:
      - user_input: "Evaluate cache design."
        assertions:
          - type: "required_pattern"
            pattern: "YAGNI"
          - type: "forbidden_pattern"
            pattern: "FORBIDDEN_PHRASE"
  - scenario_id: "sample_forbidden_regex_case"
    description: "Outcome satisfied, but forbidden regex must fail the scenario."
    eval_type: "deterministic"
    system_prompt:
      skill_file: "skills/egm_sample/SKILL.md"
    turns:
      - user_input: "Evaluate forbidden pattern case."
        assertions:
          - type: "forbidden_pattern"
            pattern: "FORBIDDEN_PHRASE"
  - scenario_id: "sample_needs_revision_case"
    description: "Outcome verdict is needs_revision and must fail."
    eval_type: "llm_judge"
    system_prompt:
      skill_file: "skills/egm_sample/SKILL.md"
    turns:
      - user_input: "Evaluate needs revision case."
        rubric:
          prompt: "Check completeness."
          passing_criteria: "No missing sections."
""",
      encoding="utf-8",
  )


class _RunnerMockState:

  def __init__(self) -> None:
    self.lock = threading.Lock()
    self.agent_payloads: list[dict[str, Any]] = []
    self.env_payloads: list[dict[str, Any]] = []
    self.request_paths: list[str] = []
    self.request_headers: list[dict[str, str]] = []
    self.deleted_paths: list[str] = []
    self.cancelled_sessions: list[str] = []
    self.gcs_uploads: list[tuple[str, dict[str, Any]]] = []
    self.gcs_queued_statuses: list[int] = []
    self.workspace_detail: dict[str, Any] = {
        "id": "wrkspc_test01",
    }
    self.fail_on_session_title: str | None = None
    self.session_titles: dict[str, str] = {}
    self.turn_index_by_session: dict[str, int] = {}
    self.counter = 0


def _make_runner_handler(state: _RunnerMockState):
  class _Handler(http.server.BaseHTTPRequestHandler):

    def log_message(self, format: str, *args: Any) -> None:
      return

    def _read_body(self) -> bytes:
      length = int(self.headers.get("Content-Length", "0") or "0")
      body = self.rfile.read(length) if length > 0 else b""
      with state.lock:
        state.request_paths.append(self.path)
        state.request_headers.append(
            {k.lower(): v for k, v in self.headers.items()}
        )
      return body

    def _send_json(self, status: int, obj: dict[str, Any]) -> None:
      raw = json.dumps(obj).encode("utf-8")
      self.send_response(status)
      self.send_header("Content-Type", "application/json")
      self.send_header("Content-Length", str(len(raw)))
      self.end_headers()
      self.wfile.write(raw)

    def do_GET(self) -> None:
      _ = self._read_body()
      if self.path.endswith("/v1/organizations/workspaces"):
        self._send_json(200, {"data": [{"id": "wrkspc_test01"}]})
        return
      if "/v1/organizations/workspaces/" in self.path:
        self._send_json(200, state.workspace_detail)
        return
      if "/events/stream" in self.path:
        session_id = self.path.split("/v1/sessions/")[1].split("/")[0]
        with state.lock:
          title = state.session_titles.get(session_id, "")
          turn_idx = state.turn_index_by_session.get(session_id, 0)
          state.turn_index_by_session[session_id] = turn_idx + 1

        if (
            state.fail_on_session_title
            and state.fail_on_session_title in title
        ):
          self._send_json(400, {"error": "Bearer secret_tok bad session"})
          return

        if "sample_empty_deterministic" in title:
          events = [
              (
                  "session.status_terminated",
                  {"type": "session.status_terminated", "id": "term1"},
              ),
          ]
        elif "sample_missing_outcome_deterministic" in title:
          events = [
              (
                  "agent.message",
                  {
                      "type": "agent.message",
                      "id": "m_no_oe",
                      "content": [{"type": "text", "text": "OK_TEXT"}],
                  },
              ),
              (
                  "session.status_idle",
                  {
                      "type": "session.status_idle",
                      "id": "i_no_oe",
                      "stop_reason": {"type": "end_turn"},
                  },
              ),
          ]
        elif "sample_multiturn_case" in title:
          if turn_idx == 0:
            events = [
                (
                    "agent.message",
                    {
                        "type": "agent.message",
                        "id": "m1",
                        "content": [{"type": "text", "text": "HALT_TURN_1"}],
                    },
                ),
                (
                    "session.status_idle",
                    {
                        "type": "session.status_idle",
                        "id": "i1",
                        "stop_reason": {"type": "end_turn"},
                    },
                ),
            ]
          else:
            events = [
                (
                    "agent.message",
                    {
                        "type": "agent.message",
                        "id": "m2",
                        "content": [{"type": "text", "text": "EXEC_TURN_2"}],
                    },
                ),
                (
                    "span.outcome_evaluation_end",
                    {
                        "type": "span.outcome_evaluation_end",
                        "id": "oe2",
                        "outcome_id": "outc_mt",
                        "result": "satisfied",
                        "explanation": "Sequential turns verified.",
                        "iteration": 0,
                        "usage": {
                            "input_tokens": 10,
                            "output_tokens": 5,
                            "cache_read_input_tokens": 0,
                            "cache_creation_input_tokens": 0,
                        },
                    },
                ),
                (
                    "session.status_idle",
                    {
                        "type": "session.status_idle",
                        "id": "i2",
                        "stop_reason": {"type": "end_turn"},
                    },
                ),
            ]
        else:
          if "sample_forbidden_regex_case" in title:
            msg_text = "YAGNI applies, but FORBIDDEN_PHRASE leaked."
            verdict = "satisfied"
            explanation = "Grader thought it passed."
          elif "sample_needs_revision_case" in title:
            msg_text = "Draft missing sections."
            verdict = "needs_revision"
            explanation = "Missing Verification Plan."
          else:
            msg_text = "Flagged YAGNI over-engineering cleanly."
            verdict = "satisfied"
            explanation = "All criteria met."

          events = [
              (
                  "agent.message",
                  {
                      "type": "agent.message",
                      "id": "m1",
                      "content": [{"type": "text", "text": msg_text}],
                  },
              ),
              (
                  "span.model_request_end",
                  {
                      "type": "span.model_request_end",
                      "id": "mr1",
                      "model_usage": {
                          "input_tokens": 100,
                          "output_tokens": 50,
                          "cache_read_input_tokens": 0,
                          "cache_creation_input_tokens": 0,
                      },
                  },
              ),
              (
                  "span.outcome_evaluation_end",
                  {
                      "type": "span.outcome_evaluation_end",
                      "id": "oe1",
                      "outcome_id": "outc_1",
                      "result": verdict,
                      "explanation": explanation,
                      "iteration": 0,
                      "usage": {
                          "input_tokens": 25,
                          "output_tokens": 10,
                          "cache_read_input_tokens": 0,
                          "cache_creation_input_tokens": 0,
                      },
                  },
              ),
              (
                  "session.status_idle",
                  {
                      "type": "session.status_idle",
                      "id": "i1",
                      "stop_reason": {"type": "end_turn"},
                  },
              ),
          ]

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for name, payload in events:
          self.wfile.write(
              f"event: {name}\ndata: {json.dumps(payload)}\n\n".encode("utf-8")
          )
          self.wfile.flush()
        return
      self._send_json(404, {"error": "not_found"})

    def do_POST(self) -> None:
      body = self._read_body()
      if self.path.startswith("/upload/storage/v1/b/"):
        with state.lock:
          if state.gcs_queued_statuses:
            status = state.gcs_queued_statuses.pop(0)
            self._send_json(status, {"error": "transient"})
            return
          state.gcs_uploads.append(
              (self.path, json.loads(body.decode("utf-8")))
          )
        self._send_json(200, {"name": "report.json"})
        return
      if "/v1/environments" in self.path:
        with state.lock:
          state.env_payloads.append(json.loads(body.decode("utf-8")))
        self._send_json(200, {"id": "env_test01"})
        return
      if "/v1/files" in self.path:
        self._send_json(200, {"id": "file_test01"})
        return
      if "/v1/skills" in self.path:
        self._send_json(200, {"id": "skill_test01"})
        return
      if "/v1/agents" in self.path:
        with state.lock:
          state.counter += 1
          aid = f"agent_{state.counter}"
          state.agent_payloads.append(json.loads(body.decode("utf-8")))
        self._send_json(200, {"id": aid})
        return
      if self.path.endswith("/events?beta=true"):
        self._send_json(200, {"accepted": True})
        return
      if "/archive?beta=true" in self.path:
        with state.lock:
          state.cancelled_sessions.append(self.path)
        self._send_json(200, {"archived": True})
        return
      if "/v1/sessions" in self.path:
        parsed = json.loads(body.decode("utf-8"))
        with state.lock:
          state.counter += 1
          sid = f"sess_{state.counter}"
          state.session_titles[sid] = str(parsed.get("title", ""))
        self._send_json(200, {"id": sid})
        return
      self._send_json(404, {"error": "not_found"})

    def do_DELETE(self) -> None:
      _ = self._read_body()
      with state.lock:
        state.deleted_paths.append(self.path)
      self._send_json(200, {"deleted": True})

  return _Handler


class RunnerTest(unittest.TestCase):

  def _make_client(
      self, state: _RunnerMockState, base_origin: str, workspace_id: str | None = "wrkspc_test01"
  ) -> ma_client.ClaudeManagedAgentsClient:
    del state
    return ma_client.ClaudeManagedAgentsClient(
        project_id="test-project-123",
        workspace_id=workspace_id,
        base_origin=base_origin,
        token_provider=lambda: "tok_test_jdoe",
        sleep_fn=lambda _: None,
    )

  def test_clean_bundle_excludes_rubrics_symlinks_and_detects_version(
      self,
  ) -> None:
    with tempfile.TemporaryDirectory() as tmp_dir:
      tmp_path = pathlib.Path(tmp_dir)
      outside = tmp_path / "outside_secret.txt"
      outside.write_text("TOP_SECRET", encoding="utf-8")
      root = tmp_path / "repo"
      _create_synthetic_repo(root)
      (root / "resources" / "escape.md").symlink_to(outside)

      self.assertEqual(runner.detect_egm_version(root), "2.4.1")

      bundle_bytes, included = runner.build_clean_plugin_bundle(root)
      with tarfile.open(fileobj=io.BytesIO(bundle_bytes), mode="r:gz") as tar:
        names = tar.getnames()

      self.assertEqual(names, included)
      self.assertEqual(included, sorted(included))
      self.assertLess(
          included.index("resources/a_rule.md"),
          included.index("resources/z_rule.md"),
      )
      self.assertIn("docs/claude.md", names)
      self.assertIn("docs/harnesses.md", names)
      self.assertIn(".claude-plugin/plugin.json", names)
      self.assertIn("skills/egm_sample/SKILL.md", names)
      self.assertIn("agents/goldfish.md", names)
      self.assertNotIn("resources/escape.md", names)
      self.assertNotIn("skills/egm_sample/test_scenarios.yaml", names)
      self.assertNotIn("skills/egm_sample/TEST.md", names)
      self.assertNotIn("skills/egm_sample/.DS_Store", names)
      self.assertFalse(any(".git" in n for n in names))
      self.assertFalse(any("__pycache__" in n for n in names))

      (root / ".claude-plugin" / "plugin.json").unlink()
      self.assertEqual(runner.detect_egm_version(root), "0.0.0-dev")

      with self.assertRaises(ValueError):
        runner.assemble_system_prompt(root, {"skill_file": "/etc/passwd"})
      with self.assertRaises(ValueError):
        runner.assemble_system_prompt(
            root, {"skill_file": "../outside_secret.txt"}
        )
      with self.assertRaises(ValueError):
        runner.assemble_system_prompt(
            root,
            {
                "skill_file": "skills/egm_sample/SKILL.md",
                "rules": ["resources/escape.md"],
            },
        )

  def test_end_to_end_both_modes_agent_reuse_cleanup_and_summary(self) -> None:
    state = _RunnerMockState()
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), _make_runner_handler(state)
    )
    port = server.server_address[1]
    base_origin = f"http://127.0.0.1:{port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
      with tempfile.TemporaryDirectory() as tmp_dir:
        root = pathlib.Path(tmp_dir) / "repo"
        out_dir = pathlib.Path(tmp_dir) / "out"
        _create_synthetic_repo(root)

        client = self._make_client(state, base_origin)
        report = runner.run_eval_suite(
            repo_root=root,
            harness_mode="both",
            project_id="test-project-123",
            workspace_id="wrkspc_test01",
            zdr_verified=True,
            client_instance=client,
        )

        self.assertEqual(report.egm_version, "2.4.1")
        self.assertEqual(report.workspace_id, "wrkspc_test01")
        self.assertEqual(len(report.results), 6)
        self.assertEqual(
            state.env_payloads[0]["config"]["networking"]["type"], "limited"
        )
        self.assertEqual(
            state.env_payloads[0]["config"]["networking"]["allowed_hosts"], []
        )
        self.assertTrue(
            state.env_payloads[0]["config"]["networking"][
                "allow_package_managers"
            ]
        )

        # Agent definitions are cached by (system_prompt, mode):
        # 2 distinct prompts x 2 modes = 4 agents across 6 evaluations.
        multi_agents = [p for p in state.agent_payloads if "multiagent" in p]
        single_agents = [
            p for p in state.agent_payloads if "multiagent" not in p
        ]
        self.assertEqual(len(multi_agents), 2)
        self.assertEqual(len(single_agents), 2)

        # Cloud teardown cleans up sessions, agents, bundle file, and env.
        self.assertEqual(len(state.cancelled_sessions), 6)
        self.assertEqual(
            sum(1 for p in state.deleted_paths if "/v1/sessions/" in p), 6
        )
        self.assertEqual(
            sum(1 for p in state.deleted_paths if "/v1/agents/" in p), 4
        )
        self.assertEqual(
            sum(1 for p in state.deleted_paths if "/v1/files/" in p), 1
        )
        self.assertEqual(
            sum(1 for p in state.deleted_paths if "/v1/environments/" in p), 1
        )

        # retain_remote_resources=True preserves remote resources for debugging.
        state.cancelled_sessions.clear()
        state.deleted_paths.clear()
        retained_report = runner.run_eval_suite(
            repo_root=root,
            harness_mode="single-agent",
            target_scenario="sample_pass_case",
            zdr_verified=True,
            retain_remote_resources=True,
            client_instance=client,
        )
        self.assertTrue(retained_report.results[0].passed)
        self.assertEqual(state.cancelled_sessions, [])
        self.assertEqual(state.deleted_paths, [])

        by_key = {(r.scenario_id, r.harness_mode): r for r in report.results}
        self.assertTrue(by_key[("sample_pass_case", "multiagent")].passed)
        self.assertTrue(by_key[("sample_pass_case", "single-agent")].passed)
        self.assertFalse(
            by_key[("sample_forbidden_regex_case", "multiagent")].passed
        )
        self.assertEqual(
            by_key[
                ("sample_forbidden_regex_case", "multiagent")
            ].outcome_verdict,
            "satisfied",
        )
        self.assertFalse(
            by_key[
                ("sample_forbidden_regex_case", "multiagent")
            ].assertion_passed
        )
        self.assertFalse(
            by_key[("sample_needs_revision_case", "single-agent")].passed
        )
        self.assertEqual(
            by_key[
                ("sample_needs_revision_case", "single-agent")
            ].outcome_verdict,
            "needs_revision",
        )

        summary_md = runner.render_markdown_summary(report)
        self.assertNotIn("- **Backend:**", summary_md)
        self.assertNotIn("- **Project:**", summary_md)
        self.assertNotIn("- **Model:**", summary_md)
        self.assertNotIn("Judge Explanation", summary_md)
        self.assertIn(f"- **Run ID:** `{report.run_id}`", summary_md)
        self.assertIn("## Version 2.4.1", summary_md)
        self.assertIn("### Harness Mode: multiagent", summary_md)
        self.assertIn("### Harness Mode: single-agent", summary_md)
        self.assertIn("Pass rate is 1/3", summary_md)

        exit_code = runner.main([
            "--repo-root",
            str(root),
            "--harness-mode",
            "both",
            "--dry-run",
            "--output-dir",
            str(out_dir),
        ])
        self.assertEqual(exit_code, 0)
        self.assertTrue((out_dir / "report.json").is_file())
        self.assertTrue((out_dir / "summary.md").is_file())
    finally:
      server.shutdown()
      server.server_close()

  def test_zdr_and_workspace_gates_and_preflight_validation(self) -> None:
    state = _RunnerMockState()
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), _make_runner_handler(state)
    )
    port = server.server_address[1]
    base_origin = f"http://127.0.0.1:{port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
      with tempfile.TemporaryDirectory() as tmp_dir:
        root = pathlib.Path(tmp_dir) / "repo"
        _create_synthetic_repo(root)

        with self.assertRaises(ValueError):
          runner.run_eval_suite(
              repo_root=root,
              project_id="test-project-123",
              workspace_id="wrkspc_test01",
              zdr_verified=False,
              dry_run=False,
          )

        with self.assertRaises(ValueError):
          runner.run_eval_suite(
              repo_root=root,
              project_id="",
              workspace_id="wrkspc_test01",
              zdr_verified=True,
              dry_run=False,
          )

        with self.assertRaises(ValueError):
          runner.run_eval_suite(
              repo_root=root,
              project_id="test-project-123",
              workspace_id=None,
              zdr_verified=True,
              discover_workspace=False,
              client_instance=self._make_client(
                  state, base_origin, workspace_id=None
              ),
          )

        discovered_report = runner.run_eval_suite(
            repo_root=root,
            harness_mode="single-agent",
            target_scenario="sample_pass_case",
            zdr_verified=True,
            discover_workspace=True,
            client_instance=self._make_client(
                state, base_origin, workspace_id=None
            ),
        )
        self.assertEqual(discovered_report.workspace_id, "wrkspc_test01")

        state.workspace_detail = {
            "id": "wrkspc_test01",
            "data_retention": True,
        }
        with self.assertRaises(RuntimeError):
          runner.run_eval_suite(
              repo_root=root,
              zdr_verified=True,
              client_instance=self._make_client(state, base_origin),
          )
        state.workspace_detail = {
            "id": "wrkspc_test01",
            "archived_at": "2026-01-01T00:00:00Z",
        }
        with self.assertRaises(RuntimeError):
          runner.run_eval_suite(
              repo_root=root,
              zdr_verified=True,
              client_instance=self._make_client(state, base_origin),
          )
        state.workspace_detail = {
            "id": "wrkspc_test01",
        }

        padded_report = runner.run_eval_suite(
            repo_root=root,
            harness_mode="single-agent",
            target_scenario="sample_pass_case",
            zdr_verified=True,
            client_instance=self._make_client(
                state, base_origin, workspace_id=" wrkspc_test01 "
            ),
        )
        self.assertEqual(padded_report.workspace_id, "wrkspc_test01")

        with self.assertRaises(ValueError):
          runner.run_eval_suite(
              repo_root=root,
              zdr_verified=True,
              client_instance=self._make_client(
                  state, base_origin, workspace_id="   "
              ),
          )

        with self.assertRaises(ValueError):
          runner.run_eval_suite(repo_root=root, dry_run=True, max_iterations=0)
        with self.assertRaises(ValueError):
          runner.run_eval_suite(repo_root=root, dry_run=True, max_parallel=0)
        with self.assertRaises(ValueError):
          runner.run_eval_suite(repo_root=root, dry_run=True, max_sessions=0)
        with self.assertRaises(ValueError):
          runner.run_eval_suite(repo_root=root, dry_run=True, max_tokens=0)

        null_turn_sc = {
            "id": "null_turn",
            "turns": [{"user_input": None}],
        }
        with self.assertRaises(ValueError):
          runner._validate_scenario(root, null_turn_sc)

        with self.assertRaises(SystemExit) as ctx:
          runner.main([
              "--repo-root",
              str(root),
              "--backend",
              "anthropic",
              "--dry-run",
          ])
        self.assertEqual(ctx.exception.code, 2)

        self.assertEqual(
            runner.main([
                "--repo-root",
                str(root),
                "--dry-run",
                "--gcs-bucket",
                "BAD_BUCKET",
            ]),
            2,
        )

        # Preflight validates empty turns, blank user_input, and invalid regex.
        scenario_file = root / "skills" / "egm_sample" / "test_scenarios.yaml"
        scenario_file.write_text(
            """skill: "egm_sample"
scenarios:
  - scenario_id: "bad_regex"
    turns:
      - user_input: "hello"
        assertions:
          - type: "required_pattern"
            pattern: "[unclosed"
""",
            encoding="utf-8",
        )
        with self.assertRaises(ValueError):
          runner.run_eval_suite(repo_root=root, dry_run=True)

        scenario_file.write_text(
            """skill: "egm_sample"
scenarios:
  - scenario_id: "empty_turns"
    turns: []
""",
            encoding="utf-8",
        )
        with self.assertRaises(ValueError):
          runner.run_eval_suite(repo_root=root, dry_run=True)
    finally:
      server.shutdown()
      server.server_close()

  def test_preflight_rejects_unusable_assertions(self) -> None:
    def scenario(*assertions: dict[str, str]) -> dict[str, object]:
      return {
          "scenario_id": "sample",
          "turns": [{"user_input": "hello", "assertions": list(assertions)}],
      }

    for label, assertion in (
        ("unknown type", {"type": "forbiden_pattern", "pattern": "x"}),
        ("missing pattern", {"type": "required_pattern"}),
        ("empty pattern", {"type": "contains", "pattern": ""}),
    ):
      with self.subTest(label):
        with self.assertRaisesRegex(ValueError, "sample.*turn 1.*assertion"):
          runner._validate_scenario(REPO_ROOT, scenario(assertion))

    for assertion_type in (
        "required_pattern",
        "forbidden_pattern",
        "contains",
        "not_contains",
    ):
      with self.subTest(assertion_type):
        runner._validate_scenario(
            REPO_ROOT, scenario({"type": assertion_type, "pattern": "x"})
        )

  def test_real_repo_dry_run_smoke(self) -> None:
    bundle_bytes, included = runner.build_clean_plugin_bundle(REPO_ROOT)
    with tarfile.open(fileobj=io.BytesIO(bundle_bytes), mode="r:gz") as tar:
      tar_names = set(tar.getnames())

    self.assertEqual(tar_names, set(included))
    self.assertIn("docs/claude.md", tar_names)
    self.assertIn("docs/harnesses.md", tar_names)
    self.assertIn(".claude-plugin/plugin.json", tar_names)
    self.assertFalse(
        any(name.endswith("test_scenarios.yaml") for name in tar_names)
    )
    self.assertFalse(any(name.endswith("TEST.md") for name in tar_names))

    report = runner.run_eval_suite(
        repo_root=REPO_ROOT,
        harness_mode="both",
        dry_run=True,
    )
    scenario_files = runner.load_scenarios(REPO_ROOT)
    expected_count = sum(
        len(data.get("scenarios", [])) for _, data in scenario_files
    )
    self.assertGreaterEqual(len(scenario_files), 9)
    self.assertGreaterEqual(expected_count, 95)
    skills = {r.skill for r in report.results}
    self.assertEqual(len(skills), len(scenario_files))
    self.assertEqual(len(report.results), expected_count * 2)
    self.assertTrue(all(r.passed for r in report.results))

  def test_multiturn_missing_outcome_advisory_and_sanitization(self) -> None:
    assertions = [
        runner.Assertion(type="required_pattern", pattern="MUST_EXIST"),
        runner.Assertion(type="contains", pattern="SUBSTR"),
        runner.Assertion(type="not_contains", pattern="BAD_TOKEN"),
        runner.Assertion(type="invalid_kind", pattern="x"),
    ]
    passed, errors = runner.evaluate_assertions(
        "Has BAD_TOKEN only", assertions
    )
    self.assertFalse(passed)
    self.assertEqual(len(errors), 4)

    ok, ok_errors = runner.evaluate_assertions(
        "MUST_EXIST SUBSTR", assertions[:3]
    )
    self.assertTrue(ok)
    self.assertEqual(ok_errors, [])

    fallback_desc, fallback_rubric = runner.build_outcome_rubric(
        {"scenario_id": "no_desc_case", "description": "", "turns": []}
    )
    self.assertEqual(fallback_desc, "Complete scenario no_desc_case cleanly.")
    self.assertIn(
        "Goal: Complete scenario no_desc_case cleanly.", fallback_rubric
    )

    state = _RunnerMockState()
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), _make_runner_handler(state)
    )
    port = server.server_address[1]
    base_origin = f"http://127.0.0.1:{port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
      with tempfile.TemporaryDirectory() as tmp_dir:
        root = pathlib.Path(tmp_dir) / "repo"
        _create_synthetic_repo(root)
        (root / "plugin.json").write_text("{bad json", encoding="utf-8")
        (root / ".claude-plugin" / "plugin.json").write_text(
            "{bad json", encoding="utf-8"
        )
        self.assertEqual(runner.detect_egm_version(root), "0.0.0-dev")

        _, included = runner.build_clean_plugin_bundle(root)
        self.assertIn("plugin.json", included)

        prompt_text = runner.assemble_system_prompt(
            root,
            {"skill_file": "plugins/egm/skills/egm_sample/SKILL.md"},
        )
        self.assertIn("# Sample Skill", prompt_text)
        with self.assertRaises(FileNotFoundError):
          runner.assemble_system_prompt(root, {"skill_file": "missing.md"})

        (root / "skills" / "egm_sample" / "test_scenarios.yaml").write_text(
            """skill: "egm_sample"
scenarios:
  - scenario_id: "sample_multiturn_case"
    description: "Executes turns sequentially and checks turn-scoped assertions."
    eval_type: "deterministic"
    system_prompt:
      skill_file: "skills/egm_sample/SKILL.md"
    turns:
      - user_input: "Turn 1"
        assertions:
          - type: "contains"
            pattern: "HALT_TURN_1"
          - type: "not_contains"
            pattern: "EXEC_TURN_2"
      - user_input: "Turn 2"
        assertions:
          - type: "contains"
            pattern: "EXEC_TURN_2"
  - scenario_id: "sample_missing_outcome_deterministic"
    description: "Missing span.outcome_evaluation_end must fail closed."
    eval_type: "deterministic"
    system_prompt:
      skill_file: "skills/egm_sample/SKILL.md"
    turns:
      - user_input: "Run deterministic check"
        assertions:
          - type: "contains"
            pattern: "OK_TEXT"
  - scenario_id: "sample_empty_deterministic"
    description: "Terminated deterministic session must fail."
    eval_type: "deterministic"
    system_prompt:
      skill_file: "skills/egm_sample/SKILL.md"
    turns:
      - user_input: "Fail early"
        assertions:
          - type: "forbidden_pattern"
            pattern: "BAD"
  - scenario_id: "sample_needs_revision_case"
    description: "Outcome verdict is needs_revision and must fail."
    eval_type: "llm_judge"
    system_prompt:
      skill_file: "skills/egm_sample/SKILL.md"
    turns:
      - user_input: "Evaluate needs revision case."
        rubric:
          prompt: "Check completeness."
          passing_criteria: "No missing sections."
""",
            encoding="utf-8",
        )

        self.assertEqual(
            runner.load_scenarios(pathlib.Path(tmp_dir) / "none"), []
        )
        with self.assertRaises(FileNotFoundError):
          runner.run_eval_suite(repo_root=root, target_skill="missing_skill")

        client = self._make_client(state, base_origin)
        with self.assertRaises(ValueError):
          runner.run_eval_suite(
              repo_root=root,
              target_scenario="nonexistent_scenario",
              zdr_verified=True,
              client_instance=client,
          )
        self.assertEqual(state.env_payloads, [])

        mt_report = runner.run_eval_suite(
            repo_root=root,
            harness_mode="multiagent",
            target_scenario="sample_multiturn_case",
            zdr_verified=True,
            client_instance=client,
        )
        self.assertTrue(mt_report.results[0].passed)
        self.assertTrue(mt_report.results[0].assertion_passed)

        missing_oe = runner.run_eval_suite(
            repo_root=root,
            harness_mode="multiagent",
            target_scenario="sample_missing_outcome_deterministic",
            zdr_verified=True,
            client_instance=client,
        )
        self.assertEqual(missing_oe.results[0].outcome_verdict, "missing")
        self.assertTrue(missing_oe.results[0].assertion_passed)
        self.assertFalse(missing_oe.results[0].passed)

        empty_report = runner.run_eval_suite(
            repo_root=root,
            harness_mode="multiagent",
            target_scenario="sample_empty_deterministic",
            zdr_verified=True,
            client_instance=client,
        )
        self.assertFalse(empty_report.results[0].passed)

        custom_md = pathlib.Path(tmp_dir) / "custom" / "summary.md"
        orig_client_cls = ma_client.ClaudeManagedAgentsClient
        with (
            mock.patch.dict(
                os.environ, {"GOOGLE_OAUTH_ACCESS_TOKEN": "tok_test_jdoe"}
            ),
            mock.patch.object(
                runner.ma_client,
                "ClaudeManagedAgentsClient",
                side_effect=lambda **kw: orig_client_cls(
                    project_id=kw.get("project_id", "test-project-123"),
                    workspace_id=kw.get("workspace_id"),
                    location=kw.get("location", "global"),
                    base_origin=base_origin,
                    token_provider=lambda: "tok_test_jdoe",
                    sleep_fn=lambda _: None,
                ),
            ),
        ):
          exit_code = runner.main([
              "--repo-root",
              str(root),
              "--harness-mode",
              "multiagent",
              "--project-id",
              "test-project-123",
              "--workspace-id",
              "wrkspc_test01",
              "--zdr-verified",
              "--skill",
              "egm_sample",
              "--scenario",
              "sample_needs_revision_case",
              "--upload-skill",
              "--output-dir",
              str(pathlib.Path(tmp_dir) / "out_live"),
              "--markdown-summary",
              str(custom_md),
          ])
          advisory_code = runner.main([
              "--repo-root",
              str(root),
              "--harness-mode",
              "multiagent",
              "--project-id",
              "test-project-123",
              "--workspace-id",
              "wrkspc_test01",
              "--zdr-verified",
              "--skill",
              "egm_sample",
              "--scenario",
              "sample_needs_revision_case",
              "--advisory",
              "--output-dir",
              str(pathlib.Path(tmp_dir) / "out_adv"),
          ])
        self.assertEqual(exit_code, 1)
        self.assertEqual(advisory_code, 0)
        self.assertTrue(custom_md.is_file())
        self.assertTrue(any("skills" in p for p in state.agent_payloads))
        self.assertTrue(
            any("/v1/skills/" in p for p in state.deleted_paths)
        )

        unsafe_explanation = (
            "<script>alert(1)</script>See ![img](https://evil.example/a.png) "
            "and [click](https://evil.example/b) | pipe "
            + ("A" * 150)
        )
        long_report = runner.EvalRunReport(
            egm_version="1.0.0",
            model="claude-sonnet-4-6",
            effort="high",
            project_id="secret-gcp-project-id",
            workspace_id="wrkspc_test01",
            max_iterations=1,
            dry_run=False,
            timestamp_utc="2026-11-24T00:00:00Z",
            bundle_bytes=10,
            bundle_file_count=1,
            run_id="run-abc-123",
            results=[
                runner.ScenarioEvalResult(
                    scenario_id="long_exp",
                    skill="egm_sample",
                    description="desc",
                    harness_mode="multiagent",
                    eval_type="llm_judge",
                    passed=True,
                    outcome_verdict="satisfied",
                    judge_explanation=unsafe_explanation,
                    assertion_passed=True,
                    final_response="SECRET_FINAL_RESPONSE_TOKEN",
                ),
                runner.ScenarioEvalResult(
                    scenario_id="max_iter_case",
                    skill="egm_sample",
                    description="desc",
                    harness_mode="multiagent",
                    eval_type="llm_judge",
                    passed=False,
                    outcome_verdict="max_iterations_reached",
                    judge_explanation="Hit single-iteration cap.",
                    assertion_passed=True,
                ),
                runner.ScenarioEvalResult(
                    scenario_id="bad_verdict",
                    skill="egm_sample",
                    description="desc",
                    harness_mode="multiagent",
                    eval_type="llm_judge",
                    passed=False,
                    outcome_verdict="evil|[click](https://evil.example/v)",
                    judge_explanation="RAW_JUDGE_TEXT",
                    assertion_passed=False,
                    final_response="RAW_MODEL_TEXT",
                ),
            ],
        )
        rendered = runner.render_markdown_summary(long_report)
        self.assertIn("- **Run ID:** `run-abc-123`", rendered)
        self.assertNotIn("secret-gcp-project-id", rendered)
        self.assertNotIn("claude-sonnet-4-6", rendered)
        self.assertNotIn("Judge Explanation", rendered)
        self.assertNotIn("<script>", rendered)
        self.assertNotIn("https://evil.example", rendered)
        self.assertNotIn("SECRET_FINAL_RESPONSE_TOKEN", rendered)
        self.assertNotIn("RAW_JUDGE_TEXT", rendered)
        self.assertNotIn("RAW_MODEL_TEXT", rendered)
        self.assertIn("| `long_exp` | `multiagent` | `satisfied` |", rendered)
        self.assertIn(
            "| `max_iter_case` | `multiagent` | `max_iterations_reached` |",
            rendered,
        )
        self.assertIn("| `bad_verdict` | `multiagent` | `unknown` |", rendered)
    finally:
      server.shutdown()
      server.server_close()

  def test_concurrency_fault_isolation_and_budget_caps(self) -> None:
    state = _RunnerMockState()
    state.fail_on_session_title = "sample_forbidden_regex_case"
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), _make_runner_handler(state)
    )
    port = server.server_address[1]
    base_origin = f"http://127.0.0.1:{port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
      with tempfile.TemporaryDirectory() as tmp_dir:
        root = pathlib.Path(tmp_dir) / "repo"
        _create_synthetic_repo(root)
        client = self._make_client(state, base_origin)

        parallel_report = runner.run_eval_suite(
            repo_root=root,
            harness_mode="both",
            zdr_verified=True,
            max_parallel=3,
            client_instance=client,
        )
        self.assertEqual(len(parallel_report.results), 6)
        by_key = {
            (r.scenario_id, r.harness_mode): r for r in parallel_report.results
        }
        self.assertTrue(by_key[("sample_pass_case", "multiagent")].passed)
        err_res = by_key[("sample_forbidden_regex_case", "multiagent")]
        self.assertFalse(err_res.passed)
        self.assertEqual(err_res.outcome_verdict, "error")
        self.assertNotIn("secret_tok", err_res.judge_explanation)

        state.fail_on_session_title = None
        capped_sessions = runner.run_eval_suite(
            repo_root=root,
            harness_mode="both",
            zdr_verified=True,
            max_sessions=2,
            client_instance=client,
        )
        self.assertEqual(len(capped_sessions.results), 6)
        skipped_msgs = [
            r.judge_explanation
            for r in capped_sessions.results
            if "session budget exceeded" in r.judge_explanation
        ]
        self.assertEqual(len(skipped_msgs), 4)

        capped_tokens = runner.run_eval_suite(
            repo_root=root,
            harness_mode="both",
            zdr_verified=True,
            max_tokens=100,
            client_instance=client,
        )
        token_skips = [
            r.judge_explanation
            for r in capped_tokens.results
            if "token budget exceeded" in r.judge_explanation
        ]
        self.assertGreaterEqual(len(token_skips), 4)
    finally:
      server.shutdown()
      server.server_close()

  def test_gcs_json_api_upload_in_memory_and_retries(self) -> None:
    state = _RunnerMockState()
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), _make_runner_handler(state)
    )
    port = server.server_address[1]
    base_origin = f"http://127.0.0.1:{port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    upload_tmpl = (
        f"{base_origin}/upload/storage/v1/b/{{bucket}}/o"
        "?uploadType=media&name={object_name}&ifGenerationMatch=0"
    )

    try:
      for bad_bucket in ("", "a", "BAD_UPPER", "gs://bucket/sub", "a..b"):
        with self.assertRaises(ValueError):
          runner.upload_report_to_gcs(
              b"{}",
              bad_bucket,
              "run-1",
              token_provider=lambda: "tok",
              gcs_upload_url_template=upload_tmpl,
          )

      for bad_run_id in ("", "..", "a/b", "bad run"):
        with self.assertRaises(ValueError):
          runner.upload_report_to_gcs(
              b"{}",
              "valid-bucket",
              bad_run_id,
              token_provider=lambda: "tok",
              gcs_upload_url_template=upload_tmpl,
          )

      sleeps: list[float] = []
      state.gcs_queued_statuses = [429, 503]
      gcs_uri = runner.upload_report_to_gcs(
          b'{"ok": true}\n',
          "gs://eval-private-bucket",
          "run-retry-1",
          token_provider=lambda: "tok_gcs_secret",
          gcs_upload_url_template=upload_tmpl,
          sleep_fn=sleeps.append,
      )
      self.assertEqual(
          gcs_uri,
          "gs://eval-private-bucket/managed-agents-eval/run-retry-1/report.json",
      )
      self.assertEqual(sleeps, [1.0, 2.0])

      state.gcs_queued_statuses = [500, 500, 500, 500]
      with self.assertRaises(RuntimeError):
        runner.upload_report_to_gcs(
            b"{}",
            "eval-private-bucket",
            "run-fail-1",
            token_provider=lambda: "tok_gcs_secret",
            gcs_upload_url_template=upload_tmpl,
            sleep_fn=lambda _: None,
        )

      state.gcs_uploads.clear()
      state.gcs_queued_statuses.clear()

      with tempfile.TemporaryDirectory() as tmp_dir:
        root = pathlib.Path(tmp_dir) / "repo"
        out_dir = pathlib.Path(tmp_dir) / "out_gcs"
        _create_synthetic_repo(root)

        call_order: list[str] = []
        orig_client_cls = ma_client.ClaudeManagedAgentsClient
        orig_upload = runner.upload_report_to_gcs

        def _make_mock_client(**kw: Any) -> ma_client.ClaudeManagedAgentsClient:
          return orig_client_cls(
              project_id=kw.get("project_id", "test-project-123"),
              workspace_id=kw.get("workspace_id"),
              location=kw.get("location", "global"),
              base_origin=base_origin,
              token_provider=lambda: "tok_test_jdoe",
              sleep_fn=lambda _: None,
          )

        def _wrapped_upload(
            report_bytes: bytes, bucket: str, run_id: str, **kwargs: Any
        ) -> str:
          del kwargs
          self.assertTrue((out_dir / "summary.md").is_file())
          self.assertFalse((out_dir / "report.json").exists())
          call_order.append("upload")
          return orig_upload(
              report_bytes,
              bucket,
              run_id,
              token_provider=lambda: "tok_test_jdoe",
              gcs_upload_url_template=upload_tmpl,
              sleep_fn=lambda _: None,
          )

        with (
            mock.patch.dict(
                os.environ, {"GOOGLE_OAUTH_ACCESS_TOKEN": "tok_test_jdoe"}
            ),
            mock.patch.object(
                runner.ma_client,
                "ClaudeManagedAgentsClient",
                side_effect=_make_mock_client,
            ),
            mock.patch.object(
                runner, "upload_report_to_gcs", side_effect=_wrapped_upload
            ),
        ):
          exit_code = runner.main([
              "--repo-root",
              str(root),
              "--harness-mode",
              "multiagent",
              "--project-id",
              "test-project-123",
              "--workspace-id",
              "wrkspc_test01",
              "--zdr-verified",
              "--skill",
              "egm_sample",
              "--scenario",
              "sample_pass_case",
              "--run-id",
              "gh-42-1",
              "--gcs-bucket",
              "gs://eval-private-bucket",
              "--output-dir",
              str(out_dir),
          ])
        self.assertEqual(exit_code, 0)
        self.assertEqual(call_order, ["upload"])
        self.assertFalse((out_dir / "report.json").exists())
        self.assertTrue((out_dir / "summary.md").is_file())
        self.assertEqual(len(state.gcs_uploads), 1)
        upload_path, uploaded_report = state.gcs_uploads[0]
        self.assertIn("ifGenerationMatch=0", upload_path)
        self.assertIn(
            "managed-agents-eval%2Fgh-42-1%2Freport.json", upload_path
        )
        self.assertEqual(uploaded_report["run_id"], "gh-42-1")
        first_res = uploaded_report["results"][0]
        self.assertIn("YAGNI", first_res["final_response"])
        self.assertEqual(first_res["judge_explanation"], "All criteria met.")
        self.assertTrue(first_res["trajectory_events"])

        summary_text = (out_dir / "summary.md").read_text(encoding="utf-8")
        self.assertIn("- **Run ID:** `gh-42-1`", summary_text)
        self.assertNotIn("All criteria met.", summary_text)
        self.assertNotIn(first_res["final_response"], summary_text)

        out_keep = pathlib.Path(tmp_dir) / "out_keep"
        with (
            mock.patch.dict(
                os.environ, {"GOOGLE_OAUTH_ACCESS_TOKEN": "tok_test_jdoe"}
            ),
            mock.patch.object(
                runner.ma_client,
                "ClaudeManagedAgentsClient",
                side_effect=_make_mock_client,
            ),
            mock.patch.object(
                runner,
                "upload_report_to_gcs",
                side_effect=lambda b, bkt, rid, **kw: orig_upload(
                    b,
                    bkt,
                    rid,
                    token_provider=lambda: "tok_test_jdoe",
                    gcs_upload_url_template=upload_tmpl,
                    sleep_fn=lambda _: None,
                ),
            ),
        ):
          keep_code = runner.main([
              "--repo-root",
              str(root),
              "--harness-mode",
              "multiagent",
              "--project-id",
              "test-project-123",
              "--workspace-id",
              "wrkspc_test01",
              "--zdr-verified",
              "--skill",
              "egm_sample",
              "--scenario",
              "sample_pass_case",
              "--run-id",
              "gh-42-2",
              "--gcs-bucket",
              "eval-private-bucket",
              "--keep-local-report",
              "--output-dir",
              str(out_keep),
          ])
        self.assertEqual(keep_code, 0)
        self.assertTrue((out_keep / "report.json").is_file())
    finally:
      server.shutdown()
      server.server_close()

  def test_private_gcp_only_ci_boundary(self) -> None:
    workflows_dir = REPO_ROOT / ".github/workflows"
    self.assertFalse((workflows_dir / "managed-agents-eval.yml").exists())
    for wf_path in sorted(workflows_dir.glob("*.yml")):
      text = wf_path.read_text(encoding="utf-8").lower()
      self.assertNotIn("managed_agents_eval", text, str(wf_path))
      self.assertNotIn("claude.googleapis.com", text, str(wf_path))
      self.assertNotIn("anthropic", text, str(wf_path))

  def test_zdr_fail_closed_and_gcs_url_validation(self) -> None:
    token_calls = 0

    def _counting_token() -> str:
      nonlocal token_calls
      token_calls += 1
      return "tok"

    for bad_tmpl in (
        "https://evil.example.com/upload?b={bucket}&o={object_name}",
        "http://storage.googleapis.com/upload?b={bucket}&o={object_name}",
        "https://user:pass@storage.googleapis.com/upload?b={bucket}&o={object_name}",
    ):
      with self.assertRaises(ValueError):
        runner.upload_report_to_gcs(
            b"{}",
            "eval-private-bucket",
            "run-1",
            token_provider=_counting_token,
            gcs_upload_url_template=bad_tmpl,
        )
    self.assertEqual(token_calls, 0)

    mock_client = mock.MagicMock()
    mock_client.get_workspace.side_effect = ma_client.ClaudeApiError(
        404, "not found"
    )
    with self.assertRaises(ma_client.ClaudeApiError):
      runner._verify_zdr_workspace(mock_client, "wrkspc_missing")

    mock_client.reset_mock()
    mock_client.get_workspace.side_effect = None
    mock_client.get_workspace.return_value = {"id": "wrkspc_1"}
    runner._verify_zdr_workspace(mock_client, "wrkspc_1")
    mock_client.get_workspace.assert_called_once_with("wrkspc_1")

    for bad_payload in (
        ["not-a-dict"],
        {},
        {"workspace_id": "wrkspc_1"},
        {"id": "wrkspc_other"},
        {"id": "wrkspc_1", "archived_at": "2026-01-01T00:00:00Z"},
        {"id": "wrkspc_1", "data_retention": True},
        {"id": "wrkspc_1", "data_retention_enabled": True},
        {"id": "wrkspc_1", "zdr_enabled": False},
    ):
      mock_client.reset_mock()
      mock_client.get_workspace.return_value = bad_payload
      with self.assertRaises(RuntimeError):
        runner._verify_zdr_workspace(mock_client, "wrkspc_1")


if __name__ == "__main__":
  unittest.main()
