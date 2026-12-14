# Automated Managed Agents Evaluation Harness

- **Status:** Proposed ([#558](https://github.com/google/elephant-goldfish-model/issues/558), [#559](https://github.com/google/elephant-goldfish-model/issues/559), [#494](https://github.com/google/elephant-goldfish-model/issues/494))
- **Author:** [@n3wth](https://github.com/n3wth)
- **Date:** 2026-11-24 (updated 2026-12-14)

## Problem and scope

The Elephant-Goldfish Model (EGM) repository stores behavioral scenario suites across checked-in `skills/*/test_scenarios.yaml` files (currently 95 scenarios across 9 skill suites). Offline unit tests check scenario structure, not live model behavior. Maintainers need a reproducible harness to run these suites inside isolated Managed Agents sandboxes on Google Cloud without creating public live-eval CI signals or leaking raw outputs.

Each `test_scenarios.yaml` entry defines `eval_type` (`deterministic` or `llm_judge`), `system_prompt` (`skill_file` and `rules`), and ordered `turns`. Each turn defines `user_input`, optional `assertions` (`required_pattern`, `forbidden_pattern`, `contains`, `not_contains`), and optional `rubric` criteria (`prompt`, `passing_criteria`). Currently, all 95 checked-in scenarios use `eval_type: deterministic` with assertions and omit `turn.rubric`.

### Goals

- Reuse `scripts/pack_plugin.py` `claude` target selection to package clean plugin archives without evaluation rubrics, `TEST.md` files, or symlinks.
- Target Google Cloud Managed Agents (`https://claude.googleapis.com`, `location=global`, `api_version=v1`, Stage 2 default pin `model=claude-sonnet-4-6`, overrideable via `--model`) exclusively under the owning GCP project's IAM, billing, and workspace retention controls, with zero hardcoded project IDs or secrets in the repository.
- Execute live evaluations privately inside Google Cloud (such as a Cloud Run Job using Application Default Credentials inside the owning GCP project), posting zero live-eval GitHub Actions workflows, dedicated check runs, artifacts, step summaries, or PR comments.
- Store raw model outputs, judge explanations, assertion errors, and event trajectories privately in Google Cloud Storage (`GCS_EVAL_RESULTS_BUCKET`) via in-memory stdlib JSON API upload (`ifGenerationMatch=0`).
- Require explicit out-of-band ZDR attestation (`--zdr-verified` / `ANTHROPIC_ZDR_VERIFIED=true`), verify active matching workspace metadata via `GET /v1/organizations/workspaces/{id}` failing closed on archived workspaces, mismatched IDs, or retention-enabled overrides before any session starts, and perform post-run remote cleanup (`terminate_session`, `delete_session`, `delete_agent`, `delete_environment`, `delete_file`, `delete_skill`) in `try...finally` as defense-in-depth so stateful Managed Agents resources do not linger.
- Enforce strict grader isolation: score Claude execution on public repo files and synthetic prompts solely for plugin compatibility.
- Validate clean bundling, host allowlisting, ADC/GCS helpers, prompt assembly, and runner logic via credential-free offline unit tests (`tests/unit/test_managed_agents_eval_*.py`) in the standard repository `Tests` workflow.
- Evaluate `multiagent` coordinator parity mode and `single-agent` mode from the same scenario suite.
- Pair single-shot outcome grading (`user.define_outcome`, `max_iterations=1`) with deterministic per-turn regex and substring assertions.

### Non-goals

- Do not publish a live evaluation GitHub Actions workflow, dedicated provider check run, live score step summary, trace artifact, or PR comment naming live eval results (offline credential-free unit tests in `tests/unit/` remain allowed inside the standard `Tests` workflow, matching existing offline coverage such as `test_claude_traces.py` and `test_packaging.py`).
- Do not route requests to direct `api.anthropic.com` endpoints or accept `ANTHROPIC_API_KEY` credentials.
- Do not grade Gemini outputs with the Claude Managed Agents grader, and do not use Claude outputs or judge explanations to train models or optimize Gemini prompts or skills to mimic Claude.
- Do not replace #558's released-ZIP checksum/provenance comparisons or native CLI `omitClaudeMd: true` host isolation probes.
- Do not block pull request merges or release publishing on live evaluation results.
- Do not spend API credits on pull requests.
- Do not add Python runtime dependencies beyond Python standard library and `pyyaml`.

## Clean archive bundling and rubric stripping

The runner builds a deterministic gzipped tar archive in memory before creating cloud resources. It reuses `scripts/pack_plugin.py`'s `claude` target file selection (`SHARED + HOST["claude"]`), keeping the sandbox bundle identical to packaged plugin distributions (`plugin.json`, `LICENSE`, `README.md`, `skills/*/SKILL.md`, `skills/*/agents/openai.yaml`, `skills/*/assets/`, `skills/*/references/`, `agents/*.md`, `resources/*.md`, `resources/document_standards/*.md`, the documented guide pages `docs/index.md`, `docs/getting_started.md`, `docs/harnesses.md`, `docs/claude.md`, `docs/codex.md`, `docs/faq.md`, `docs/privacy.md`, and `docs/releases.md`, `assets/`, `docs/assets/`, and `.claude-plugin/` manifests, icon, and agents).

Because bundling selects runtime patterns from `scripts/pack_plugin.py` and applies an explicit exclusion filter, `.git`, `__pycache__`, `.pytest_cache`, `eval_results`, `.DS_Store`, `.pyc` files, `skills/*/test_scenarios.yaml`, `skills/*/TEST.md`, and all symlinks or paths escaping the repo root are excluded from both mounted bundles and `/v1/skills` uploads. Sandboxed agents cannot inspect grading criteria, test prompts, or expected regex patterns at runtime.

Tar entries sort lexically with zeroed timestamps, zeroed owners, and uniform `0o644` permissions. Both the repository bundle and individual `/v1/skills` uploads enforce a 32 MiB ceiling (`MAX_BUNDLE_BYTES`) before network transfer.

## Google Cloud Managed Agents backend

The client enforces a strict HTTPS host allowlist permitting only `https://claude.googleapis.com` in production (plus loopback `http://127.0.0.1`, `http://localhost`, and `http://[::1]` for local unit tests). The CLI exposes no `--base-origin` override. Organization workspace calls route to `/v1/projects/{project}/locations/global/claudeOrganization/invoke/v1/organizations/workspaces`, and session calls route to `/v1/projects/{project}/locations/global/workspaces/{workspace}/invoke/v1/...`.

### Authentication, APIs, and Zero Data Retention (ZDR)

Private Google Cloud runs (such as a Cloud Run Job or private GCP runner) authenticate with a dedicated service account via Application Default Credentials inside the owning GCP project without printing token strings. Token resolution checks `CLOUDSDK_AUTH_ACCESS_TOKEN_FILE`, `GOOGLE_OAUTH_ACCESS_TOKEN`, `gcloud` CLI ADC/user tokens, and the GCE / Cloud Run metadata server (`http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token` with `Metadata-Flavor: Google`) so minimal containers without `gcloud` installed work out of the box.

The host GCP project must enable `claude.googleapis.com`, `anthropic-managed-claude.cloudpartnerservices.goog`, and `storage.googleapis.com`, and grant the runner principal `roles/claude.user` and `roles/storage.objectCreator`. Live runs require an explicit `project_id`, an explicit `workspace_id` (`ANTHROPIC_WORKSPACE_ID` or `ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID`) with no silent `workspaces[0]` fallback, and explicit out-of-band ZDR attestation (`--zdr-verified` / `ANTHROPIC_ZDR_VERIFIED=true`). Because `claude.googleapis.com` workspace responses under `roles/claude.user` omit compliance fields, preflight queries `GET /v1/organizations/workspaces/{id}` and fails closed before creating any session if the workspace is missing, returns a mismatched `id`, has `archived_at` set, or reports an explicit retention-enabled override (`data_retention=True`, `data_retention_enabled=True`, or `zdr_enabled=False`).

### Private GCS result storage

Full `report.json` payloads (containing `final_response`, `judge_explanation`, `assertion_errors`, and `trajectory_events`) upload directly from memory to `https://storage.googleapis.com/upload/storage/v1/b/{bucket}/o?uploadType=media&name=managed-agents-eval/{run_id}/report.json&ifGenerationMatch=0` using the same OAuth bearer token and retry policy. The target bucket (`GCS_EVAL_RESULTS_BUCKET`) must enable `uniform-bucket-level-access`, set `public-access-prevention=enforced`, restrict read access to authorized repository maintainers, and configure an object lifecycle retention TTL. When GCS upload is active without `--keep-local-report`, `report.json` never touches runner disk.

## Harness parity modes and resource lifecycle

The runner supports `multiagent`, `single-agent`, and `both` harness modes. In `multiagent` mode, agent payloads set `multiagent` to `{"type": "coordinator", "agents": [{"type": "self"}]}`. In `single-agent` mode, the payload omits `multiagent`. Comparing both modes detects regressions in Managed Agents coordinator self-delegation versus single-context execution on the packed bundle. This harness does not load the named `.claude-plugin/agents/*.md` adapter files directly or replace native CLI isolation probes (`omitClaudeMd: true`) or published-ZIP checksum/provenance checks tracked in #558.

The runner caches and reuses Managed Agents definitions per `(system_prompt, mode)` within a suite run. It executes scenarios with bounded concurrency (`--max-parallel`), isolates per-scenario exceptions so prior results are preserved, and enforces `--max-sessions` and `--max-tokens` budget circuit breakers. As defense-in-depth alongside verified ZDR/retention policy, a `try...finally` block performs best-effort post-run cleanup (`terminate_session`, `delete_session`, `delete_agent`, `delete_environment`, `delete_file`, `delete_skill`) by default unless `--retain-remote-resources` is passed for local debugging, preventing stateful resources from lingering on the hosted service.

## Single-shot outcome grading and deterministic assertions

Each live scenario opens a session with a `user.define_outcome` event (`max_iterations=1`) and sequential `user.message` turns. Every scenario runs `user.define_outcome` grading regardless of `eval_type`. When a scenario defines explicit `turn.rubric` (`prompt`, `passing_criteria`), `build_outcome_rubric` includes those fields in the outcome rubric; when `turn.rubric` is omitted (as in all 95 current `eval_type: deterministic` scenarios), `build_outcome_rubric` synthesizes `user.define_outcome` criteria from `Scenario: <scenario_id>`, `Goal: <description>`, and formatted `Turn N deterministic requirements` listing each turn's `assertions` (`type`, `pattern`, and optional `message`). During Stage 2 live bring-up, verify from live event trajectories that `user.define_outcome` evaluates in the grading pass without exposing synthesized regex criteria to the working agent in-session. Single-shot grading surfaces first-attempt failures without retry coaching. Built-in grading evaluates Claude execution on public repo files and synthetic prompts solely for plugin compatibility, never across Gemini outputs.

`client.create_environment` defaults to `networking.type = "limited"` with `allowed_hosts = []`, `allow_mcp_servers = False`, and `allow_package_managers = False`. The runner enables `allow_package_managers = True` only when `pip_packages` is requested. Agent toolsets set `default_config: {"enabled": false}` and explicitly enable only core file and shell tools (`bash`, `read`, `write`, `edit`, `glob`, `grep`) unless `--enable-web` is set.

The client retries transient HTTP `429` and `5xx` responses with bounded exponential backoff, reads SSE frames up to a 300-second deadline (bounding socket read timeouts to the remaining session deadline) and a 10,000-event ceiling, and rejects premature EOF or `error` frames. After session completion, the runner evaluates each turn response against its `required_pattern`, `forbidden_pattern`, `contains`, and `not_contains` rules (all turns and regex patterns pre-validate during `--dry-run`).

A scenario passes only when `outcome_verdict == "satisfied"` AND every deterministic turn assertion succeeds (missing outcome evaluations and non-satisfied verdicts fail closed). Sanitized `summary.md` reports omit `judge_explanation`, `final_response`, `project_id`, and `model`, and map `outcome_verdict` through an explicit allowlist (`satisfied`, `unsatisfied`, `needs_revision`, `max_iterations_reached`, `dry_run`, `error`, `missing`, else `unknown`).

## CI boundary and offline verification

No public GitHub Actions workflow executes Managed Agents or emits dedicated check runs, step summaries, trace artifacts, or PR comments reporting live eval verdicts. Offline, credential-free unit tests (`tests/unit/test_managed_agents_eval_*.py`) run as part of the standard `Tests` workflow to verify `scripts/pack_plugin.py` bundle parity, rubric and `TEST.md` exclusion, host allowlisting, ADC resolution (including metadata server fallback), session cleanup, GCS JSON API retries, and absence of any live Managed Agents GitHub workflow file.

See `tools/managed_agents_eval/README.md` for the full CLI flag, environment variable, Cloud Run Job invocation, and numeric constant reference.

## Alternatives Considered

### Vertex AI base Claude Messages API

- **Pros:** Standard Vertex AI IAM and billing without Managed Agents workspace setup.
- **Cons:** Lacks Anthropic's isolated sandbox container, built-in `agent_toolset_20260401`, subagent `coordinator` parity, and `user.define_outcome` grader.
- **Reason for Rejection:** Rebuilding sandbox tool execution and rubric grading from raw Messages calls duplicates Managed Agents platform primitives.

### Gemini-only behavioral evaluations

- **Pros:** Exercises Gemini CLI harnesses directly.
- **Cons:** Leaves plugin toolset parity, sandboxed skill execution, and `coordinator` delegation untested on Managed Agents.
- **Reason for Rejection:** EGM distributes a cross-harness plugin; Managed Agents behavioral coverage complements native harness checks without cross-optimizing Gemini prompts from Claude outputs.

### Direct `api.anthropic.com` API backend (`ANTHROPIC_API_KEY`)

- **Pros:** Simplifies local runs without GCP project or workspace setup.
- **Cons:** Routes cloud evaluations outside GCP project IAM, billing, and workspace ZDR controls, requiring extra API key secret management.
- **Reason for Rejection:** Rejected to keep all cloud execution under GCP IAM, billing, and Managed Agents (`claude.googleapis.com`) ZDR coverage.

### Private GCP Cloud Run Job vs. Public GitHub Actions

- **Pros of Public GitHub Actions:** Triggers natively on repository pushes and displays live run results inside GitHub.
- **Cons of Public GitHub Actions:** Exposes live evaluation status/traces and cloud credential/WIF plumbing on public pull request workflows and risks unbudgeted API spend on forks.
- **Reason for Rejection:** Rejected public GitHub Actions live execution to isolate cloud credentials, spend, and live traces inside the owning GCP project. Live runs execute privately inside Google Cloud (Cloud Run Job / private GCP runner using ADC), while public CI runs only offline, credential-free unit tests.

## Risks and Mitigations

- **ZDR / retention and lingering state:** Sending prompts without ZDR or leaving stateful sessions on the hosted service violates retention and hygiene policy. Mitigation: require out-of-band ZDR attestation via `--zdr-verified` / `ANTHROPIC_ZDR_VERIFIED=true`, fail closed on `GET /v1/organizations/workspaces/{id}` preflight if the workspace is archived, mismatches the requested `id`, or carries explicit retention-enabled overrides, restrict endpoints to `claude.googleapis.com`, and delete sessions, agents, environments, files, and skills in `try...finally` as defense-in-depth.
- **Grader cross-optimization:** Using Claude judge feedback to tune Gemini prompts or evaluate Gemini violates model-isolation rules. Mitigation: scope Managed Agents grading strictly to Claude compatibility on public repo files and synthetic prompts, with zero Gemini evaluation or prompt transfer.
- **Public CI exposure:** Adding a public GitHub Actions workflow that runs live Managed Agents evals or posts live eval checks/comments violates CI isolation. Mitigation: keep zero live Managed Agents GitHub Actions workflows and enforce the workflow absence via unit tests.
- **API budget runaway:** Running 95 scenarios in `both` modes (190 sessions) with retries can accumulate substantial monthly cloud API spend if triggered repeatedly. Mitigation: run live suites on private GCP schedules/dispatches, reuse agents per `(system_prompt, mode)`, and enforce `--max-sessions` and `--max-tokens` circuit breakers.
- **Execution timeout scaling:** Sequential execution of 190 sessions can exceed 45 minutes. Mitigation: support `--max-parallel=6` with deadline-bounded SSE socket read timeouts.
- **GCS upload failure or raw output leakage:** Failed GCS uploads could lose paid results or leave `report.json` on disk. Mitigation: GCS uploads retry transient failures with backoff, `summary.md` omits raw model/judge text, and `report.json` uploads directly from memory without touching disk when `--gcs-bucket` is active.
