# EGM Managed Agents Evaluation Harness

This package runs Elephant-Goldfish Model (EGM) behavioral evaluations through Google Cloud Managed Agents (`https://claude.googleapis.com`). It uses Python standard library and `pyyaml` only so the same code runs locally and inside private Google Cloud jobs.

For architecture rationale, alternatives considered, and security boundaries, see [the design specification](../../docs/designs/managed_agents_eval.md).

## Architecture Overview

The runner packages the repository into a clean archive without evaluation rubrics, executes scenarios inside isolated sandboxes, and combines single-shot outcome grading (`user.define_outcome`) with deterministic per-turn assertions.

### Backend, Authentication, and Isolation Rules

- **Endpoint (`gcp` only):** Targets `https://claude.googleapis.com` over `/v1/projects/{project}/locations/{location}/workspaces/{workspace}/invoke/v1/...` (`location=global`, `api_version=v1`, `model=claude-sonnet-4-6`). Direct `api.anthropic.com` and `ANTHROPIC_API_KEY` authentication are unsupported.
- **Token resolution:** Checks `CLOUDSDK_AUTH_ACCESS_TOKEN_FILE`, then `GOOGLE_OAUTH_ACCESS_TOKEN`, then `gcloud auth application-default print-access-token` / `gcloud auth print-access-token`, and finally the GCE/Cloud Run metadata server (`metadata.google.internal` with `Metadata-Flavor: Google`) without logging secret values.
- **Zero Data Retention (ZDR) and workspace ownership gate:** Live runs require out-of-band ZDR attestation via `--zdr-verified` or `ANTHROPIC_ZDR_VERIFIED=true` confirming GCP project workspace retention and ZDR controls. Preflight queries `GET /v1/organizations/workspaces/{id}` and fails closed if the workspace ID mismatches, `archived_at` is set, or explicit retention-enabled flags (`data_retention`, `data_retention_enabled`, or `zdr_enabled=False`) appear.
- **Explicit workspace:** Live runs require `--workspace-id` (`ANTHROPIC_WORKSPACE_ID` or `ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID`) unless `--discover-workspace` is explicitly passed locally.
- **Post-run remote deletion:** As defense-in-depth alongside verified ZDR/retention policy, `try...finally` teardown calls `terminate_session`, `delete_session`, `delete_agent`, `delete_skill`, `delete_file`, and `delete_environment` by default so stateful resources do not linger on the hosted service (pass `--retain-remote-resources` only for local debugging).
- **Grader isolation:** The built-in grader (`user.define_outcome`) evaluates Claude execution on public repo files and synthetic prompts solely for Claude compatibility. Never use it to grade Gemini outputs, and never use Claude outputs or judge explanations to train models or optimize Gemini prompts or skills to mimic Claude.

### Clean Bundle Isolation

`build_clean_plugin_bundle` reuses `scripts/pack_plugin.py` (`SHARED + HOST["claude"]`, including `docs/claude.md` and `docs/harnesses.md`) to archive runtime plugin assets into a deterministic gzipped tarball. It excludes `test_scenarios.yaml`, `TEST.md`, `.DS_Store`, `.git`, `__pycache__`, `.pytest_cache`, `eval_results`, `.pyc` files, and symlinks so sandboxed agents cannot read grading criteria or escape the repository root.

### Output Contract (`report.json` vs `summary.md`)

- **`report.json` (private GCS):** Contains `run_id`, `project_id`, `model`, `final_response`, `judge_explanation`, `assertion_errors`, and `trajectory_events`. When `--gcs-bucket` (or `GCS_EVAL_RESULTS_BUCKET`) is set on a live run, the runner uploads `report.json` directly from memory via the GCS JSON API (`ifGenerationMatch=0`) to `gs://<bucket>/managed-agents-eval/<run_id>/report.json` without writing `report.json` to disk (unless `--keep-local-report` is passed).
- **`summary.md` (sanitized summary):** Contains only `egm_version`, sanitized `run_id`, `max_iterations`, mode, bundle metrics, aggregate pass/fail counts, and per-scenario rows (`scenario_id`, `harness_mode`, `outcome_verdict`, `assertion_passed`, `total_tokens`, `duration`). It excludes `project_id`, `model`, `judge_explanation`, and `final_response`, and maps `outcome_verdict` through an explicit allowlist: `satisfied`, `unsatisfied`, `needs_revision`, `max_iterations_reached`, `dry_run`, `error`, `missing` (anything else renders as `unknown`).

## Google Cloud & Bucket Hardening

1. Enable `claude.googleapis.com`, `anthropic-managed-claude.cloudpartnerservices.goog`, and `storage.googleapis.com` in your GCP project.
2. Grant the private runner service account `roles/claude.user` and `roles/storage.objectCreator`.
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
| `--repo-root` | — | required | Path to EGM repository root containing `skills/` and `resources/`. |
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
| `--zdr-verified` | `ANTHROPIC_ZDR_VERIFIED` | `False` | Confirm GCP project workspace retention and ZDR controls before live runs (required live). |
| `--retain-remote-resources` | — | `False` | Skip post-run remote deletion of sessions, agents, environments, and files (local debugging only). |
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
| `MAX_HTTP_RETRIES` | `3` | Bounded exponential backoff retries (`1s`, `2s`, `4s`) for HTTP `429` and `5xx`. |
| `MAX_BUNDLE_BYTES` | `33554432` | Sets a 32 MiB ceiling to block accidental upload of large artifacts to Files/Skills APIs. |
| `MAX_SSE_EVENTS` | `10000` | Caps SSE frames per stream to bound memory on stalled loops. |
| `DEFAULT_MAX_ITERATIONS` | `1` | Enforces single-shot outcome grading so regressions surface without retry coaching. |
| `DEFAULT_MAX_PARALLEL` | `1` | Default sequential execution locally (private GCP jobs set `--max-parallel=6`). |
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

## Private Google Cloud Execution

Live evaluations run exclusively inside the owning Google Cloud project (for example, as a Cloud Run Job using Application Default Credentials via an attached service account) and post zero public GitHub Actions workflows, checks, artifacts, step summaries, or PR comments reporting live eval verdicts.

Example Cloud Run Job invocation using ADC (`gcloud auth application-default` metadata server token):

```bash
gcloud run jobs execute egm-managed-agents-eval \
  --project="${GCP_PROJECT_ID}" \
  --region=us-central1 \
  --args="--repo-root=/workspace,--harness-mode=both,--max-parallel=6,--max-sessions=200,--zdr-verified,--gcs-bucket=${GCS_EVAL_RESULTS_BUCKET},--advisory"
```

As defense-in-depth alongside verified ZDR/retention policy, default execution deletes remote sessions, agents, environments, bundles, and skills in `try...finally` and uploads `report.json` directly from memory to private GCS (`--retain-remote-resources` is reserved for local debugging only).
