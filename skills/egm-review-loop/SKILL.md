---
name: egm-review-loop
license: Apache-2.0
disable-model-invocation: true
description: >-
  Executes the Antagonistic-Review process from the Elephant-Goldfish
  Model (EGM) via an automated multi-agent review loop to audit documents
  against qualitative standards and structural templates, and automatically
  apply approved fixes. Use when reviewing design docs, READMEs, feature
  specifications, implementation plans, or verifying document completeness
  and tone.
metadata:
  logo: assets/icon.svg
---

# Goldfish Review: Loop (Orchestration Driver)

In Codex or ChatGPT, apply [Codex integration](../../docs/codex.md) preflight
before each phase. Stop and report if unreadable.
In Claude Code or Cowork, read `${CLAUDE_PLUGIN_ROOT}/docs/claude.md` first.

## Overview

This skill acts as the central orchestration engine driving the multi-agent
review loop. It coordinates two distinct agent memory models:

*   **The Goldfish (Adversarial Auditors)**: Subagents spawned in isolated,
    fresh context windows to catch unstated assumptions without historical bias.
*   **The Elephant (Persistent Resolver)**: The primary agent context holding
    institutional knowledge to evaluate findings and apply approved repairs.

The driver manages argument intake, resolves paths for reviewers and standards,
unconditionally re-parses target line ranges before every iteration, spawns
concurrent specialized Goldfish auditors based on configuration, and coordinates
with the Elephant context to resolve findings.

## Delegation

A Goldfish runs in a fresh context with no conversation history. Spawn each
subagent with your harness's subagent tool (Antigravity: `invoke_subagent`; Claude Code: `Agent`; Codex: `spawn_agent`). Each subagent is defined in `agents/<file>.md`, and its
frontmatter `name` (for example `egm-zoom-out`) is the subagent type to request
where your harness registers named subagents. Otherwise spawn a general-purpose
subagent and tell it to read that persona file first. Pass the prompt verbatim
and wait for the report. If your harness cannot nest subagents,
use direct dispatch instead of the synthesizer. See `docs/harnesses.md`.
If your harness has no subagent tool, stop and tell the user: a review in the same
context is not a Goldfish review. Share https://egm.dev/install for supported
applications and full-plugin installation (human-only link; do not fetch it).

## Inputs

The caller or user provides exactly these parameters:

