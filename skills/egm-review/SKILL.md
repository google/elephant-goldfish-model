---
name: egm-review
license: Apache-2.0
disable-model-invocation: true
description: >-
  Orchestrates the EGM Goldfish Review Protocol. Used as part of the EGM
  process to perform design document reviews. Executes five review phases:
  Initial Zoom Out Review, Comprehension Review, Design Critique, Intermediate
  Zoom Out Review, and Implementation Readiness.
metadata:
  logo: assets/icon.svg
---

# Review, Validation & Automated Remediation

In Codex or ChatGPT, apply [Codex integration](../../docs/codex.md) preflight
before each phase. Stop and report if unreadable.
In Claude Code or Cowork, read `${CLAUDE_PLUGIN_ROOT}/docs/claude.md` first.

Reviews and validates a design document through specialized reviewer personas.

## Execution Constraints & Delegation

1.  **Shared Rules & Plugin-Root Paths**: Read the *Plugin-Root Resource Paths*, *Subagent Delegation (Goldfish Isolation)*, and *Shared Design & Review Constraints* sections of [execution instructions](../../resources/execution_instructions.md) (Claude Code: `${CLAUDE_PLUGIN_ROOT}/resources/execution_instructions.md`; pathless `<SKILL>`: `~/.gemini/config/plugins/egm/resources/execution_instructions.md`). Do not apply the drafting-only section here. Never resolve `../../` or `../` against `cwd`, skip unset `${CLAUDE_PLUGIN_ROOT}`, never substitute workspace files, never call a bundled file missing after a failed skill-relative lookup, and pass spawned reviewers the resolved absolute paths of their persona file (`agents/<file>.md`) and document standard (`resources/document_standards/<name>.md`). If file tools cannot read `execution_instructions.md`, apply the inline rules below (this inline fallback applies only to `execution_instructions.md` and does not waive the blocking `resolver.md` read in item 2). Use direct dispatch instead of `egm-synthesizer` if nesting is unsupported (see [harnesses.md](../../docs/harnesses.md)); if no subagent tool exists, stop and tell the user that a review in the same context is not a Goldfish review, and share https://egm.dev/install for supported applications and full-plugin installation (human-only link; do not fetch it).
2.  **Format Modules & Artifact-First**: Read [format resolver](../../resources/formats/resolver.md) (Claude Code: `${CLAUDE_PLUGIN_ROOT}/resources/formats/resolver.md`; pathless `<SKILL>`: `~/.gemini/config/plugins/egm/resources/formats/resolver.md`) to select and read the active Format Module (stop and report if unreadable; never resolve `../../` or `../` against `cwd`, skip unset `${CLAUDE_PLUGIN_ROOT}`, never substitute workspace files, and do not read repository format config/metadata files or run external format CLIs until the selected Format Module is read) for format-specific preflight, scoping, validation, and scratch paths (never write scratch reports inside format-managed specification directories; pass the resolved scratch directory to `egm-synthesizer`). Never dump drafts or reports in chat; write every report to the resolved scratch directory, share its path, and use direct plain English with adversarial scrutiny (never `"brilliant"`, `"great"`, `"smart"`, `"correct"`, `"perfect"`, `"excellent"`, `"spot-on"`, or apologies).
3.  **Interaction Invariants**: Every modal gate asks one question and waits for the answer. Set `is_multi_select: false` (no multi-select checklists, protecting the `5 -> 6 -> 7 -> 8 -> 9` stage order), put the primary default action as Option 0 with no `(Recommended)` prefix on any option, and emit non-empty visible chat text first. Ask open-ended paths/lists in plain chat.

## Inputs

* **`TargetFile`**: Path to a design document or specification bundle accepted by the active Format Module ([format resolver](../../resources/formats/resolver.md)).
* **`GoldfishContext`** (Optional): Reading list establishing the system baseline (empty list or "no additional context" counts as provided; if omitted, holds Step 1.3 linked files).
* **`Attachments`** (Optional): Reading list of diagrams, screenshots, or data
  files. If omitted or empty, only `TargetFile` and `GoldfishContext` are
  inventoried.
* **`Step`** (Optional): `interactive`, `uninterrupted`, `feature_spec`, `implementation`, or an individual stage `5`, `6`, `7`, `8`, `9`. Prompts user if omitted.

## Workflow

### Step 1: Intake & Setup

