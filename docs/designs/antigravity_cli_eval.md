# Automated Antigravity CLI Headless Evaluation Harness

Status: Proposed.
Author: @n3wth. Date: 2026-12-03.

## Problem and scope

The repository stores 71 behavioral scenarios across eight `skills/egm-*/test_scenarios.yaml` files. Offline unit tests check scenario structure, not live model behavior. Maintainers need a reproducible harness to run these suites headlessly with Antigravity CLI (`agy`).

### Goals

- Stage clean, rubric-free plugin copies for native Antigravity CLI discovery.
- Exercise all eight EGM skills and all ten Goldfish subagent personas.
- Support both Gemini API (`gemini-api`, default) and enterprise ADC (`adc`) backends.
- Reuse scenario loading, deterministic assertions, and rubric synthesis from `tools/managed_agents_eval/runner.py`.
- Run offline staging and rubric-exclusion checks (`--dry-run`) on every pull request without live API spend.

### Non-goals

- Do not block pull request merges or release publishing on live evaluation results. Live runs remain advisory.
- Do not spend API credits on pull requests opened from forks.
- Do not add Python runtime dependencies beyond Python standard library and `pyyaml`.

## Clean plugin staging and rubric stripping

Each scenario runs with an isolated `HOME` directory and an empty temporary workspace. Isolating `HOME` prevents `agy` from loading host user plugins, MCP servers, or unrelated conversations.

The stager copies `plugin.json`, `skills/`, `agents/`, and `resources/` into `<isolated_home>/.gemini/config/plugins/egm/`. Antigravity CLI natively discovers all eight skills and all ten Goldfish subagents without frontmatter modifications. It writes `<isolated_home>/.gemini/antigravity-cli/settings.json` with `allowNonWorkspaceAccess` and `experimental.skills` enabled.

The stager excludes `.git`, `__pycache__`, `.pytest_cache`, `eval_results`, and `.pyc` files. It strips `test_scenarios.yaml`, `EVAL.txtpb`, and `EVAL.textproto` from every staged directory. Before executing `agy`, a fail-closed check asserts zero rubric files exist under `<isolated_home>` or `<workspace>`.

## Dual authentication backends

The harness supports two public Antigravity CLI headless authentication modes and isolates their credentials strictly.

### Gemini API backend (`gemini-api`, default)

The `gemini-api` backend uses `GEMINI_API_KEY` and writes `"modelProvider": "gemini"` in `settings.json`. It follows the [Antigravity CLI Gemini API key guide](https://antigravity.google/docs/cli/install#using-a-gemini-api-key). Before launching subprocesses, the harness strips `AGY_ADC_AUTH`, `GOOGLE_APPLICATION_CREDENTIALS`, `GOOGLE_GENAI_USE_VERTEXAI`, `GOOGLE_CLOUD_PROJECT`, and `GOOGLE_CLOUD_LOCATION`.

### Enterprise ADC backend (`adc`, optional)

The `adc` backend sets `AGY_ADC_AUTH=true` and forwards `GOOGLE_APPLICATION_CREDENTIALS` without `"modelProvider": "gemini"`. It follows the [Antigravity CLI enterprise ADC guide](https://antigravity.google/docs/enterprise#application-default-credentials-adc-in-antigravity-cli). Before launching subprocesses, the harness strips `GEMINI_API_KEY`, `GOOGLE_API_KEY`, and `GOOGLE_GEMINI_BASE_URL`.

## Headless multi-turn invocation and subagent tracking

The runner invokes a pinned Antigravity CLI (`agy`) v1.5.21 binary. Turn 1 passes `--dangerously-skip-permissions`, `--print-timeout`, `--output-format stream-json`, `--add-dir`, `--model`, and `--prompt` with `stdin` closed.

Follow-up turns pass `--resume <conversation_id>` extracted from the Turn 1 result event, falling back to `--continue`. The runner parses NDJSON stream events to record assistant text, token usage, tool calls, and `subagent_call_count`. Scenarios with empty turn lists fail cleanly as errors.

Scenarios execute concurrently through a bounded worker pool (`--max-parallel`, default `4`).

## Rubric grading and deterministic assertions

The runner imports scenario loading, assertion evaluation, rubric synthesis, and Markdown summary rendering from `tools/managed_agents_eval/runner.py`. Both evaluation lanes enforce identical `required_pattern`, `forbidden_pattern`, `contains`, and `not_contains` rules across all 71 scenarios.

For scenarios with a `rubric` block, `tools/antigravity_cli_eval/grader.py` calls Gemini (`gemini-3.1-pro-preview` by default) using Python standard library HTTP requests. With `--judge-backend=auto`, the grader targets `generativelanguage.googleapis.com` for `gemini-api` runs and `aiplatform.googleapis.com` (`global` endpoint) for `adc` runs. It caches ADC tokens safely across worker threads, strips code fences, and requires a `satisfied` or `unsatisfied` JSON verdict.

Scenarios without a `rubric` block skip the judge call and pass from deterministic assertions alone. A scenario with a rubric passes only when both assertions and the outcome verdict succeed.

## Workflow security boundaries

The GitHub Actions workflow sets top-level `permissions: contents: read`. Every action uses a full commit SHA, and checkout steps set `persist-credentials: false`. Every job defines an explicit `timeout-minutes` ceiling.

The workflow downloads pinned Antigravity CLI v1.5.21 from `storage.googleapis.com` and verifies its SHA-512 checksum before extraction. Trusted runs validate inputs against allowlist regexes, unset cross-backend secret environment variables, and clean up `0600` temporary credential files on exit.

Pull requests from forks and unconfigured repositories automatically run in `--dry-run` mode with zero secret access. Optional pull request summary comments run in a separate checkout-free job with `pull-requests: write` using the `<!-- egm-antigravity-cli-eval -->` marker.

## Numeric constants rationale

| Constant | Value | Rationale |
| :--- | :--- | :--- |
| `ANTIGRAVITY_CLI_VERSION` | `1.5.21` | Pins binary flags, plugin discovery, and stream-JSON output schema. |
| `DEFAULT_MODEL` | `gemini-3-flash-preview` | Balances latency and cost for multi-turn behavioral suite execution. |
| `DEFAULT_JUDGE_MODEL` | `gemini-3.1-pro-preview` | Provides strong reasoning reliability for structured rubric grading. |
| `DEFAULT_TURN_TIMEOUT_SECONDS` | `180` | Bounds stalled CLI turns while allowing subagent fan-out to finish. |
| `DEFAULT_MAX_PARALLEL` | `4` | Keeps full-suite wall time practical without exhausting API rate limits. |
| `DEFAULT_LOCATION` | `global` | Routes Vertex AI judge calls through the default global endpoint. |
