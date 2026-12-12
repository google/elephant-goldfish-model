# Automated Managed Agents Evaluation Harness

- **Status:** Proposed ([#558](https://github.com/google/elephant-goldfish-model/issues/558), [#559](https://github.com/google/elephant-goldfish-model/issues/559), [#494](https://github.com/google/elephant-goldfish-model/issues/494))
- **Author:** [@n3wth](https://github.com/n3wth)
- **Date:** 2026-11-24 (updated 2026-12-12)

## Problem and scope

The Elephant-Goldfish Model (EGM) repository stores behavioral scenario suites across checked-in `skills/*/test_scenarios.yaml` files (currently 95 scenarios across 9 skill suites). Offline unit tests check scenario structure, not live model behavior. Maintainers need a reproducible harness to run these suites inside isolated Claude Managed Agents sandboxes on Google Cloud.

Each `test_scenarios.yaml` entry defines `eval_type` (`deterministic` or `llm_judge`), `system_prompt` (`skill_file` and `rules`), and ordered `turns`. Each turn defines `user_input`, optional `assertions` (`required_pattern`, `forbidden_pattern`, `contains`, `not_contains`), and optional `rubric` criteria (`prompt`, `passing_criteria`).

### Goals

- Package clean plugin archives without evaluation rubrics or symlinks.
- Target Google Cloud Managed Agents (`https://claude.googleapis.com`, `location=global`, `api_version=v1`, `model=claude-sonnet-4-6`) exclusively under Google's Anthropic commercial terms.
- Store raw model outputs, judge explanations, assertion errors, and event trajectories privately in Google Cloud Storage (`GCS_EVAL_RESULTS_BUCKET`) via in-memory stdlib JSON API upload (`ifGenerationMatch=0`).
- Limit public `GITHUB_STEP_SUMMARY` output to aggregate pass/fail counts, sanitized `run_id`, and allowlisted pass/fail status without `project_id`, `model`, `judge_explanation`, or `final_response`.
- Run offline bundle, prompt, turn, and regex validation (`--dry-run`) on every pull request with zero secrets, zero Workload Identity Federation (WIF), and zero API spend.
- Execute live advisory evaluations only on `push` to `main` and maintainer-triggered `workflow_dispatch` on `refs/heads/main`.
- Evaluate `multiagent` coordinator mode and `single-agent` mode from the same scenario suite.
- Pair single-shot outcome grading (`user.define_outcome`, `max_iterations=1`) with deterministic per-turn regex and substring assertions.

### Non-goals

- Do not route requests to direct `api.anthropic.com` endpoints or accept `ANTHROPIC_API_KEY` credentials.
- Do not upload raw model outputs, judge explanations, or trajectories via `actions/upload-artifact` or `actions/download-artifact`.
- Do not run a pull request `comment` job (`pull-requests: write`) or expose model/judge text in pull request comments or workflow logs.
- Do not block pull request merges or release publishing on live evaluation results. Live runs remain advisory.
- Do not spend API credits on pull requests (same-repo or forked).
- Do not add Python runtime dependencies beyond Python standard library and `pyyaml`.

## Clean archive bundling and rubric stripping

The runner builds a deterministic gzipped tar archive in memory before creating cloud resources. It packs top-level `skills/`, `agents/`, `rules/`, `resources/`, and plugin manifest files (`plugin.json`, `.claude-plugin/`, `.plugin/`).

The packager excludes `.git`, `__pycache__`, `.pytest_cache`, `eval_results`, `.DS_Store`, `.pyc` files, and all symlinks. It also strips `test_scenarios.yaml`, `EVAL.txtpb`, and `EVAL.textproto` from mounted bundles and `/v1/skills` uploads. Sandboxed agents cannot inspect grading criteria or expected regex patterns at runtime.

Tar entries sort lexically with zeroed timestamps, zeroed owners, and uniform `0o644` permissions. Both the repository bundle and individual `/v1/skills` uploads enforce a 32 MiB ceiling (`MAX_BUNDLE_BYTES`) before network transfer.

## Google Cloud Managed Agents backend

The client enforces a strict HTTPS host allowlist permitting only `https://claude.googleapis.com` in production (plus loopback `http://127.0.0.1`, `http://localhost`, and `http://[::1]` for local unit tests). The CLI exposes no `--base-origin` override. Organization workspace calls route to `/v1/projects/{project}/locations/global/claudeOrganization/invoke/v1/organizations/workspaces`, and session calls route to `/v1/projects/{project}/locations/global/workspaces/{workspace}/invoke/v1/...`.

### Authentication, APIs, and Zero Data Retention (ZDR)

CI live runs authenticate via Workload Identity Federation (`google-github-actions/auth` v3 with `GCP_WORKLOAD_IDENTITY_PROVIDER` and `GCP_SERVICE_ACCOUNT`, scoping `id-token: write` to the `live-eval` job only) or a fallback `GCP_ACCESS_TOKEN` secret. Local runs resolve bearer tokens from `CLOUDSDK_AUTH_ACCESS_TOKEN_FILE`, `GOOGLE_OAUTH_ACCESS_TOKEN`, or `gcloud` CLI output without printing token strings.

The host GCP project must enable `claude.googleapis.com`, `anthropic-managed-claude.cloudpartnerservices.goog`, and `storage.googleapis.com`, and grant the runner principal `roles/claude.user` and `roles/storage.objectCreator`. Live runs require an explicit `project_id`, an explicit `workspace_id` (`ANTHROPIC_WORKSPACE_ID` or `ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID`) with no silent `workspaces[0]` fallback, and explicit ZDR preflight verification (`--zdr-verified` / `ANTHROPIC_ZDR_VERIFIED=true`). If workspace metadata reports `data_retention` enabled, the runner fails closed.

### Private GCS result storage

Full `report.json` payloads (containing `final_response`, `judge_explanation`, `assertion_errors`, and `trajectory_events`) upload directly from memory to `https://storage.googleapis.com/upload/storage/v1/b/{bucket}/o?uploadType=media&name=managed-agents-eval/{run_id}/report.json&ifGenerationMatch=0` using the same OAuth bearer token and retry policy. The target bucket (`GCS_EVAL_RESULTS_BUCKET`) must enable `uniform-bucket-level-access`, set `public-access-prevention=enforced`, restrict read access to authorized repository maintainers, and configure an object lifecycle retention TTL. When GCS upload is active in CI, `report.json` never touches runner disk.

## Harness parity modes and resource lifecycle

The runner supports `multiagent`, `single-agent`, and `both` harness modes. In `multiagent` mode, agent payloads set `multiagent` to `{"type": "coordinator", "agents": [{"type": "self"}]}`. In `single-agent` mode, the payload omits `multiagent`. Comparing both modes detects regressions in subagent delegation versus single-context execution.

The runner caches and reuses Managed Agents definitions per `(system_prompt, mode)` within a suite run. It executes scenarios with bounded concurrency (`--max-parallel`), isolates per-scenario exceptions so prior results are preserved, and enforces `--max-sessions` and `--max-tokens` budget circuit breakers. A `try...finally` block performs best-effort cleanup across created sessions, agents, environments, uploaded bundles, and uploaded skills.

## Single-shot outcome grading and deterministic assertions

Each live scenario opens a session with a `user.define_outcome` event (`max_iterations=1`) and sequential `user.message` turns. Every scenario runs `user.define_outcome` grading regardless of `eval_type`. Single-shot grading surfaces first-attempt failures without retry coaching.

`client.create_environment` defaults to `networking.type = "limited"` with `allowed_hosts = []`, `allow_mcp_servers = False`, and `allow_package_managers = False`. The runner enables `allow_package_managers = True` only when `pip_packages` is requested. Agent toolsets set `default_config: {"enabled": false}` and explicitly enable only core file and shell tools (`bash`, `read`, `write`, `edit`, `glob`, `grep`) unless `--enable-web` is set.

The client retries transient HTTP `429` and `5xx` responses with bounded exponential backoff, reads SSE frames up to a 300-second deadline (capping per-read socket timeout to 30 seconds) and a 10,000-event ceiling, and rejects premature EOF or `error` frames. After session completion, the runner evaluates each turn response against its `required_pattern`, `forbidden_pattern`, `contains`, and `not_contains` rules (all turns and regex patterns pre-validate during `--dry-run`).

A scenario passes only when `outcome_verdict == "satisfied"` AND every deterministic turn assertion succeeds (missing outcome evaluations fail closed). Public `summary.md` omits `judge_explanation`, `final_response`, `project_id`, and `model`, and maps `outcome_verdict` through an explicit allowlist (`satisfied`, `unsatisfied`, `needs_revision`, `dry_run`, `error`, `missing`, else `unknown`).

## Workflow security boundaries

The GitHub Actions workflow sets top-level `permissions: contents: read`, pins every action to a 40-hex commit SHA, disables `persist-credentials` on checkout, and splits execution into two jobs:

- **`dry-run` (pull requests):** Runs with zero secrets, zero WIF permissions, and `--dry-run`, validating bundles, prompts, turns, and regexes and writing sanitized `summary.md` to `GITHUB_STEP_SUMMARY`.
- **`live-eval` (`push` to `main` and `workflow_dispatch` on `refs/heads/main`):** Requests `id-token: write`, authenticates via WIF (or `GCP_ACCESS_TOKEN` fallback), verifies ZDR and all required configuration (`GCP_PROJECT_ID`, `ANTHROPIC_WORKSPACE_ID`, `GCS_EVAL_RESULTS_BUCKET`, `ANTHROPIC_ZDR_VERIFIED=true`), or falls back cleanly to `--dry-run` when unconfigured.

See `tools/managed_agents_eval/README.md` for the full CLI flag, environment variable, and numeric constant reference.

## Alternatives Considered

### Vertex AI base Claude Messages API

- **Pros:** Standard Vertex AI IAM and billing without Managed Agents workspace setup.
- **Cons:** Lacks Anthropic's isolated sandbox container, built-in `agent_toolset_20260401`, subagent `coordinator` parity, and `user.define_outcome` grader.
- **Reason for Rejection:** Rebuilding sandbox tool execution and rubric grading from raw Messages calls duplicates Managed Agents platform primitives.

### Gemini-only behavioral evaluations

- **Pros:** Exercises Gemini CLI harnesses directly.
- **Cons:** Leaves Claude plugin compatibility, Claude toolset parity, and Claude `coordinator` delegation untested.
- **Reason for Rejection:** EGM ships as a Claude plugin; Claude behavioral coverage requires evaluating on Claude Managed Agents alongside separate Gemini harness checks.

### Direct `api.anthropic.com` API backend (`ANTHROPIC_API_KEY`)

- **Pros:** Simplifies local runs without GCP project or workspace setup.
- **Cons:** Routes Google-authored repo tests outside Google's Anthropic commercial terms and ZDR controls, requiring extra API key secret management.
- **Reason for Rejection:** Rejected to keep all cloud execution under Google Cloud Managed Agents (`claude.googleapis.com`) commercial and ZDR coverage.

### Static service-account JSON key vs. Workload Identity Federation

- **Pros:** Static token or JSON secret works across any CI trigger without OIDC pool setup.
- **Cons:** Long-lived credentials increase blast radius and rotation toil compared with short-lived OIDC tokens scoped to `refs/heads/main`.
- **Reason for Rejection:** Prefer WIF (`google-github-actions/auth` v3) bound to `refs/heads/main`, keeping `GCP_ACCESS_TOKEN` only as an optional fallback.

### Live evaluation on pull requests vs. `--dry-run` only

- **Pros:** Surfaces behavioral regressions before merge.
- **Cons:** Exposes cloud credentials or WIF triggers to unmerged PR branches, adds API cost per push, and slows PR feedback by 20–45 minutes.
- **Reason for Rejection:** Pull requests run offline `--dry-run` checks only; live runs execute post-merge on `main` and on manual maintainer dispatch.

### PR summary comment job vs. `GITHUB_STEP_SUMMARY` only

- **Pros:** Places summary tables directly on pull request threads.
- **Cons:** Requires `pull-requests: write`, cross-job artifact passing, and extra comment management logic when `GITHUB_STEP_SUMMARY` already displays `--dry-run` results.
- **Reason for Rejection:** Omitted `comment` job and artifact upload/download steps to minimize workflow permissions and surface area.

### Private Cloud Build execution

- **Pros:** Keeps execution logs and outputs completely inside Google Cloud.
- **Cons:** Separates workflow triggers and step summaries from GitHub Actions where all other EGM CI checks live.
- **Reason for Rejection:** Running in GitHub Actions with `refs/heads/main`-only live triggers, memory-only GCS uploads, and sanitized `GITHUB_STEP_SUMMARY` meets privacy bounds without splitting CI control planes.

## Risks and Mitigations

- **ZDR / commercial terms enforcement:** Sending prompts without ZDR enabled violates retention policy. Mitigation: enforce `--zdr-verified` / `ANTHROPIC_ZDR_VERIFIED=true` preflight check, fail closed if workspace metadata indicates `data_retention`, and restrict endpoints to `claude.googleapis.com`.
- **API budget runaway:** Running 95 scenarios in `both` modes (190 sessions) with retries could exceed the `$50–$200/month` budget if triggered repeatedly. Mitigation: live triggers run only on `push` to `main` (path-filtered) and manual `workflow_dispatch`, reuse agents per `(system_prompt, mode)`, and enforce `--max-sessions` and `--max-tokens` circuit breakers.
- **CI timeout scaling:** Sequential execution of 190 sessions can exceed 45 minutes. Mitigation: default `live-eval` uses `--max-parallel=6` with bounded 30-second SSE socket read timeouts and a 45-minute job timeout.
- **Cloud resource leaks:** Interrupted runs could orphan sessions, agents, environments, or uploaded files. Mitigation: `try...finally` teardown deletes created sessions, agents, environments, bundles, and uploaded skills best-effort on both success and failure.
- **GCS upload failure or raw output leakage:** Failed GCS uploads could lose paid results or expose local `report.json`. Mitigation: GCS uploads retry transient failures with backoff, `summary.md` writes before upload and omits raw model/judge text, CI never creates `report.json` on disk when uploading to GCS, and `actions/upload-artifact` is never used.
