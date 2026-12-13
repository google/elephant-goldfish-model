# Automated Managed Agents Evaluation Harness

- **Status:** Proposed ([#558](https://github.com/google/elephant-goldfish-model/issues/558), [#559](https://github.com/google/elephant-goldfish-model/issues/559), [#494](https://github.com/google/elephant-goldfish-model/issues/494))
- **Author:** [@n3wth](https://github.com/n3wth)
- **Date:** 2026-11-24 (updated 2026-12-13)

## Problem and scope

The Elephant-Goldfish Model (EGM) repository stores behavioral scenario suites across checked-in `skills/*/test_scenarios.yaml` files (currently 95 scenarios across 9 skill suites). Offline unit tests check scenario structure, not live model behavior. Maintainers need a reproducible harness to run these suites inside isolated Claude Managed Agents sandboxes on Google Cloud without creating public CI signals or leaking raw outputs.

Each `test_scenarios.yaml` entry defines `eval_type` (`deterministic` or `llm_judge`), `system_prompt` (`skill_file` and `rules`), and ordered `turns`. Each turn defines `user_input`, optional `assertions` (`required_pattern`, `forbidden_pattern`, `contains`, `not_contains`), and optional `rubric` criteria (`prompt`, `passing_criteria`).

### Goals

- Package clean plugin archives without evaluation rubrics or symlinks.
- Target Google Cloud Managed Agents (`https://claude.googleapis.com`, `location=global`, `api_version=v1`, `model=claude-sonnet-4-6`) exclusively under Google's Anthropic commercial terms.
- Execute live evaluations privately inside Google Cloud (such as a Cloud Run Job using Application Default Credentials inside the owning Google Cloud project), posting zero public GitHub Actions statuses, checks, artifacts, step summaries, or PR comments referencing Claude.
- Store raw model outputs, judge explanations, assertion errors, and event trajectories privately in Google Cloud Storage (`GCS_EVAL_RESULTS_BUCKET`) via in-memory stdlib JSON API upload (`ifGenerationMatch=0`).
- Perform post-run remote cleanup (`terminate_session`, `delete_session`, `delete_agent`, `delete_environment`, `delete_file`, `delete_skill`) in `try...finally` by default so stateful Managed Agents resources do not linger if ZDR is unavailable on the hosted service.
- Enforce strict grader isolation: score Claude execution on public repo files and synthetic prompts solely for Claude plugin compatibility.
- Validate clean bundling, host allowlisting, prompt assembly, and runner logic via offline unit tests (`tests/unit/test_managed_agents_eval_*.py`) in the standard repository test suite.
- Evaluate `multiagent` coordinator mode and `single-agent` mode from the same scenario suite.
- Pair single-shot outcome grading (`user.define_outcome`, `max_iterations=1`) with deterministic per-turn regex and substring assertions.

### Non-goals

- Do not publish a GitHub Actions workflow, check run, step summary, artifact, or PR comment naming Claude or Managed Agents.
- Do not route requests to direct `api.anthropic.com` endpoints or accept `ANTHROPIC_API_KEY` credentials.
- Do not grade Gemini outputs with the Claude Managed Agents grader, and do not use Claude outputs or judge explanations to train models or optimize Gemini prompts or skills to mimic Claude.
- Do not block pull request merges or release publishing on live evaluation results.
- Do not spend API credits on pull requests.
- Do not add Python runtime dependencies beyond Python standard library and `pyyaml`.

## Clean archive bundling and rubric stripping

The runner builds a deterministic gzipped tar archive in memory before creating cloud resources. It packs top-level `skills/`, `agents/`, `rules/`, `resources/`, and plugin manifest files (`plugin.json`, `.claude-plugin/`, `.plugin/`).

The packager excludes `.git`, `__pycache__`, `.pytest_cache`, `eval_results`, `.DS_Store`, `.pyc` files, and all symlinks. It also strips `test_scenarios.yaml`, `EVAL.txtpb`, and `EVAL.textproto` from mounted bundles and `/v1/skills` uploads. Sandboxed agents cannot inspect grading criteria or expected regex patterns at runtime.

Tar entries sort lexically with zeroed timestamps, zeroed owners, and uniform `0o644` permissions. Both the repository bundle and individual `/v1/skills` uploads enforce a 32 MiB ceiling (`MAX_BUNDLE_BYTES`) before network transfer.

## Google Cloud Managed Agents backend

The client enforces a strict HTTPS host allowlist permitting only `https://claude.googleapis.com` in production (plus loopback `http://127.0.0.1`, `http://localhost`, and `http://[::1]` for local unit tests). The CLI exposes no `--base-origin` override. Organization workspace calls route to `/v1/projects/{project}/locations/global/claudeOrganization/invoke/v1/organizations/workspaces`, and session calls route to `/v1/projects/{project}/locations/global/workspaces/{workspace}/invoke/v1/...`.

### Authentication, APIs, and Zero Data Retention (ZDR)

Private Google Cloud runs (such as a Cloud Run Job or private GCP runner) authenticate with a dedicated service account via Application Default Credentials (`gcloud` or `GOOGLE_OAUTH_ACCESS_TOKEN` / `CLOUDSDK_AUTH_ACCESS_TOKEN_FILE`) inside the owning Google Cloud project without printing token strings.

The host GCP project must enable `claude.googleapis.com`, `anthropic-managed-claude.cloudpartnerservices.goog`, and `storage.googleapis.com`, and grant the runner principal `roles/claude.user` and `roles/storage.objectCreator`. Live runs require an explicit `project_id`, an explicit `workspace_id` (`ANTHROPIC_WORKSPACE_ID` or `ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID`) with no silent `workspaces[0]` fallback, and explicit ZDR preflight verification (`--zdr-verified` / `ANTHROPIC_ZDR_VERIFIED=true`). The runner fails closed if the workspace is archived, if retention is enabled, or unless workspace, user profile, or organization compliance metadata confirms ZDR.

### Private GCS result storage

Full `report.json` payloads (containing `final_response`, `judge_explanation`, `assertion_errors`, and `trajectory_events`) upload directly from memory to `https://storage.googleapis.com/upload/storage/v1/b/{bucket}/o?uploadType=media&name=managed-agents-eval/{run_id}/report.json&ifGenerationMatch=0` using the same OAuth bearer token and retry policy. The target bucket (`GCS_EVAL_RESULTS_BUCKET`) must enable `uniform-bucket-level-access`, set `public-access-prevention=enforced`, restrict read access to authorized repository maintainers, and configure an object lifecycle retention TTL. When GCS upload is active without `--keep-local-report`, `report.json` never touches runner disk.

## Harness parity modes and resource lifecycle

The runner supports `multiagent`, `single-agent`, and `both` harness modes. In `multiagent` mode, agent payloads set `multiagent` to `{"type": "coordinator", "agents": [{"type": "self"}]}`. In `single-agent` mode, the payload omits `multiagent`. Comparing both modes detects regressions in subagent delegation versus single-context execution.

The runner caches and reuses Managed Agents definitions per `(system_prompt, mode)` within a suite run. It executes scenarios with bounded concurrency (`--max-parallel`), isolates per-scenario exceptions so prior results are preserved, and enforces `--max-sessions` and `--max-tokens` budget circuit breakers. A `try...finally` block performs best-effort post-run cleanup (`terminate_session`, `delete_session`, `delete_agent`, `delete_environment`, `delete_file`, `delete_skill`) by default unless `--retain-remote-resources` is passed for local debugging, preventing stateful resources from lingering when ZDR is unavailable on the hosted service.

## Single-shot outcome grading and deterministic assertions

Each live scenario opens a session with a `user.define_outcome` event (`max_iterations=1`) and sequential `user.message` turns. Every scenario runs `user.define_outcome` grading regardless of `eval_type`. Single-shot grading surfaces first-attempt failures without retry coaching. Built-in grading evaluates Claude execution on public repo files and synthetic prompts solely for Claude compatibility, never across Gemini outputs.

`client.create_environment` defaults to `networking.type = "limited"` with `allowed_hosts = []`, `allow_mcp_servers = False`, and `allow_package_managers = False`. The runner enables `allow_package_managers = True` only when `pip_packages` is requested. Agent toolsets set `default_config: {"enabled": false}` and explicitly enable only core file and shell tools (`bash`, `read`, `write`, `edit`, `glob`, `grep`) unless `--enable-web` is set.

The client retries transient HTTP `429` and `5xx` responses with bounded exponential backoff, reads SSE frames up to a 300-second deadline (bounding socket read timeouts to the remaining session deadline) and a 10,000-event ceiling, and rejects premature EOF or `error` frames. After session completion, the runner evaluates each turn response against its `required_pattern`, `forbidden_pattern`, `contains`, and `not_contains` rules (all turns and regex patterns pre-validate during `--dry-run`).

A scenario passes only when `outcome_verdict == "satisfied"` AND every deterministic turn assertion succeeds (missing outcome evaluations fail closed). Sanitized `summary.md` reports omit `judge_explanation`, `final_response`, `project_id`, and `model`, and map `outcome_verdict` through an explicit allowlist (`satisfied`, `unsatisfied`, `needs_revision`, `dry_run`, `error`, `missing`, else `unknown`).

## CI boundary and offline verification

No public GitHub Actions workflow runs Managed Agents or emits checks, statuses, artifacts, step summaries, or comments referencing Claude. Offline unit tests (`tests/unit/test_managed_agents_eval_*.py`) run as part of the standard repository unit test suite to verify bundle rubric exclusion, host allowlisting, session cleanup, GCS JSON API retries, and absence of any public Managed Agents workflow file.

See `tools/managed_agents_eval/README.md` for the full CLI flag, environment variable, Cloud Run Job invocation, and numeric constant reference.

## Alternatives Considered

### Vertex AI base Claude Messages API

- **Pros:** Standard Vertex AI IAM and billing without Managed Agents workspace setup.
- **Cons:** Lacks Anthropic's isolated sandbox container, built-in `agent_toolset_20260401`, subagent `coordinator` parity, and `user.define_outcome` grader.
- **Reason for Rejection:** Rebuilding sandbox tool execution and rubric grading from raw Messages calls duplicates Managed Agents platform primitives.

### Gemini-only behavioral evaluations

- **Pros:** Exercises Gemini CLI harnesses directly.
- **Cons:** Leaves Claude plugin compatibility, Claude toolset parity, and Claude `coordinator` delegation untested.
- **Reason for Rejection:** EGM ships as a Claude plugin; Claude behavioral coverage requires evaluating on Claude Managed Agents alongside separate Gemini harness checks, without cross-optimizing Gemini prompts from Claude outputs.

### Direct `api.anthropic.com` API backend (`ANTHROPIC_API_KEY`)

- **Pros:** Simplifies local runs without GCP project or workspace setup.
- **Cons:** Routes Google-authored repo tests outside Google's Anthropic commercial terms and ZDR controls, requiring extra API key secret management.
- **Reason for Rejection:** Rejected to keep all cloud execution under Google Cloud Managed Agents (`claude.googleapis.com`) commercial and ZDR coverage.

### Private GCP Cloud Run Job vs. Public GitHub Actions

- **Pros of Public GitHub Actions:** Triggers natively on repository pushes and displays run results inside GitHub.
- **Cons of Public GitHub Actions:** Surfaces public GitHub check runs, step summaries, and workflow logs referencing a partner brand (Claude) in a Google repository, and requires WIF credential plumbing to public runners.
- **Reason for Rejection:** Rejected public GitHub Actions execution to honor partner-brand and contract boundaries. Live runs execute privately inside Google Cloud (Cloud Run Job / private GCP runner using ADC), while public CI runs only offline unit tests.

## Risks and Mitigations

- **ZDR / commercial terms and lingering state:** Sending prompts without ZDR or leaving stateful sessions on the hosted service violates retention and hygiene policy. Mitigation: enforce `--zdr-verified` / `ANTHROPIC_ZDR_VERIFIED=true` preflight check, fail closed if workspace metadata indicates `data_retention`, restrict endpoints to `claude.googleapis.com`, and delete sessions, agents, environments, files, and skills in `try...finally` by default.
- **Grader cross-optimization:** Using Claude judge feedback to tune Gemini prompts or evaluate Gemini violates model-isolation rules. Mitigation: scope Managed Agents grading strictly to Claude compatibility on public repo files and synthetic prompts, with zero Gemini evaluation or prompt transfer.
- **Public CI exposure:** Adding a GitHub workflow or check naming Claude violates partner-brand CI boundaries. Mitigation: keep zero GitHub Actions workflows for Managed Agents and enforce the boundary via unit tests.
- **API budget runaway:** Running 95 scenarios in `both` modes (190 sessions) with retries could exceed the `$50–$200/month` budget if triggered repeatedly. Mitigation: run live suites on private GCP schedules/dispatches, reuse agents per `(system_prompt, mode)`, and enforce `--max-sessions` and `--max-tokens` circuit breakers.
- **Execution timeout scaling:** Sequential execution of 190 sessions can exceed 45 minutes. Mitigation: support `--max-parallel=6` with deadline-bounded SSE socket read timeouts.
- **GCS upload failure or raw output leakage:** Failed GCS uploads could lose paid results or leave `report.json` on disk. Mitigation: GCS uploads retry transient failures with backoff, `summary.md` omits raw model/judge text, and `report.json` uploads directly from memory without touching disk when `--gcs-bucket` is active.
