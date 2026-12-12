# EGM Managed Agents Evaluation Harness

This package runs Elephant-Goldfish Model (EGM) behavioral evaluations through Google Cloud Managed Agents (`https://claude.googleapis.com`). It uses Python standard library and `pyyaml` only so the same code runs locally and in GitHub Actions.

For architecture rationale, alternatives considered, and security boundaries, see [the design specification](../../docs/designs/managed_agents_eval.md).

## Architecture Overview

The runner packages the repository into a clean archive without evaluation rubrics, executes scenarios inside isolated sandboxes, and combines single-shot outcome grading (`user.define_outcome`) with deterministic per-turn assertions.

### Backend and Authentication

- **Endpoint (`gcp` only):** Targets `https://claude.googleapis.com` over `/v1/projects/{project}/locations/{location}/workspaces/{workspace}/invoke/v1/...` (`location=global`, `api_version=v1`, `model=claude-sonnet-4-6`). Direct `api.anthropic.com` and `ANTHROPIC_API_KEY` authentication are unsupported.
- **Token resolution:** Checks `CLOUDSDK_AUTH_ACCESS_TOKEN_FILE`, then `GOOGLE_OAUTH_ACCESS_TOKEN`, then `gcloud auth application-default print-access-token` / `gcloud auth print-access-token` without logging secret values.
- **Zero Data Retention (ZDR) gate:** Live runs require `--zdr-verified` or `ANTHROPIC_ZDR_VERIFIED=true` and fail closed if workspace metadata reports `data_retention` enabled.
- **Explicit workspace:** Live runs require `--workspace-id` (`ANTHROPIC_WORKSPACE_ID` or `ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID`) unless `--discover-workspace` is explicitly passed locally.

### Clean Bundle Isolation

`build_clean_plugin_bundle` archives `skills/`, `agents/`, `rules/`, `resources/`, and plugin manifest files (`plugin.json`, `.claude-plugin/`, `.plugin/`) into a deterministic gzipped tarball. It excludes `.git`, `__pycache__`, `eval_results`, `.pytest_cache`, `.DS_Store`, `.pyc` files, symlinks, `test_scenarios.yaml`, `EVAL.txtpb`, and `EVAL.textproto` so sandboxed agents cannot read grading criteria.

### Output Contract (`report.json` vs `summary.md`)

- **`report.json` (private GCS):** Contains `run_id`, `project_id`, `model`, `final_response`, `judge_explanation`, `assertion_errors`, and `trajectory_events`. When `--gcs-bucket` (or `GCS_EVAL_RESULTS_BUCKET`) is set on a live run, the runner uploads `report.json` directly from memory via the GCS JSON API (`ifGenerationMatch=0`) to `gs://<bucket>/managed-agents-eval/<run_id>/report.json` without writing `report.json` to disk (unless `--keep-local-report` is passed).
- **`summary.md` (public CI summary):** Contains only `egm_version`, sanitized `run_id`, `max_iterations`, mode, bundle metrics, aggregate pass/fail counts, and per-scenario rows (`scenario_id`, `harness_mode`, `outcome_verdict`, `assertion_passed`, `total_tokens`, `duration`). It excludes `project_id`, `model`, `judge_explanation`, and `final_response`, and maps `outcome_verdict` through an explicit allowlist: `satisfied`, `unsatisfied`, `needs_revision`, `dry_run`, `error`, `missing` (anything else renders as `unknown`).

## Google Cloud & Bucket Hardening

1. Enable `claude.googleapis.com`, `anthropic-managed-claude.cloudpartnerservices.goog`, and `storage.googleapis.com` in your GCP project.
2. Grant the CI Workload Identity Federation (WIF) service account `roles/claude.user` and `roles/storage.objectCreator`.
3. Provision the private results bucket (`GCS_EVAL_RESULTS_BUCKET`) with uniform bucket-level access, enforced public access prevention, read access restricted to authorized repository maintainers, and an object lifecycle TTL:

```bash
gcloud storage buckets create "gs://${GCS_EVAL_RESULTS_BUCKET}" \
  --project="${GCP_PROJECT_ID}" \
  --location=US \
  --uniform-bucket-level-access \
  --public-access-prevention
```

## CLI Flags and Environment Variables