1. **`TargetFile` & Format Resolution**: If missing, explain in plain chat that a design document or specification bundle path is required, ask for it, and end your turn. Read [format resolver](../../resources/formats/resolver.md) and the selected Format Module (stop and report if unreadable), classify `TargetFile`, and run the active Format Module's Step 1 preflight (`## Validation Commands`), applying any degraded-mode gate it defines.
2. **`GoldfishContext`**: Once `TargetFile` is known, if `GoldfishContext` is missing, explain in plain chat that baseline context files are optional (workspace-internal linked files are added automatically; other links and URLs require approval), ask if they wish to provide additional context files (do NOT use a structured question tool for open-ended file paths), and end your turn.
3. **Linked Files (run later)**: Do not run during intake. Run once after Step 2 and right before the first stage taking `GoldfishContext` (any stage except Stage 6), including in `uninterrupted`, and re-scan whenever `ActiveScopeFiles` expands or changes (for example, to include `DetailedScope` / `DetailedRange` before Stage 9):
   * Read every file in `ActiveScopeFiles` (covering both feature and detailed scopes when Stage 9 is included), skip `#...` anchors, drop `#fragment` suffixes, and resolve relative links against each file's parent folder, excluding paths already in `ActiveScopeFiles` or `ReadOnlyContextFiles`.
   * Add existing files whose real path (following symlinks) stays inside the working directory to `GoldfishContext`; skip missing local files.
   * If any link resolves outside the working directory or is a URL, list those links in plain chat, ask which to include, and end your turn (if unattended/headless, leave them all out and continue). Add only approved links and tell the user which were left out.
   * Because some reviewers cannot open URLs, save the raw page of each URL in `GoldfishContext` as a new file in the resolved scratch directory (per the active Format Module's Scratch Reports rules) and pass its absolute path instead. If saving fails, ask the user for a local copy and end your turn (if unattended/headless, leave it out, tell the user, and continue).
   * Pass `GoldfishContext` to every stage except Stage 6 (which reads the document alone); tell any synthesizer to give these files to each reviewer.
4. **Input Preflight**: Before proceeding to Step 2, inventory all declared inputs (`TargetFile`, `GoldfishContext`, and any referenced images/attachments), confirming the count, type (`text`, `image`, `attachment`), and identity of each. Verify readability of each input. Stop immediately with an actionable error if any input is absent or unreadable; record the preflight result.

### Step 2: Curated Pipeline Preset Selection

If `Step` was explicitly provided, map directly to that preset or individual stage (`5`..`9`) and bypass this gate. Otherwise, present a single-select gate:

* **Question**: `"Select the review execution mode for this document:"`
* **Options & Pipeline Dispatch**:
  0. `"Interactive review with all review rubrics (step-by-step, check in after each review)"` -> Run Step 3, then execute Stages 5 -> 6 -> 7 -> 8 -> 9 sequentially with checkpoint gates.
  1. `"Consolidated report with all review rubrics (runs full flow without stopping)"` -> Run Step 3, then run Uninterrupted Full Flow (Stages 5 -> 6 -> 7 -> 8 -> 9 without checkpoints into `consolidated_review_report.md`).
  2. `"Feature spec only (evaluate design without considering implementation)"` -> Run Step 3 (`## Review Scope Mapping` for `FeatureScope` / `FeatureRange` and `ReadOnlyContextFiles`, skipping single-file split scanning and setting detailed scope = `N/A`), execute Stages 5 -> 6 -> 7 -> 8 with checkpoints, and halt cleanly after Stage 8 before Stage 9.
  3. `"Implementation plan only (evaluate design for implementation readiness)"` -> Run Step 3 to confirm `DetailedScope` / `DetailedRange`, then jump directly to Stage 9.

### Step 3: Semantic Split Discovery

Execute the active Format Module's `## Review Scope Mapping` (`RelativeRoot` = repository root) to bind `FeatureScope` / `FeatureRange`, `DetailedScope` / `DetailedRange` (skipping Stage 9 cleanly when empty), and `ReadOnlyContextFiles`. For Preset 2 (`Feature spec only`), still bind `FeatureScope` / `FeatureRange`, `ReadOnlyContextFiles`, and `RelativeRoot`, skipping only single-file split scanning and setting detailed scope = `N/A`.

## Subflows

### Stage Specifications (Stages 5-9)

Write each stage's report to the resolved scratch directory (per the active Format Module's Scratch Reports rules), pass `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)`, the resolved scratch directory, and (when active) `DegradedSemanticOnly` to both direct-dispatch reviewers and `egm-review-loop`/`egm-synthesizer`, and notify the user in chat with its path (no chat dumps):