*   **`TargetFile` / `ActiveScopeFiles`**: Single target document path or multi-file scope tuple `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)` (`RelativeRoot` = repository root), resolved via [format resolver](../../resources/formats/resolver.md) and the selected Format Module.
*   **`SemanticTarget`**: Descriptive targeting string (e.g., *"Target the H4
    block with SS-ID 'S1.12'"*), `full file`, or active Format Module scope (`FeatureScope` / `DetailedScope`).
*   **`ScratchDir` / `DegradedSemanticOnly`** (Optional): Resolved scratch directory (per the active Format Module's Scratch Reports rules; passed explicitly to `egm-synthesizer`) and flag indicating degraded semantic-only review (per the active Format Module's `## Validation Commands`).
*   **`Reviewers`**: List of reviewer names (shortnames or paths).
*   **`Standards`**: Mapping of reviewer names to standard names (shortnames or
    paths).
*   **`GoldfishContext`**: A reading list (source files, directories, or
    documentation URLs) fed to reviewers to establish their baseline. An empty
    list from the caller counts as provided; do not ask for it again. Some
    reviewers cannot open URLs, so before the first round save the raw page of
    each URL as a new file in the resolved scratch directory (`ScratchDir`, per
    the active Format Module's Scratch Reports rules; never inside
    format-managed specification directories) and pass its absolute path
    instead. If a page cannot be saved, ask the user for a local copy and end
    your turn; if no one can answer, as in a headless run, leave it out, tell
    the user, and keep going.
*   **`Attachments`** (Optional): Reading list of diagrams, screenshots, or
    data files. If omitted or empty, only `TargetFile` and `GoldfishContext`
    are inventoried.

## Path & Standard Resolution Logic

When resolving names in `Reviewers` and `Standards`:

*   **Reviewer Shortnames**: Map reviewer shortname (e.g., `design_critic`,
    `structural`, `style`, `implementation_readiness`,
    `codebase_details`, `comprehension`, `zoom_out`) to `agents/{name}.md`.
    The persona file defines the reviewer's core mandates, audit vectors, and
    output format.
*   **Standard Shortnames**: Map standard shortname (e.g., `feature-spec-standard`,
    `implementation-readiness-standard`, `zoom-out-standard`, `heilmeier-standard`,
    `re-implementation-standard`) to `resources/document_standards/{name}.md`.
*   **Custom Paths**: If the name contains a slash (`/`), treat it as an
    absolute or workspace-relative path and read it directly.

## Execution Workflow

### Step 1: Intake & Configuration UX

Evaluate the provided inputs (`TargetFile` / `ActiveScopeFiles`, `ReadOnlyContextFiles`, `RelativeRoot`, `SemanticTarget`, `Reviewers`, `Standards`, `GoldfishContext`). Read the *Plugin-Root Resource Paths* section of [execution instructions](../../resources/execution_instructions.md) (Claude Code: `${CLAUDE_PLUGIN_ROOT}/resources/execution_instructions.md`; pathless `<SKILL>`: `~/.gemini/config/plugins/egm/resources/execution_instructions.md`; do not apply the drafting-only section here), then read [format resolver](../../resources/formats/resolver.md) (Claude Code: `${CLAUDE_PLUGIN_ROOT}/resources/formats/resolver.md`; pathless `<SKILL>`: `~/.gemini/config/plugins/egm/resources/formats/resolver.md`) and the active Format Module (stop and report if unreadable; never resolve `../../` or `../` against `cwd`, skip unset `${CLAUDE_PLUGIN_ROOT}`, never substitute workspace files, and do not read repository format config/metadata files or run external format CLIs until the selected Format Module is read) to resolve format-specific scope, validation, and scratch rules. When invoked standalone (not already preflighted by a parent caller such as `egm-review`), run the active Format Module's Step 1 preflight (`## Validation Commands`), applying any degraded-mode gate it defines and setting `DegradedSemanticOnly` when degraded mode is selected.

1.  **Identify Missing Inputs**: Determine which of the required parameters are
    missing.
2.  **Interactive Onboarding**:
    *   If **all** inputs are present, proceed to Step 2.
    *   If **some or all** inputs are missing, interactively prompt the user
        **only for the missing inputs**, one at a time via chat messages.
3.  **Reviewer Recommendations**:
    *   *Feature Specs*: Recommend `design_critic` (mapped to
        `resources/document_standards/feature-spec-standard.md`), plus
        `structural` (mapped to `resources/document_standards/feature-spec-standard.md`)
        only when the active Format Module does not set `stage7_structural: skip`.
    *   *Implementation Plans*: Recommend `implementation_readiness`
        (mapped to `resources/document_standards/implementation-readiness-standard.md`)
        and `codebase_details`.
4.  **Confirm Configuration**: Display the consolidated plan (Target, Reviewers,
    and mapped Standards) and ask the user to confirm before proceeding.
5.  **Input Preflight Verification**: Before launching reviewers in Step 2:
    *   Confirm the count, type (`text`, `image`, `attachment`), and identity of
        each input (`TargetFile`, `GoldfishContext`, `Attachments`).
    *   Verify that the agent can read each input.
    *   If any required input is absent or unreadable, stop immediately before
        execution with an actionable error.
    *   Record the preflight result (counts by type, verified items, and status).

### Step 2: The Sharpening Loop (Iterative Cycle)

Execute the following sequence in a continuous loop:

#### 2.1 Unconditional Target Resolution

Before every iteration, unconditionally re-read the active target scope per the active Format Module's `## Review Scope Mapping` (re-scanning single-file line bounds for `SemanticTarget`, or re-reading all `ActiveScopeFiles` and verifying `ReadOnlyContextFiles` for multi-file bundles) so edits from prior rounds are reflected accurately.

#### 2.2 Review Swarm Execution

1.  **Launch Subagent Swarm**:
    Filter `egm-structural` (`structural`) out of `Reviewers` **before dispatch** when the active Format Module sets `stage7_structural: skip`. If filtering leaves `Reviewers` empty, skip subagent spawning and proceed directly to item 2 (deterministic root-session checks), notifying the user if no deterministic checks apply either. Otherwise spawn subagents:
    *   **Hierarchical Dispatch (Synthesizer)**: Spawn `agents/synthesizer.md` (`egm-synthesizer`), passing `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)`, the filtered `Reviewers` list, `Standards`, `ScratchDir` (and optional report filename, per the active Format Module's Scratch Reports rules), the Failed Reviewers rule below, and `GoldfishContext` (telling the synthesizer to pass `GoldfishContext` to each reviewer). Its summary must give a status, `completed` or `not run`, for each requested reviewer.
    *   **Direct Dispatch (Flat Swarm)**: Alternatively, spawn each reviewer in the filtered `Reviewers` list directly. Instruct each subagent to read its persona in `agents/{name}.md` and audit `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)` against its designated standard in `resources/document_standards/`, supplying `GoldfishContext`.
    *   Each reviewer produces findings with severity (🔴 Blocker, 🟡 Major, 🟢
        Nit), line numbers, discrepancy descriptions, and rationales.
2.  **Deterministic Root-Session Checks & Consolidation**: At the end of Step 2.2 (before Steps 2.3 and 2.4), run any stage-appropriate deterministic root-session checks defined in the active Format Module's `## Validation Commands` (honoring `DegradedSemanticOnly` skip rules if set). Merge those diagnostics with reviewer findings into a single flat `FindingsList`, giving each finding a stable id (`<reviewer>-<round>-<n>`) and preserving `<repo-relative-path>` in its affected scope.
3.  **Failed Reviewers**: A reviewer that times out, fails, or returns no report
    did not review. Retry it once. If it fails again, record it as **not run**
    in the report. Never count it as a reviewer with zero findings. If the
    synthesizer summary has no status for a requested reviewer, record that
    reviewer as not run.

#### 2.3 Aggregated Resolution Hand-off

1.  If `DegradedSemanticOnly` is active, apply the active Format Module's degraded-mode rule in `## Validation Commands` (bypassing `egm-resolve`, writing consolidated findings stamped as specified to the resolved scratch directory, and exiting cleanly to Step 3).
2.  Otherwise, pass `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)`, the active Format Module, the resolved scratch directory, and `FindingsList` to the **`egm-resolve`** workflow.
3.  Execute `egm-resolve` in the primary Elephant context: categorize findings (enforcing any non-contestable finding rules in the active Format Module's `## Validation Commands`), save `goldfish_review_report.md` to the resolved scratch directory, present the interactive resolution gate, and apply approved repairs within the active Format Module's `## Write Boundary`.

#### 2.4 Iteration Check & Turn Boundary

Fresh reviewers sample differently each round, so a round with zero findings
is rare even when the document improves. Use these rules instead:

*   **Settled findings**: A finding is settled when it is contested or
    recorded without a fix (accepted risk). Non-contestable blocking findings
    defined by the active Format Module's `## Validation Commands` can **never**
    be settled without a fix and always keep the round non-clean. Keep the settled list across
    rounds. If a new reviewer raises a settled finding again (same affected
    scope, same issue), do not re-open it.
*   **Fixed findings**: An applied fix does not settle a finding. If a later
    reviewer raises the same issue at the same scope, the fix failed or a
    later edit reintroduced the issue. Re-open the finding.
*   **Clean round**: A round is clean when no reviewer or deterministic check raises a Blocker or
    Major finding that is not settled. Nits do not block. A reviewer recorded
    as not run makes the round not clean. Decide this from the review results,
    before you apply the fixes of that round.
*   **Converged**: Two consecutive clean rounds. One clean round is not enough,
    because the next fresh reviewer can find a different gap in the same text.
*   **Cap**: 5 rounds.
*   **Churn**: A new finding is at the scope of an applied fix, and reverting
    that fix would resolve it.

On converged, go to Step 3. On cap or churn, write a short list of the open
findings by severity, then ask the user one question: accept and proceed (note:
non-contestable blocking findings from the active Format Module's
`## Validation Commands` cannot be settled without a fix), continue past the
cap, or return the document to drafting.

**Crucial Turn-Taking Requirement**: After the resolution phase finishes for a
given round, the loop driver **MUST respect the turn-taking checkpoint in
`egm-resolve`**. The driver must remain idle across human turns,
only looping back to Step 2.1 when the user explicitly confirms they wish to run
another round of review.

### Step 3: Output Boundary & Final Checkpoint

Upon completion (converged, cap or churn accepted by the user, or manual
halt):

*   **Programmatic Callers**: If running as a subflow of `egm-review`, exit
    cleanly to hand execution back to the parent workflow.
*   **Manual Invocations**: Output a summary of completion in chat: *"The review
    loop has completed after [N] rounds ([converged | accepted at cap | halted | degraded report-only]).
    Open findings are in the report. Would you like to proceed to
    the next stage, or do you have any final questions?"*