| CLI Flag | Env Fallback | Default | Description |
| :--- | :--- | :--- | :--- |
| `--repo-root` | — | required | Path to EGM repository root containing `skills/` and `rules/`. |
| `--harness-mode` | — | `both` | `multiagent`, `single-agent`, or `both`. |
| `--project-id` | `GCP_PROJECT_ID` | `""` | GCP project ID hosting `claude.googleapis.com` (required live). |
| `--workspace-id` | `ANTHROPIC_WORKSPACE_ID` / `ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID` | `None` | Anthropic Managed Agents workspace ID (required live unless `--discover-workspace`). |
| `--discover-workspace` | — | `False` | Allow explicit local workspace auto-discovery if workspace ID is unset. |
| `--location` | — | `global` | GCP location for `claude.googleapis.com`. |
| `--model` | — | `claude-sonnet-4-6` | Claude model ID. |
| `--effort` | — | `high` | Reasoning effort (`low`, `medium`, `high`, `xhigh`, `max`). |
| `--max-iterations` | — | `1` | Outcome evaluation iterations (`>= 1`). |
| `--max-parallel` | — | `1` | Concurrent live scenario workers (`>= 1`). |
| `--max-sessions` | — | `None` | Optional live session budget cap (`>= 1`). |
| `--max-tokens` | — | `None` | Optional cumulative token budget cap (`>= 1`). |
| `--skill` | — | `None` | Filter to a single skill directory name. |
| `--scenario` | — | `None` | Filter to a single `scenario_id`. |
| `--egm-version` | — | `None` | Override detected plugin version. |
| `--dry-run` | — | `False` | Validate bundle, prompts, turns, and regexes without API calls. |
| `--zdr-verified` | `ANTHROPIC_ZDR_VERIFIED` | `False` | Confirm Zero Data Retention is active on the GCP workspace (required live). |
| `--enable-web` | — | `False` | Enable `web_fetch` and `web_search` inside the sandbox. |
| `--allowed-hosts` | — | `None` | Comma-separated outbound host allowlist for limited networking. |
| `--upload-skill` | — | `False` | Upload selected skills via `/v1/skills` in addition to bundle mount. |
| `--output-dir` | — | `eval_results` | Output directory for `summary.md` (and local `report.json` when kept). |
| `--markdown-summary` | — | `None` | Custom path for `summary.md`. |
| `--run-id` | — | UTC timestamp + UUID8 | Path-safe run ID matching `^[A-Za-z0-9_.-]+$`. |
| `--gcs-bucket` | `GCS_EVAL_RESULTS_BUCKET` | `None` | Private GCS bucket for `report.json` upload on live runs. |
| `--keep-local-report` | — | `False` | Also write `report.json` locally when uploading to GCS. |
| `--advisory` | — | `False` | Exit `0` after successful execution and GCS upload even on scenario failures. |

### Exit Codes

- `0`: All scenarios passed (or `--advisory` is set with non-empty results and successful GCS upload).
- `1`: One or more scenarios failed (without `--advisory`), no scenarios ran, or live API/GCS upload failed.
- `2`: Invalid CLI flags, invalid `--run-id` / `--gcs-bucket`, missing ZDR/project/workspace config, or malformed `test_scenarios.yaml` prompts/regexes.

## Scenario Schema and Local Verification

Behavioral scenario suites live in `skills/*/test_scenarios.yaml`. See [the testing guide](../../TESTING.md) for local Python setup and scenario conventions.

Run the harness unit tests locally from the repository root:

```bash
python3 -m pytest tests/unit/test_managed_agents_eval_client.py tests/unit/test_managed_agents_eval_runner.py
```

## Constants and Thresholds

| Constant | Value | Rationale |
| :--- | :--- | :--- |
| `DEFAULT_HTTP_TIMEOUT_SECONDS` | `300` | Allows 5 minutes per SSE stream for sandbox tool execution and grading. |
| `_SSE_READ_TIMEOUT_SECONDS` | `30.0` | Caps individual SSE socket reads so stalled streams check the deadline promptly. |
| `MAX_HTTP_RETRIES` | `3` | Bounded exponential backoff retries (`1s`, `2s`, `4s`) for HTTP `429` and `5xx`. |
| `MAX_BUNDLE_BYTES` | `33554432` | Sets a 32 MiB ceiling to block accidental upload of large artifacts to Files/Skills APIs. |
| `MAX_SSE_EVENTS` | `10000` | Caps SSE frames per stream to bound memory on stalled loops. |
| `DEFAULT_MAX_ITERATIONS` | `1` | Enforces single-shot outcome grading so regressions surface without retry coaching. |
| `DEFAULT_MAX_PARALLEL` | `1` | Default sequential execution locally (CI sets `--max-parallel=6`). |
| `DEFAULT_API_VERSION` | `v1` | Targets the stable gateway path instead of older preview paths. |
| `DEFAULT_LOCATION` | `global` | Global routing endpoint required by `claude.googleapis.com`. |
| `DEFAULT_MODEL` | `claude-sonnet-4-6` | Default Claude model ID supported on GCP Managed Agents. |
| `DEFAULT_EFFORT` | `high` | Matches standard interactive EGM reasoning effort during behavioral runs. |

## Usage

### Dry-Run Validation (Offline)

Validate the clean bundle, system prompts, turns, and regex assertions with zero API calls:

```bash
python3 tools/managed_agents_eval/runner.py \
  --repo-root=. \
  --dry-run \
  --output-dir=/tmp/egm_eval_dryrun
```

### Live Run on Google Cloud

```bash
export GCP_PROJECT_ID="your-gcp-project-id"
export ANTHROPIC_WORKSPACE_ID="wrkspc_..."
export GCS_EVAL_RESULTS_BUCKET="your-private-eval-bucket"
export ANTHROPIC_ZDR_VERIFIED="true"
python3 tools/managed_agents_eval/runner.py \
  --repo-root=. \
  --harness-mode=both \
  --max-parallel=6 \
  --run-id="local-$(date -u +%Y%m%dT%H%M%SZ)" \
  --output-dir=/tmp/egm_eval_gcp
```

## GitHub Actions Integration

See [the Managed Agents evaluation workflow](../../.github/workflows/managed-agents-eval.yml). Pull requests run the `dry-run` job with zero secrets and zero WIF access. Live evaluations run only on `push` to `main` and `workflow_dispatch` on `refs/heads/main`, authenticate via WIF (`GCP_WORKLOAD_IDENTITY_PROVIDER`, `GCP_SERVICE_ACCOUNT`, or `GCP_ACCESS_TOKEN` fallback), require `GCP_PROJECT_ID`, `ANTHROPIC_WORKSPACE_ID`, `GCS_EVAL_RESULTS_BUCKET`, and `ANTHROPIC_ZDR_VERIFIED=true`, upload `report.json` directly from memory to private GCS, and never write raw outputs to GitHub Actions artifacts or PR comments.
