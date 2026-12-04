# EGM Antigravity CLI Evaluation Harness

This package runs Elephant-Goldfish Model (EGM) behavioral scenario suites through headless Antigravity CLI (`agy` / `antigravity`). It uses the Python standard library and `pyyaml` only so the same runner executes locally and in GitHub Actions.

## Architecture Overview

Each scenario runs inside a fresh temporary directory with an isolated `HOME` and a clean workspace. The runner reuses scenario loading, deterministic per-turn assertions, rubric synthesis, and Markdown summary formatting from `tools/managed_agents_eval/runner.py`.

For scenarios that assume files already exist, place those files under
`fixtures/<skill>/<scenario_id>/` next to the runner. Their relative paths
become workspace paths for that scenario. Keep evaluation criteria out of fixtures.

### Native Plugin Staging

`stage_antigravity_home` stages the EGM plugin into `<isolated_home>/.gemini/config/plugins/egm/`:

- Copies `plugin.json`, `skills/`, `agents/`, `resources/`, and `rules/` verbatim without modifying agent frontmatter.
- Excludes `test_scenarios.yaml`, `EVAL.txtpb`, `EVAL.textproto`, symlinks, and cache directories.
- Writes `<isolated_home>/.gemini/antigravity-cli/settings.json` with `allowNonWorkspaceAccess` and `experimental.skills` enabled, plus `"modelProvider": "gemini"` when `--backend=gemini-api`.
- Runs a fail-closed check verifying that zero excluded rubric files exist under either the isolated `HOME` or workspace.

### Headless Execution and Multi-Turn Continuity

The runner invokes `agy` (pinned release `1.5.21` from `https://storage.googleapis.com/antigravity-public/antigravity-cli`) with:

- `--dangerously-skip-permissions --print-timeout <timeout>s --output-format stream-json --add-dir <workspace> --model <model> --prompt=<text>` (`stdin=DEVNULL`).
- When a scenario declares its skill, the first turn invokes it with Antigravity's `/egm:<skill>` command and identifies print mode so interactive gates can use plain chat. Follow-up turns retain the scenario's prompts.
- Follow-up turns pass `--resume <conversation_id>` (or `--continue` as fallback) inside the isolated `HOME`.
- NDJSON `stream-json` events are parsed for assistant response text, token usage, tool call counts, and `subagent_call_count`.

### Backends, Isolation, and Grading

- `gemini-api` (default, see `https://antigravity.google/docs/cli/install#using-a-gemini-api-key`): Uses `GEMINI_API_KEY` and strips all GCP/ADC credential environment variables from the CLI subprocess.
- `adc`: Sets `AGY_ADC_AUTH=true`, forwards `GOOGLE_APPLICATION_CREDENTIALS`, and strips all Gemini API key environment variables from the CLI subprocess.

`GeminiRubricGrader` grades scenarios that define a `rubric` block using `gemini-3.1-pro-preview` by default (either `generativelanguage.googleapis.com` or `aiplatform.googleapis.com` via `--judge-backend`). Scenarios with deterministic assertions only skip the judge call.

## Usage

### Dry-Run Validation (Offline)

```bash
python3 tools/antigravity_cli_eval/runner.py \
  --repo-root=. \
  --dry-run \
  --output-dir=/tmp/agy_eval_dry
```

### Live Run with Gemini API Key (`--backend=gemini-api`)

```bash
export GEMINI_API_KEY="..."
python3 tools/antigravity_cli_eval/runner.py \
  --repo-root=. \
  --backend=gemini-api \
  --model=gemini-3-flash-preview \
  --judge-model=gemini-3.1-pro-preview \
  --output-dir=/tmp/agy_eval_live
```

### Live Run with Enterprise ADC (`--backend=adc`)

```bash
python3 tools/antigravity_cli_eval/runner.py \
  --repo-root=. \
  --backend=adc \
  --judge-backend=vertex \
  --project-id=egm-triage-bot-247926 \
  --location=global \
  --model=gemini-3-flash-preview \
  --judge-model=gemini-3.1-pro-preview \
  --output-dir=/tmp/agy_eval_adc
```

## Exit Codes

- `0`: All scenarios passed (or `--dry-run` succeeded).
- `1`: One or more scenarios failed assertions, rubric grading, or CLI execution.
- `2`: Configuration or runtime error.