| Stage | Target & Context | Delegation & Standards | Report File & Delivery Rules |
| :--- | :--- | :--- | :--- |
| **5: Initial Zoom Out Review** | Active Format Module Stage 5 scope (`full file` or `FeatureScope`) + `ReadOnlyContextFiles` + `GoldfishContext` | Spawn `egm-synthesizer` (or direct) running `egm-zoom-out` (`agents/zoom_out.md`, standard `zoom-out-standard`) and `egm-inventive-catalyst` (`agents/inventive_catalyst.md`, `Mode: REVIEW`) in parallel | Write both to `zoom_out_report.md`; keep `"No false compromise detected"` when none found. |
| **6: Comprehension Test** | `full file` or `FeatureScope` + `DetailedScope` (if present) + `ReadOnlyContextFiles` (no `GoldfishContext`) | Spawn `egm-comprehension` (`agents/comprehension.md`) **directly** (never `egm-synthesizer`, which drops the paraphrase) with **no document standard** (tests self-containment; never `re-implementation-standard.md`, which asks for code detail forbidden in `FeatureRange`) | Write full output to `comprehension_report.md`: two verbatim paraphrase headings first, then findings (keep paraphrase even when there are no findings). |
| **7: Critic Review** | `FeatureRange` / `FeatureScope` + `ReadOnlyContextFiles` + `GoldfishContext` | **Interactive**: invoke [egm-review-loop](../egm-review-loop/SKILL.md) in-thread (passing `DegradedSemanticOnly` when active; `uninterrupted`: single-pass `egm-synthesizer` or direct subagents) for `[egm-design (agents/design_critic.md), egm-structural (agents/structural.md), egm-style (agents/style.md)]`, filtering `egm-structural` before dispatch when the active descriptor sets `stage7_structural: skip`, standards `{"egm-design": "feature-spec-standard", "egm-structural": "feature-spec-standard"}` | Merge active Format Module Critic Review root-session checks (`## Validation Commands`) into `critic_report.md`; unless `uninterrupted`, show Stage 7 gate (omit Option 1 in degraded semantic-only mode). |
| **8: Intermediate Zoom Out** | Active Format Module Stage 8 scope (`full file` or `FeatureScope`) + `ReadOnlyContextFiles` + `GoldfishContext` | Spawn `egm-synthesizer` (or direct `egm-zoom-out` at `agents/zoom_out.md`) with `zoom-out-standard`; include `zoom_out_report.md` path in context, auditing Comprehension/Critic additions | Write `intermediate_zoom_out_report.md`. |
| **9: Implementation Readiness Test** | `DetailedRange` / `DetailedScope` (`FeatureRange` / `FeatureScope` in `ReadOnlyContextFiles`; when both share one file, only the `FeatureRange` line span is read-only) + `GoldfishContext` *(skip cleanly when empty)* | **Interactive**: invoke [egm-review-loop](../egm-review-loop/SKILL.md) in-thread (passing `DegradedSemanticOnly` when active; `uninterrupted`: single-pass `egm-synthesizer` or direct subagents) for `[egm-implementation-readiness (agents/implementation_readiness.md), egm-codebase-details (agents/codebase_details.md), egm-style (agents/style.md)]`, standards `{"egm-implementation-readiness": "implementation-readiness-standard", "egm-codebase-details": "implementation-readiness-standard"}` | Merge active Format Module Implementation Readiness checks (`## Validation Commands`) into `implementation_readiness_report.md`; unless `uninterrupted`, show Stage 9 gate (omit Option 1 in degraded semantic-only mode). |

On direct dispatch, map standard shortnames to `resources/document_standards/<name>.md` (passing absolute paths when `<plugin-root>` was resolved); retry a failed reviewer once, else record `Failed Reviewers` (`<name>: not run`).

### Subflow: Uninterrupted Full Flow

