# One-Shot npm Installer Launcher

- **Author:** [@sandeshsalunkhegh](https://github.com/sandeshsalunkhegh)
- **Status:** Proposed; maintainer scope approval and `@google` npm publisher approval are pending.
- **Date:** 2026-12-12
- **Scope issue:** [#606](https://github.com/google/elephant-goldfish-model/issues/606) (related: [#60](https://github.com/google/elephant-goldfish-model/issues/60), [#150](https://github.com/google/elephant-goldfish-model/issues/150), [#345](https://github.com/google/elephant-goldfish-model/issues/345))

## Overview

Provide a one-shot npm CLI launcher, proposed as `npx @google/egm install` subject to publisher approval, to install the full Elephant-Goldfish Model (EGM) plugin across local coding-agent CLIs. The launcher detects installed host CLIs, lets the user select target hosts (interactively or via flags), and delegates installation to each host's documented native plugin commands.

This keeps EGM's shared `skills/`, `agents/`, `resources/`, and whole-plugin release pipeline unchanged. The launcher is an onboarding wrapper around native installers, not a second package format or runtime dependency.

## The Problem

Installing EGM across local coding agents currently requires looking up and running different multi-step commands for each tool, as documented in [Harnesses](../harnesses.md#install):

- **Claude Code:** `claude plugin marketplace add google/elephant-goldfish-model && claude plugin install egm@egm`
- **Codex CLI:** `codex plugin marketplace add google/elephant-goldfish-model && codex plugin add egm@egm`
- **Antigravity CLI:** `agy plugin install https://github.com/google/elephant-goldfish-model`

Generic skills-only installers (such as the approach tested in [#150](https://github.com/google/elephant-goldfish-model/issues/150)) copy `skills/` alone and omit `agents/` and `resources/document_standards/`. Because EGM skills read reviewer personas, execution rules, and document standards from the plugin root at runtime, partial installs break Goldfish reviews. Users need a single entry point without creating a second packaging path that strips shared runtime resources.

## Goals

- Support `Claude Code` (`claude`), `Codex CLI` (`codex`), and `Antigravity CLI` (`agy`) in the first wave.
- Offer four selection and execution modes: interactive host selection in a TTY, explicit host selection (`--host`), all detected supported hosts (`--all`), and `--dry-run`.
- Report the detected or installed plugin identity per host, distinguish partial failures when multiple hosts are targeted, and support clean installation and safe reruns.
- Delegate exclusively to each host's documented native plugin commands so the complete plugin (`skills/`, `agents/`, `resources/`, `docs/`) is installed.
- Isolate the npm package from the plugin runtime archives built by [`pack_plugin.py`](../../scripts/pack_plugin.py) and from `plugin.json` version bumps in [`bump_version.py`](../../scripts/bump_version.py).
- Confirm in Stage 2 that `egm-brainstorm`, `egm-draft`, and `egm-review` load installed resources on each advertised host.

## Non-Goals

- Replacing host marketplaces, building a custom plugin package format, or changing EGM skill, persona, or runtime behavior.
- Automating desktop UI, cloud, or workspace admin approvals (ChatGPT desktop, Codex desktop, Claude Cowork, ChatGPT workspace import).
- Shipping a custom updater or uninstall/sync daemon, or duplicating `skills/`, `agents/`, or `resources/` inside the npm package.
- Blocking `v0.2.0` on `@google/egm` npm publication or coupling npm publishing into [`.github/workflows/release.yml`](../../.github/workflows/release.yml).

## Open Questions

- **npm Publisher Approval:** Confirm `@google/egm` package name availability, publisher ownership, and release governance (trusted publishing / manual release) before any npm publish step or public quickstart promotion.
- **Host CLI Rerun & Identity Contracts (to verify on live binaries in Stage 2):**
  1. Exact exit code and output when `claude plugin marketplace add google/elephant-goldfish-model` or `codex plugin marketplace add google/elephant-goldfish-model` runs on a machine where the `egm` marketplace is already registered.
  2. Exact subcommand and output format each CLI (`claude`, `codex`, `agy`) uses to inspect and report the installed plugin identity and version after installation or on rerun.
  3. Exact `agy plugin install` behavior and exit code when `https://github.com/google/elephant-goldfish-model` is already installed.
- **Quickstart Doc Timing:** Decide whether Stage 2 leaves [README.md](../../README.md), [docs/site/install.md](../site/install.md), and `site/src/components/Home.astro` on native commands until `@google/egm` is live on npm, or updates them behind a separate post-publish PR so [`test_install_docs.py`](../../tests/unit/test_install_docs.py) remains valid at every commit.

## Critical User Journeys (CUJs)

### Interactive setup on a developer workstation

- **Given:** A user has one or more supported CLIs (`claude`, `codex`, `agy`) on `PATH` in an interactive terminal (`TTY`) and runs `npx @google/egm install`.
- **When:** The launcher detects the installed CLIs and prompts the user to select or confirm target hosts.
- **Then:** If the user confirms one or more hosts, the launcher runs the native commands for each selected host, prints per-host status and installed plugin identity, and exits `0` if all selected hosts succeeded. If the user cancels or selects no hosts, it exits `0` without making changes.

### Non-interactive setup in scripts or automation

- **Given:** Stdin is not a TTY (or the user passes explicit flags) and runs `npx @google/egm install --host claude` or `npx @google/egm install --all`.
- **When:** The launcher validates every requested host target against detected binaries before running any install command.
- **Then:** It skips interactive prompts. If an explicitly requested `--host` is unknown or missing from `PATH`, it fails fast before mutating any host and exits non-zero. Otherwise it installs for the validated hosts, reports per-host status, and exits non-zero if any host fails. Running `egm install` without `--host` or `--all` in a non-TTY session exits non-zero immediately with usage guidance instead of hanging.

### Dry run inspection

- **Given:** A user wants to inspect commands before changing local host state and runs `npx @google/egm install --dry-run` (with `--host`, `--all`, or interactive selection in a TTY).
- **When:** The launcher resolves target hosts.
- **Then:** It prints the exact native commands it would run for each target host without executing mutating commands or altering host configuration.

### Safe rerun when EGM is already installed

- **Given:** EGM is already installed on `claude` (or the marketplace is already registered).
- **When:** The user runs `npx @google/egm install --host claude` (or `--all`).
- **Then:** The launcher detects or tolerates the existing marketplace/plugin registration without corrupting host state, reports the detected/installed plugin identity, and exits `0`.

### Partial failure across multiple hosts

- **Given:** Both `claude` and `codex` are selected, `claude` succeeds, and `codex` fails (for example, network timeout or CLI error).
- **When:** Both host adapters finish executing.
- **Then:** The launcher does not hide the failure or abort before reporting results. It prints a per-host summary showing `claude` succeeded (with its plugin identity) and `codex` failed (with the failing command and error summary), and exits non-zero.

### No supported hosts detected

- **Given:** None of `claude`, `codex`, or `agy` is found on `PATH`.
- **When:** The user runs `npx @google/egm install`.
- **Then:** The launcher reports that no supported local CLI hosts were detected, points to [Harnesses](../harnesses.md#install) (and `https://egm.dev/install`) for desktop/cloud and additional host instructions, and exits non-zero.

## Technical Plan

### 1. Package Isolation & Zero-Dependency Boundary

Place the npm package in a dedicated `cli/` directory at the repository root (`cli/package.json`) rather than at `/` or inside `skills/`, `agents/`, or `resources/`:

- **Runtime packaging isolation:** [`pack_plugin.py`](../../scripts/pack_plugin.py) uses an explicit allowlist (`SHARED`, `HOST`, `OPENAI_FILES`), so `cli/` is never bundled into `egm-claude` or `egm-openai` archives.
- **Root cleanliness:** Keeping `package.json` out of `/` avoids confusing directory-scanning plugin loaders or introducing root `node_modules`.
- **Version independence:** Do not add `cli/package.json` to `HOST_MANIFESTS` in [`bump_version.py`](../../scripts/bump_version.py) or trigger [`.github/workflows/release.yml`](../../.github/workflows/release.yml) on CLI changes.
- **Zero runtime dependencies:** Target Node `>=22` (matching CI's Node version in [`.github/workflows/tests.yml`](../../.github/workflows/tests.yml)) using only built-in modules (`node:util` `parseArgs`, `node:child_process` `execFile`, `node:readline/promises`, `node:process`) and Node's built-in `node:test` runner for tests. No `node_modules` tree or third-party CLI packages are shipped.

### 2. CLI Surface & Modes

- **Entry command:** `egm install [options]` (invoked via `npx @google/egm install`). Invoking `egm` with no subcommand prints concise usage help and exits non-zero without mutating host state.
- **Options:**
  - `--host <name>` (repeatable or comma-separated: `claude`, `codex`, `agy`)
  - `--all` (select all detected supported hosts; mutually exclusive with `--host`)
  - `--dry-run` (print planned commands without executing mutating host commands)
  - `--help`, `-h` and `--version`, `-v`

### 3. Host Adapter Contract & Safe Execution

Define a declarative adapter registry mapping each host ID (`claude`, `codex`, `agy`) to:

| Host ID | Binary | Native Install Commands (delegated in order) |
| :--- | :--- | :--- |
| `claude` | `claude` | `claude plugin marketplace add google/elephant-goldfish-model` then `claude plugin install egm@egm` |
| `codex` | `codex` | `codex plugin marketplace add google/elephant-goldfish-model` then `codex plugin add egm@egm` |
| `agy` | `agy` | `agy plugin install https://github.com/google/elephant-goldfish-model` |

Implementation rules for adapters:

- **Cross-platform safe execution:** Resolve binaries on `PATH` (respecting `PATHEXT` on Windows). Invoke native executables via `execFile` with fixed argument arrays (`['plugin', 'install', 'egm@egm']`) and no shell string interpolation. On Windows only, when the resolved target is a `.cmd` or `.bat` shim (which Node `>=22` rejects in bare `execFile`), invoke it through `cmd.exe` (`/d /s /c`) with fixed static arguments.
- **Detection vs. mutation vs. identity inspection:** Host detection (`detect()`) and post-install identity checks (`inspect()`) run read-only commands with captured `stdout`/`stderr` so output can be parsed reliably. Mutating install commands inherit `stdio` (`inherit`) so host CLIs can display progress or handle interactive auth/trust prompts without deadlocking, followed by a captured `inspect()` call to verify and report the installed plugin ID and version.
- **Pre-flight validation & rerun handling:** If any `--host` argument names an unknown host or a binary not detected on `PATH`, fail fast before running any install commands. During execution, each adapter handles already-registered marketplace/plugin states cleanly during reruns (verified against live CLIs in Stage 2).
- **Per-host result model:** Each target host resolves to a distinct outcome (`installed`, `already_installed`, `dry_run`, `not_detected`, or `failed`) so partial failures are reported explicitly without masking successful hosts.

### 4. Phased Rollout

1. **Stage 1 (this design PR):** Check in `docs/designs/npm_installer.md` and register it in [`docs/designs/README.md`](README.md).
2. **Stage 2 (implementation PR, after design approval):** Add `cli/`, offline unit tests with fake/stub host binaries, and Node test execution wired into [`.github/workflows/tests.yml`](../../.github/workflows/tests.yml) (updating `jobs.ci.needs` and `timeout-minutes` per [`test_ci_workflow.py`](../../tests/unit/test_ci_workflow.py)). Run live probes on `Claude Code`, `Codex CLI`, and `Antigravity CLI` and attach verification evidence for `egm-brainstorm`, `egm-draft`, and `egm-review`.
3. **Post-publication docs update (separate from `v0.2.0`):** Once `@google/egm` publisher approval and npm publication complete, update [Harnesses](../harnesses.md#install), [README.md](../../README.md), [docs/site/install.md](../site/install.md), `site/src/components/Home.astro`, and [`test_install_docs.py`](../../tests/unit/test_install_docs.py) together.

## Alternatives Considered

### Distribute skills via a third-party skills-only installer or APM

- **Pros:** Reuses an existing multi-agent CLI ecosystem without maintaining `@google/egm`.
- **Cons:** As seen in [#150](https://github.com/google/elephant-goldfish-model/issues/150), skills-only installers omit `agents/` and `resources/`, breaking Goldfish reviews. Maintaining an APM package path duplicates [runtime packaging](runtime_packaging.md) (`#345`, `#606`).
- **Reason for Rejection:** Rejected by design; onboarding must preserve full-plugin installation via native installers.

### Place `package.json` at repository root or bundle launcher into `pack_plugin.py`

- **Pros:** Single root manifest location.
- **Cons:** Couples npm package versioning to `plugin.json` and [`release.yml`](../../.github/workflows/release.yml), risks confusing directory-based plugin loaders, and mixes CLI runtime code with Markdown plugin archives.
- **Reason for Rejection:** Rejected; isolating the launcher in `cli/` keeps [runtime packaging](runtime_packaging.md) and [releases](releases.md) untouched.

### Ship a shell script (`curl | sh`) installer

- **Pros:** Requires no Node/npm publication step.
- **Cons:** Poor Windows compatibility without WSL/Git Bash, weaker artifact provenance than an npm package, and harder interactive selection UX.
- **Reason for Rejection:** Rejected as the primary unified command; native commands in [Harnesses](../harnesses.md#install) already serve users without Node.

### Use third-party npm CLI libraries (`commander`, `inquirer`, etc.)

- **Pros:** Built-in prompt widgets.
- **Cons:** Adds third-party supply-chain surface, lockfile churn, and `node_modules` management for a single-command wrapper.
- **Reason for Rejection:** Rejected; Node `>=22` built-in `parseArgs`, `readline/promises`, and `execFile` cover all requirements with zero dependencies.

## Risks & Mitigations

- **Command drift from `docs/harnesses.md`:** Stage 2 adds a test checking that the native commands invoked by `cli/` match the `Claude Code`, `Codex CLI`, and `Antigravity CLI` rows in [Harnesses](../harnesses.md#install).
- **Host CLI output/flag changes across versions:** Mitigate by forwarding raw stderr/exit codes on failure, verifying exact rerun and identity-inspection behavior against pinned live host versions in Stage 2, and recording tested versions in [Harnesses](../harnesses.md).
- **Publishing unrunnable `npx` commands prematurely:** Mitigate by keeping `v0.2.0` and native install docs unblocked until `@google/egm` publisher approval and npm publication finish.

## Verification Plan

- **Stage 1 (Design Doc PR):**
  - Verify relative Markdown links and heading anchors via `tests/unit/test_link_integrity.py`.
  - Verify Markdown table syntax via `tests/unit/test_markdown_tables.py`.
  - Run `git diff --check`.
- **Stage 2 (Implementation PR):**
  - Run `node --test` on `cli/` offline unit tests covering argument parsing, TTY vs. non-TTY behavior, host detection, `--host`, `--all`, `--dry-run`, rerun idempotency, and partial failures using stubbed `claude`, `codex`, and `agy` executables.
  - Run `pytest tests/unit` across the full suite (including `test_packaging.py`, `test_install_docs.py`, `test_ci_workflow.py`, `test_bump_version.py`, `test_link_integrity.py`) plus `ruff check .` and `actionlint`.
  - Record live verification on `Claude Code`, `Codex CLI`, and `Antigravity CLI` confirming clean install, safe rerun, reported plugin identity, and resource loading across `egm-brainstorm`, `egm-draft`, and `egm-review`.