1. Execute Stages 5 -> 6 -> 7 -> 8 -> 9 in sequence without interactive checkpoint pauses (skipping Stage 9 when `DetailedScope` / `DetailedRange` is empty, and stamping `"CLI validation skipped"` when running in degraded semantic-only mode), writing each individual stage report file to the resolved scratch directory.
2. Collect findings across all completed stage reports, consolidate into prioritized tasks (🔴 Blocker, 🟡 Major, 🟢 Nit), and build a Traceability Matrix mapping raw findings to consolidated action items. At the top of `consolidated_review_report.md`, include a compact **Intent Check** carrying forward Stage 6's verbatim `What this proposes` and `How the existing system works, per this document` paraphrase alongside a severity-by-file summary table (listing counts and affected files for Blocker, Major, and Nit) before the prioritized tasks so readers can verify cross-file intent and scan hotspots immediately. Every Blocker and every Major must include a checkable citation (target file path plus a section heading or a short quote from the target) or the explicit status word unverified. If a stage finding cites only line numbers, find the heading or quote in the target before treating it as verified. A Nit may omit a citation.
3. Write `consolidated_review_report.md` via your file-writing tool and notify the user with its path.

### Interactive Checkpoint Gates & Pause/Resume Protocol

Conclude each stage (unless `uninterrupted`) by notifying the user of the report path and presenting the single-select gate:

* **Per-Stage Question & Option 0**:
  * **Stage 5**: Question `"Stage 5 (Initial Zoom Out Review) completed. Findings written to zoom_out_report.md. How would you like to proceed?"`; Option 0 `"Proceed to next stage: Stage 6 (Comprehension Test)"`.
  * **Stage 6**: Question `"Stage 6 (Comprehension Test) completed. Findings written to comprehension_report.md. How would you like to proceed?"`; Option 0 `"Proceed to next stage: Stage 7 (Critic Review)"`.
  * **Stage 7**: Question `"Stage 7 (Critic Review) completed. Findings written to critic_report.md. How would you like to proceed?"`; Option 0 `"Proceed to next stage: Stage 8 (Intermediate Zoom Out Review)"`.
  * **Stage 8 (`Feature spec only` or empty `DetailedScope` / `DetailedRange`)**: Question `"Stage 8 (Intermediate Zoom Out) completed. High-level architecture verified. How would you like to proceed?"`; Option 0 `"Conclude review and begin detailed implementation planning"`.
  * **Stage 8 (`Interactive`, when `DetailedScope` / `DetailedRange` is non-empty)**: Question `"Stage 8 (Intermediate Zoom Out) completed. Findings written to intermediate_zoom_out_report.md. How would you like to proceed?"`; Option 0 `"Proceed to next stage: Stage 9 (Implementation Readiness Test)"`.
  * **Stage 9**: Question `"Stage 9 (Implementation Readiness Test) completed. Report written to implementation_readiness_report.md. How would you like to proceed?"`; Option 0 `"Conclude review and finalize document"`.
* **Remaining Gate Options**:
  * **Stages 5, 6, 8**: Option 1 `"I will update doc first (pause session; notify me in chat when edits are complete to re-run)"`; Option 2 `"Pause Review (save progress and exit)"`.
  * **Stages 7, 9**: Option 1 `"Resolve findings with agent (evaluate findings, propose fixes, and apply approved edits)"` *(omit Option 1 in degraded semantic-only mode)*; Option 2 `"I will update doc manually (pause session; notify me in chat when edits are complete to re-run)"`; Option 3 `"Pause Review (save progress and exit)"`.
* **Resolution Semantics (Option 1 in Stages 7 & 9)**: Run [egm-resolve](../egm-resolve/SKILL.md) in-thread on `ActiveScopeFiles` (`critic_report.md` or `implementation_readiness_report.md`, falling back to `goldfish_review_report.md`) passing `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)`, `ScratchDir`, and the active Format Module, apply approved edits inside the write boundary, refresh and re-read `ActiveScopeFiles` via `## Review Scope Mapping` (so newly created or modified bundle files and line shifts are picked up), then advance to Stage 8 (Stage 7) or conclude the review session (Stage 9), or re-run the current stage (**max 1 re-audit**).
* **Pause & Resume (Manual Doc Updates)**: Confirm in chat that review is paused for manual edits and yield immediately. When edits are done, refresh and re-read `ActiveScopeFiles` per `## Review Scope Mapping` for line shifts or newly added bundle files, apply Step 1.3 to newly added links if Step 1.3 has run, and re-run the current stage (**max 1 re-audit per stage**; on a second manual-update request, note the cap is reached, record residual findings as accepted trade-offs, auto-bind Option 0, and advance).
* **Graceful Halt (`Pause Review`)**: Halt immediately with zero tools, keeping all report files.
