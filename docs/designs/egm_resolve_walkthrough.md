# EGM Resolve: Interactive Walkthrough Mode

*   **Author:** Elise Ewing ([@eewing314](https://github.com/eewing314))
*   **Status:** Draft
*   **Date:** 2026-12-11

--------------------------------------------------------------------------------

## Overview

This design extends [`egm-resolve`](../../skills/egm-resolve/SKILL.md) with a second operating mode—**Interactive Walkthrough**—alongside its existing batch-triage mode (**Propose Resolutions**). In the Elephant-Goldfish Model ([`docs/designs/architecture.md`](architecture.md)), the main coding session ("Elephant") holds project context while isolated subagents ("Goldfish") review a design document cold and write severity-tagged findings (`Blocker`, `Major`, `Nit`).

When an author selects **Interactive Walkthrough**, `/egm-resolve` skips upfront patch generation and guides the author one item at a time through `Blocker` and `Major` findings from one or more review reports. Before presenting each item, the agent re-reads cited lines in the target design document and relevant repository files, frames design trade-offs as concrete options with explicit costs (or proposes a direct fix for objective defects), and discusses them in plain chat so the author can ask clarifying questions, challenge premises, or revise earlier calls. Both the target document and source reports remain read-only during discussion; settled decisions are maintained in place inside a lightweight `resolve_decisions.md` ledger and auto-tagged as `design decision` vs. `implementation detail`. After an end-of-flow check for remaining `Nit` items, `/egm-resolve` presents a single consolidated edit summary—including persisting `design decision` rationales into the target design artifact so future cold Goldfish reviews do not re-litigate settled calls—waits for confirmation, and applies the approved changes directly to the target document.

## The Problem

Running [`egm-review`](../../skills/egm-review/SKILL.md)—especially its **Uninterrupted Full Flow** preset (which runs all five review stages without pausing and produces `consolidated_review_report.md`)—can produce dozens of findings across multiple reviewer personas. Today, [`egm-resolve`](../../skills/egm-resolve/SKILL.md) only offers one workflow: it evaluates every finding upfront, generates a `goldfish_review_report.md` with pre-written `Proposed Edit` patches, and then pauses at Step 4 (where `"Interactive breakdown"` steps through those pre-proposed patches one by one). Authors who want to think through architectural findings interactively hit four gaps:

1.  **Upfront patch anchoring**: Because Steps 2–3 pre-categorize every finding (`PROPOSE FIX`, `CONTEST`, `ESCALATE`, `DECLINE`) and write a single `Proposed Edit` before talking to the author, `"Interactive breakdown"` frames each item as `Accept / Skip / Discuss` on one pre-chosen patch instead of weighing architectural options and trade-offs.
2.  **In-memory decision state**: `"Interactive breakdown"` tracks decisions only in an in-memory checklist. Multi-day reviews, context compactions, or session restarts lose prior decisions unless they are written to disk.
3.  **No cross-item ripple updates**: When an author cuts scope mid-review (for example, deferring a feature mode or dropping a rollout phase), static lists continue presenting downstream findings tied to the cut scope.
4.  **Limited report intake and Nit control**: `egm-resolve` expects a single `FindingsList` for one `LineRange` and silently skips `DECLINE` Nits during `"Interactive breakdown"`, with no built-in multi-report intake (`zoom_out_report.md` + `critic_report.md`) or end-of-flow choice for remaining `Nit` items.

## Goals

*   Extend [`egm-resolve`](../../skills/egm-resolve/SKILL.md) with an upfront two-mode split (**Propose Resolutions** vs. **Interactive Walkthrough**), keeping the default **Propose Resolutions** workflow inlined in `SKILL.md` (avoiding repeated reference reads across multi-stage `/egm-review` runs) and loading only **Interactive Walkthrough** on demand from [`skills/egm-resolve/references/interactive_walkthrough.md`](../../skills/egm-resolve/references/interactive_walkthrough.md).
*   Preserve 100% backward compatibility for existing `/egm-review` Stage 7/9 gates, [`egm-review-loop`](../../skills/egm-review-loop/SKILL.md), and automated callers: invoking `/egm-resolve` with inline findings and no explicit `Mode` defaults to **Propose Resolutions**.
*   Accept one or more Markdown review reports containing findings labeled `Blocker`, `Major`, or `Nit`, opening every walkthrough by explicitly listing the target document, all report files under review, skipped non-severity sections, and severity counts.
*   Walk `Blocker` then `Major` findings one at a time in report order, grounding each item in current target lines and live repository files, framing trade-offs as concrete options with costs, and holding `Nit` items for an end-of-flow choice.
*   Maintain a lightweight, human-editable `resolve_decisions.md` ledger updated in place on disk (auto-tagging each entry as `design decision` vs. `implementation detail`, user-overridable inline) while keeping the target document and source reports read-only until explicit final confirmation, and route `design decision` rationales into the target design artifact during apply so cold Goldfish reviews do not re-raise settled trade-offs.
*   Support mid-walkthrough detours, clarifying questions verified against live files, inline revisions to earlier decisions, dynamic ripple pruning with visible inline notices, and explicit resume-or-start-fresh handling across sessions.

## Non-Goals

*   **Adding a new top-level slash command or skill icon**: All new behavior lives inside `egm-resolve`.
*   **Changing batch `Propose Resolutions` semantics**: Automated callers and users who choose **Propose Resolutions** continue receiving `goldfish_review_report.md` and Step 4 batch resolution (`Comment`, `Auto accept`, `Continue`, `Custom instruction`) unchanged; the legacy pre-patched `"Interactive breakdown"` one-by-one loop in Step 4 is retired and replaced by **Interactive Walkthrough** (with a `"walkthrough"` handoff option at Step 4 so users arriving via `/egm-review` Stage 7/9 or `egm-review-loop` can still switch to one-by-one discussion).
*   **Running new Goldfish reviewers**: `egm-resolve` consumes existing review outputs; it does not spawn review subagents.
*   **Triaging unlabeled sections**: Narrative sections without `Blocker`, `Major`, or `Nit` labels (such as the Stage 6 Naive-Reader Paraphrase produced by [`egm-comprehension`](../../agents/comprehension.md), execution summary tables, or traceability matrices) are skipped with an intake notice rather than turned into synthetic findings.
*   **Requiring a new or isolated session**: Walkthrough mode runs in the active conversation (including the session where `/egm-review` ran) or in a fresh session without checking session history.

## Critical User Journeys (CUJs)

### CUJ 1: Consolidated Report Walkthrough & Direct Apply

*   **Given**: The author ran `/egm-review` (Uninterrupted Full Flow) on `docs/designs/feature.md`, generating `consolidated_review_report.md` with 5 Blockers, 7 Majors, 4 Nits, and a Stage 6 Naive-Reader Paraphrase.
*   **When**: The author runs `/egm-resolve` on `docs/designs/feature.md` and `consolidated_review_report.md` and selects **Interactive Walkthrough**.
*   **Then**:
    1.  The agent loads `skills/egm-resolve/references/interactive_walkthrough.md`, states the target document and report file under review, notes that unlabeled sections (including the Stage 6 paraphrase) are skipped, reports `12` queued items (`5` Blockers, `7` Majors) with `4` Nits held for the end, and presents Item `1 / 12`.
    2.  Before each item, the agent re-reads cited lines in `docs/designs/feature.md` (and relevant code if referenced), presents concrete Options A/B/C with costs (or a direct fix for objective defects), and waits in plain chat.
    3.  After each decision, the agent writes the entry to `resolve_decisions.md` (auto-tagged `design decision` or `implementation detail`), prints a 1–2 line confirmation showing the tag so the author can override it inline, and presents the next item in the same turn.
    4.  After Item `12 / 12`, the agent shows a decision tally, asks how to handle the `4` Nits (walk through, batch-apply safe style/typo Nits, or skip), presents the consolidated edit plan (including where `design decision` rationales—such as rejected trade-offs or waived Majors—will be persisted in `docs/designs/feature.md`), and applies edits to `docs/designs/feature.md` only after explicit user confirmation.

### CUJ 2: Multi-Report Intake, Scope-Cut Ripple & Inline Revision

*   **Given**: The author has two per-stage reports (`zoom_out_report.md` and `critic_report.md`) for `docs/designs/feature.md`.
*   **When**: The author invokes `/egm-resolve` with both files in **Interactive Walkthrough** mode, cuts a feature phase during Item `3 / 10`, asks a factual question about the codebase on Item `4`, and later revises Item `2`.
*   **Then**:
    1.  The agent lists `docs/designs/feature.md`, `zoom_out_report.md`, and `critic_report.md` upfront, qualifies any colliding finding IDs as `<report-stem>:<index>`, and queues all `Blocker` items before `Major` items.
    2.  The scope cut is recorded under `## Cross-Cutting Directives` in `resolve_decisions.md`; obsoleted downstream items are marked `AUTO-RESOLVED` and announced immediately in a visible inline bullet so the author can veto any item without an extra blocking turn.
    3.  The codebase question is answered by reading live repository files; the revision to Item `2` updates Item `2`'s existing entry in place inside `resolve_decisions.md` while `docs/designs/feature.md` remains untouched until final confirmation.

### CUJ 3: Resuming or Restarting Across Sessions

*   **Given**: `resolve_decisions.md` already exists on disk from an earlier session or prior review round.
*   **When**: The author invokes `/egm-resolve` in **Interactive Walkthrough** mode.
*   **Then**: The agent detects the existing `resolve_decisions.md` and explicitly asks whether to **resume** from its logged decisions or **start fresh** (overwriting it), rather than silently reusing stale decisions.

### CUJ 4: Backward-Compatible Automated Resolution

*   **Given**: [`egm-review-loop`](../../skills/egm-review-loop/SKILL.md) or `/egm-review` Stage 7/9 invokes `egm-resolve` with `TargetFile`, `LineRange`, and inline `FindingsList` (and no `Mode`).
*   **When**: `egm-resolve` starts.
*   **Then**: It defaults immediately to **Propose Resolutions** (inlined in `skills/egm-resolve/SKILL.md` Steps 2–4, with zero extra reference reads or upfront prompts), preserving existing `CONTEST` / `ESCALATE` / `PROPOSE FIX` / `DECLINE` behavior and `goldfish_review_report.md` output.

## Technical Plan (Architecture)

```text
                TargetFile + ReportFile(s) or inline FindingsList
                                      │
                                      ▼
                     [skills/egm-resolve/SKILL.md]
                       Step 1: Intake & Mode Routing
                        ├── Automated / inline FindingsList (no Mode) -> Propose Resolutions
                        └── Interactive / ReportFile(s) (no Mode)     -> Prompt Mode
                                      │
                 ┌────────────────────┴────────────────────┐
                 ▼                                         ▼
    Propose Resolutions (inlined in SKILL.md) references/interactive_walkthrough.md
    (Steps 2–4 batch triage; zero extra reads) 1. Scope banner (skip non-severity w/ notice)
     - Evaluate & categorize                   2. Resume-or-fresh check if ledger exists
     - Write goldfish_review_report.md         3. Queue: Blockers -> Majors (hold Nits)
     - Step 4 gate (Auto accept /              4. Per-item plain-chat loop (verify -> options/fix
       Comment / handoff to Walkthrough)          -> update resolve_decisions.md in place -> next)
                 │                             5. Inline ripple-pruning notice on scope cuts
                 │                             6. End-of-flow Nits gate -> confirm & apply edits
                 └────────────────────┬────────────────────┘
                                      ▼
                     [skills/egm-resolve/SKILL.md]
                  Step 5: Post-Resolution Verification & Exit
```

### 1. Component Layout & Skill Size Budget

Every AI coding host ("harness", such as Antigravity, Claude Code, Codex, Cursor, OpenCode, or Copilot CLI; see [`docs/harnesses.md`](../harnesses.md)) loads `skills/egm-resolve/SKILL.md` when the user invokes `/egm-resolve`. To keep the skill body well under the 24,000-byte load limit enforced by [`tests/unit/test_skill_load_limits.py`](../../tests/unit/test_skill_load_limits.py) while avoiding repeated reference-file reads across multi-stage `/egm-review` runs, `egm-resolve` splits into two files:

*   **`skills/egm-resolve/SKILL.md`**: Harness preamble (two lines routing Claude Code/Cowork to `docs/claude.md` and Codex/ChatGPT Work to `docs/codex.md`), `disable-model-invocation: true` frontmatter (so the skill runs only when explicitly invoked by the user), shared `Inputs` (`TargetFile`, optional `LineRange`, `FindingsList` or `ReportFiles`, optional `Mode: propose | walkthrough`), Step 1 intake & mode selection, inlined **Propose Resolutions** Steps 2–4 (zero extra file reads on repeated `/egm-review` Stage 7/9 or `egm-review-loop` calls), and shared Step 5 post-resolution verification & exit.
*   **`skills/egm-resolve/references/interactive_walkthrough.md`**: The walkthrough workflow defined in Sections 2–4 below, loaded on demand only when **Interactive Walkthrough** is selected (with an explicit instruction in `SKILL.md` to reuse it if already in context rather than re-reading). Packaged automatically via `skills/*/references/*.md` in [`scripts/pack_plugin.py`](../../scripts/pack_plugin.py) and explicitly pinned in `REQUIRED_SHARED`.

### 2. Walkthrough Intake, Finding IDs & Discovery

*   **Inputs & Discovery**: Accepts `TargetFile` plus one or more Markdown `ReportFiles` containing findings labeled `Blocker`, `Major`, or `Nit`. When `ReportFiles` are omitted in interactive runs, the agent scans the harness artifact directory, then the working directory, then `scratch/` for known EGM report filenames (`consolidated_review_report.md`, `*_report.md`), lists all discovered files, and asks the user to confirm before starting.
*   **Upfront Scope Banner**: Every walkthrough opens by listing `TargetFile` and every `ReportFile` under review, explicitly naming any skipped non-severity sections (sections lacking `Blocker`, `Major`, or `Nit` labels, such as a Stage 6 Naive-Reader Paraphrase or summary tables), and printing counts (`X` Blockers, `Y` Majors queued; `Z` Nits held for the end).
*   **Deterministic Finding IDs**: Preserve a finding's explicit ID when unique across all supplied reports (for example, `CAI-01` or `S7-DES-1`). When reports use generic headings that can collide across files (for example, `### [Issue 1]`), qualify the ID as `<report-stem>:<index>` (for example, `critic_report:1`, `zoom_out_report:1`).
*   **Queue Ordering & Empty Queue**: Order findings strictly `Blocker` → `Major`, preserving report order within each bucket. If `0` Blockers and `0` Majors exist, report any skipped sections and jump straight to the end-of-flow Nits check (or exit cleanly if `0` findings exist).
*   **Resume vs. Start Fresh**: Whenever `resolve_decisions.md` already exists on disk, always prompt the user to either **resume** from its logged entries or **start fresh** (overwriting the file), rather than auto-resuming silently.

### 3. Current-State Decision Ledger (`resolve_decisions.md`)

*   **Location & Read-Only Target**: Written to the harness's artifact/scratch directory if configured (see [`docs/harnesses.md`](../harnesses.md)), or the working directory otherwise—with a reminder not to commit scratch files to version control. Both `TargetFile` and `ReportFiles` remain read-only until final confirmation.
*   **In-Place Updates (Conflict-Free State)**: Each finding `<ID>` has at most one entry under `## Item Decisions`. When the user revises an earlier decision, update that item's existing bullet in place (optionally appending `(revised)`) so `resolve_decisions.md` never holds conflicting directives for the same ID.
*   **Canonical Status Vocabulary**: Use strictly three statuses everywhere (ledger, summary tally, and apply step):
    *   `RESOLVED`: concrete edit directive to apply to `TargetFile`.
    *   `WAIVED`: intentional no-change or deferred item, with brief rationale.
    *   `AUTO-RESOLVED`: superseded by a logged `Cross-Cutting Directive` or an earlier item decision.
*   **Decision Scope Tagging (`design decision` vs. `implementation detail`)**: Auto-tag each entry without adding a separate per-item classification prompt (echoing the tag in the 1–2 line confirmation so the author can flip it inline at any time):
    *   `design decision`: architectural, scope, or policy trade-offs (Option A/B/C calls), `Cross-Cutting Directives`, and `WAIVED` `Blocker`/`Major` findings whose rationale needs to survive cold Goldfish reviews and implementation sessions.
    *   `implementation detail`: tactical or editorial repairs (broken links, missing flags/paths, wording/style fixes, and `Nit` items).

```markdown
# Review Walkthrough Decision Log

- **Target:** `<TargetFile>`
- **Source Report(s):** `<ReportFile1>`, `<ReportFile2>`

## Cross-Cutting Directives
- **<Directive Title> (<YYYY-MM-DD>):** <Scope cut or architectural rule and affected areas>

## Item Decisions
- **<ID> (<Blocker|Major|Nit>) [<design decision|implementation detail>] — RESOLVED:** <Concrete edit directive + affected lines/sections>
- **<ID> (<Blocker|Major|Nit>) [<design decision|implementation detail>] — WAIVED:** <Rationale or deferral note>
- **<ID> (<Blocker|Major|Nit>) [<design decision|implementation detail>] — AUTO-RESOLVED:** <Prior directive/item that settled it>

## Nit Policy
- <Walked individually | Batch-apply safe style/typo Nits | Skip all Nits>
```

### 4. Per-Item Grounded Discussion, Ripple Pruning & Apply Step

For each queued item `i / N` (keeping `N` fixed to the initial Blocker+Major count and skipping pruned IDs with a brief note rather than renumbering mid-run):

1.  **Read Current Evidence First**: Re-read the cited lines/sections of `TargetFile`—and relevant repository files when a finding makes a codebase claim—before presenting the item. Do not rely solely on report summaries.
2.  **Adaptive Framing**:
    *   *Design, scope, or policy trade-off*: State the concrete gap with clickable file/line links and present 2–3 concrete **Options (A / B / C)**, each with its benefit and explicit cost or counter-argument.
    *   *Objective defect (broken link, missing flag, contradiction)*: State the verified defect and propose the direct fix, asking to confirm or adjust.
    *   *Process caveat or weak finding*: Call out why it may be contestable or non-blocking upfront.
3.  **Plain-Chat Turn-Taking & Live Verification**: End each item with a direct question in plain chat (avoiding structured multiple-choice modal dialogs during the item loop) so the user can ask clarifying questions, challenge premises, zoom out, or revisit an earlier item. On any pushback or factual question, verify against live files before replying—no reflexive agreement or validating praise.
4.  **Dynamic Ripple Pruning (Inline Notice + Veto)**: When a user decision cuts scope or shifts an upstream premise, record it under `## Cross-Cutting Directives`, mark obsoleted downstream items `AUTO-RESOLVED` in `resolve_decisions.md`, trim partially affected items to only what remains, and immediately announce every auto-resolved ID and reason in a visible inline bullet so the user can veto or revisit any item without an extra blocking turn.
5.  **Tight Cadence**: After each user call, update `resolve_decisions.md`, echo a 1–2 line *"Logged `<ID>` (`<design decision|implementation detail>`): ..."* confirmation, and present the next undecided item in the same turn.
6.  **End-of-Flow Nits Gate, Design Decision Persistence & Confirmed Apply**:
    *   Once all Blockers and Majors are settled, print the tally (`RESOLVED`, `WAIVED`, `AUTO-RESOLVED`) and link to `resolve_decisions.md`.
    *   If `Nit` items remain, ask the user to pick one of three paths: (a) walk through Nits using a separate `Nit 1 / K` counter, (b) let `egm-resolve` batch-propose/apply safe style & typo Nits using the already-loaded `ReportFiles`, or (c) skip all Nits.
    *   Collect all `Cross-Cutting Directives` and `[design decision]` entries (including `WAIVED` design decisions) and route their rationales into `TargetFile`—preferring existing sections (`## Alternatives Considered` for rejected options/trade-offs, `## Non-Goals` for scope cuts or deferred features, or the affected design section) and proposing a concise `## Design Decisions` subsection only when no matching section exists. Leave `[implementation detail]` entries limited to their direct edits (if `RESOLVED`) or ledger-only (if `WAIVED`/`AUTO-RESOLVED`).
    *   Present a consolidated summary of all planned edits derived from `resolve_decisions.md` (calling out persisted `design decision` additions distinctly, plus any delegated Nits), wait for explicit user confirmation, apply the edits to `TargetFile` in one batch, and execute shared Step 5 verification and exit.

## Alternatives Considered

### Alternative A: Standalone `/egm-review-walkthrough` Skill Handing Off to Unmodified `/egm-resolve`

*   **Pros**: Leaves `skills/egm-resolve/SKILL.md` untouched and avoids adding a mode selector to `egm-resolve`.
*   **Cons**: Duplicates `egm-resolve`'s resolution surface as an additional top-level skill (adding packaging, icon accessibility, docs, and site maintenance), forces a fragile prompt-header handoff into unmodified `egm-resolve` (whose Step 2–4 flow still runs `Evaluate & Categorize` and pauses at Step 4), drops the original Nit findings unless `ReportFiles` are re-supplied, and leaves `egm-resolve`'s existing `"Interactive breakdown"` loop unimproved.
*   **Reason for Rejection**: Integrating both modes into `egm-resolve` eliminates the cross-skill handoff failure mode, keeps Nit payloads in scope, and fixes the root resolution skill instead of adding a competing command.

### Alternative B: Replace `Propose Resolutions` Outright Instead of Offering Two Modes

*   **Pros**: Single code path inside `egm-resolve` with no upfront mode selector.
*   **Cons**: Breaks automated callers (`egm-review-loop` and existing `egm-resolve` test scenarios) and removes the fast batch `goldfish_review_report.md` + `"auto accept"` workflow for small or mechanical review rounds where item-by-item discussion is unnecessary.
*   **Reason for Rejection**: Keeping **Propose Resolutions** as the automated/inline default while adding **Interactive Walkthrough** preserves backward compatibility and serves both quick-patch and deep-design reviews.

### Alternative C: Edit `TargetFile` Incrementally After Each Walkthrough Item

*   **Pros**: Removes the final batch-apply step.
*   **Cons**: Revising an earlier decision or cutting scope mid-walkthrough requires rolling back partial edits to `TargetFile`, and earlier edits shift line numbers for every remaining finding cited in the review report(s).
*   **Reason for Rejection**: Keeping `TargetFile` read-only until all decisions settle in `resolve_decisions.md` preserves report line accuracy throughout the walkthrough and makes inline revisions trivial.

### Alternative D: Separate Internal Helper Skills for Each Resolution Mode

*   **Pros**: In harnesses that track and clean up loaded skills via a native skill-invocation tool, delegating each mode to its own sub-skill could avoid accumulating duplicate reference reads across repeated `/egm-resolve` calls.
*   **Cons**: Under EGM's multi-harness contract ([`docs/claude.md`](../claude.md)), all EGM skills retain `disable-model-invocation: true`, which causes Claude Code's `Skill` tool to refuse invoking them and fall back to plain file reads of `SKILL.md` anyway—yielding zero skill-cleanup benefit. Dropping `disable-model-invocation: true` exposes helper skills to model auto-discovery and user slash-command menus across harnesses (and adds per-skill `agents/openai.yaml`, `assets/icon.svg`, `test_scenarios.yaml`, `TEST.md`, and manifest/packaging entries).
*   **Reason for Rejection**: Inlining **Propose Resolutions** (the mode invoked repeatedly across `/egm-review` Stages 7/9 and `egm-review-loop`) directly into `SKILL.md` eliminates multi-stage reference re-reads (~11 KB body, well under the 24,000-byte limit) while keeping **Interactive Walkthrough** (typically run once per session) as a single on-demand reference file with a reuse-if-already-loaded rule and zero extra skills in the user flow.

## Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
| :--- | :--- | :--- | :--- |
| **Security & prompt-enforced write boundary** (untrusted review reports or checked-out files in a write-capable root session) | Low | Medium | State explicitly in the skill that keeping `TargetFile` read-only during walkthrough is prompt-enforced (not sandbox-enforced) and indirect prompt injection from repository files shares the host harness's workspace trust boundary; gate all `TargetFile` writes on explicit final user confirmation. |
| **Context-window growth on long walkthroughs** (chat-based loop vs. Artifact-First UX) | Medium | Medium | Keep per-item cards concise (never dump full review reports into chat) and persist current state in `resolve_decisions.md` so the author can pause and resume cleanly in a fresh session if context degrades. |
| **Untracked `resolve_decisions.md` committed accidentally** in harnesses without an artifact directory | Low | Low | Write to the harness's artifact/scratch directory when configured; otherwise remind the user at intake and exit not to commit `resolve_decisions.md`. |
| **`egm-resolve/SKILL.md` exceeds the 24,000-byte load limit** (`test_skill_load_limits.py`) | Low | Medium | Keep **Propose Resolutions** inlined in `SKILL.md` (~10 KB after retiring Step 4's legacy breakdown loop) so multi-stage `/egm-review` calls do zero extra reference reads, and keep **Interactive Walkthrough** (~9 KB) in `skills/egm-resolve/references/interactive_walkthrough.md` loaded on demand (with a reuse-if-already-loaded rule). |
| **Unlabeled persona output yields zero queued items** | Low | Low | Explicitly list all skipped non-severity sections at intake and exit cleanly with a clear explanation rather than fabricating findings. |

## Non-Functional Requirements

*   **Multi-Harness Compatibility**: Preserves `skills/egm-resolve/SKILL.md`'s existing harness preamble (`docs/codex.md` / `${CLAUDE_PLUGIN_ROOT}/docs/claude.md`) and `disable-model-invocation: true`, requiring only file read/write and chat (no shell commands or new subagents).
*   **Packaging & Size Limits**: `skills/egm-resolve/SKILL.md` body remains `<= 24,000` bytes (`tests/unit/test_skill_load_limits.py`); `skills/egm-resolve/references/interactive_walkthrough.md` is explicitly required by [`scripts/pack_plugin.py`](../../scripts/pack_plugin.py) and verified in [`tests/unit/test_packaging.py`](../../tests/unit/test_packaging.py).
*   **Rollout & Rollback**: Backward-compatible extension of `egm-resolve`. Reverting the implementation PR restores single-mode `egm-resolve` with zero user migration.

## Future Improvements

*   **Optional Stage 6 Paraphrase Sanity Check**: Offer an opt-in Item `0` check summarizing any mismatch between [`egm-comprehension`](../../agents/comprehension.md)'s Naive-Reader Paraphrase and the author's intent before entering the severity queue.
*   **Status Stamping on `resolve_decisions.md`**: Add optional `Status: applied` stamping in Step 5 if users want automatic detection of completed vs. in-progress ledgers without an explicit resume-vs-fresh prompt.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

Implementation proceeds in **two independently verifiable, CI-green phases**.

### Phase 1: Two-Mode `egm-resolve`, Mode References, Packaging & Unit Tests

#### 1. `skills/egm-resolve/SKILL.md` (**Modify**)

*   **Type / Scope**: Core Skill Prompt (Markdown, body `<= 24,000` bytes).
*   **Proposed Changes**:
    *   Keep existing frontmatter (`name: egm-resolve`, `license: Apache-2.0`, `disable-model-invocation: true`), updated `description` mentioning both **Propose Resolutions** and **Interactive Walkthrough**, and the two-line harness preamble (`../../docs/codex.md` and `${CLAUDE_PLUGIN_ROOT}/docs/claude.md`).
    *   Expand `## Inputs` to accept `TargetFile`, optional `LineRange` (default `full file`), `FindingsList` or 1+ `ReportFiles`, and optional `Mode` (`propose` | `walkthrough`).
    *   Update `### Step 1: Intake Validation & Mode Selection`:
        *   If invoked in Automated Mode (or with inline `FindingsList` and no `Mode`), default immediately to **Propose Resolutions** (inlined in Steps 2–4 below) with zero extra reference reads.
        *   If invoked interactively (or with `ReportFiles` and no `Mode`), prompt the user to select **Propose Resolutions** (execute Steps 2–4 inline) or **Interactive Walkthrough** (load `references/interactive_walkthrough.md`, reusing it if already in context).
    *   Keep **Propose Resolutions** Steps 2–4 (`Evaluate & Categorize` with `CONTEST` / `ESCALATE` / `PROPOSE FIX` / `DECLINE`, `Report Fixes` to `goldfish_review_report.md`, and `Interactive Resolution Gate`) inlined inside `SKILL.md`, replacing Step 4's legacy `"Interactive breakdown"` memory-checklist loop with a clean `"walkthrough"` handoff into `references/interactive_walkthrough.md`.
    *   Retain shared `### Step 5: Post-Resolution Synchronization & Exit` (structural/markdown verification of `TargetFile`, status update on `goldfish_review_report.md` when present, and summary exit counts).

#### 2. `skills/egm-resolve/references/interactive_walkthrough.md` (**Create**)

*   **Type / Scope**: Mode Reference Prompt (Markdown).
*   **Proposed Changes**: Implement the Interactive Walkthrough protocol specified in Technical Plan Sections 2–4:
    *   Constraints: anti-sycophancy / plain-English rules, prompt-enforced read-only discipline on `TargetFile` and `ReportFiles` until final confirmation, plain-chat turn-taking (no modal dialogs in the per-item loop), and live file verification on pushback.
    *   Intake & Discovery: artifact dir → working dir → `scratch/` report discovery with user confirmation when `ReportFiles` are omitted; upfront scope banner naming all files under review and skipped non-severity sections; deterministic `<report-stem>:<index>` IDs on collisions; strict `Blocker` → `Major` queue (holding Nits); explicit resume-vs-fresh prompt whenever `resolve_decisions.md` exists; clean empty-queue handling.
    *   Per-Item Loop: fixed `N` counter, just-in-time reads of `TargetFile` and referenced repo files, adaptive framing (Options A/B/C with costs vs. direct fix vs. contestable note), in-place updates to `resolve_decisions.md` using the 3-status schema (`RESOLVED`, `WAIVED`, `AUTO-RESOLVED`) and auto-assigned scope tags (`design decision` vs. `implementation detail`, user-overridable inline), inline `AUTO-RESOLVED` notice with user veto on `Cross-Cutting Directives`, and 1–2 line confirmation + immediate advance.
    *   End-of-Flow Nits Gate & Apply: decision tally, 3-option Nits prompt (`Nit 1 / K` walkthrough / batch-propose safe style & typo Nits from `ReportFiles` / skip all Nits), routing of `Cross-Cutting Directives` and `[design decision]` rationales into `TargetFile` (`## Alternatives Considered`, `## Non-Goals`, or `## Design Decisions`), consolidated edit summary, explicit confirmation gate, single batch apply to `TargetFile`, and handoff to shared Step 5.

#### 3. `scripts/pack_plugin.py` (**Modify**)

*   **Type / Scope**: Runtime Package Builder (Python).
*   **Proposed Changes**: Add `"skills/egm-resolve/references/interactive_walkthrough.md"` to `REQUIRED_SHARED` (alongside `skills/egm-bootstrap/references/*` and `skills/egm-draft/references/design_doc.md`). `SHARED` already includes `"skills/*/references/*.md"`.

#### 4. `tests/unit/test_packaging.py` (**Modify**)

*   **Type / Scope**: Runtime Packaging Unit Tests (Python).
*   **Proposed Changes**: In `test_runtime_bundle_is_complete_and_reproducible`, assert `"skills/egm-resolve/references/interactive_walkthrough.md"` is present in both `claude` and `openai` bundles.

#### 5. `skills/egm-resolve/test_scenarios.yaml` (**Modify**)

*   **Type / Scope**: Behavioral Scenario Suite (YAML, checked for structure by `tests/unit/test_scenario_coverage.py`).
*   **Proposed Changes**: Keep existing scenarios `resolve_findings_gate` and `escalate_uncheckable_contest` unchanged (verifying backward compatibility of default `Propose Resolutions`), and append 6 scenarios following the required keys (`scenario_id`, `description`, `eval_type: "deterministic"`, `system_prompt.skill_file: "skills/egm-resolve/SKILL.md"`, `turns[].{user_input, assertions}`):
    1.  `walkthrough_mode_prompt`: interactive invocation with report file and no `Mode` offers `Propose Resolutions` vs. `Interactive Walkthrough`.
    2.  `walkthrough_intake_and_skip_notice`: consolidated + multi-report intake lists all files, notifies skipped non-severity sections, queues `Blocker` → `Major`, and holds `Nit`s.
    3.  `walkthrough_options_and_readonly_target`: design trade-off item presents concrete options with costs, updates `resolve_decisions.md`, and makes zero edits to `TargetFile`.
    4.  `walkthrough_scope_cut_ripple`: cross-cutting scope cut logs under `## Cross-Cutting Directives` and emits an inline `AUTO-RESOLVED` notice for obsoleted downstream items.
    5.  `walkthrough_inline_revision_and_resume_prompt`: revisiting an earlier item updates its entry in place (no duplicate ID); existing `resolve_decisions.md` triggers a resume-vs-fresh prompt.
    6.  `walkthrough_nits_gate_and_confirmed_apply`: completing Blockers/Majors presents the 3-option Nits check and gates final `TargetFile` edits on explicit user confirmation.
    7.  `step4_walkthrough_handoff`: replying `"walkthrough"` at the Step 4 `Propose Resolutions` gate hands off to **Interactive Walkthrough** rather than running a legacy breakdown loop.
    8.  `walkthrough_design_decision_routing`: trade-offs and waived Majors are auto-tagged `design decision` (mechanical fixes `implementation detail`), and the final confirmation plan routes `design decision` rationales into `TargetFile`.

#### 6. `skills/egm-resolve/TEST.md` (**Modify**)

*   **Type / Scope**: Manual Verification Plan (Markdown).
*   **Proposed Changes**: Add a manual walkthrough verification section with concrete pass/fail assertions for each check:
    *   `Propose Resolutions` backward compatibility when invoked with inline findings (passes without mode prompt).
    *   Single consolidated report + multi-report intake banner lists exact target/report paths and skipped sections.
    *   `git diff <TargetFile>` stays empty throughout the entire walkthrough until explicit final confirmation.
    *   Revising an earlier item leaves exactly one bullet for that ID in `resolve_decisions.md`.
    *   Existing `resolve_decisions.md` triggers a resume-vs-fresh prompt before modifying the ledger.
    *   Confirmed apply edits `TargetFile` to match every `RESOLVED` entry and passes Step 5 structural checks.

*   **Phase 1 Checkpoint**: Run `python -m pytest tests/unit && ruff check .` and confirm all checks pass.

---

### Phase 2: Documentation Updates

#### 7. `docs/getting_started.md` (**Modify**)

*   **Type / Scope**: User Workflow Guide (Markdown).
*   **Proposed Changes**: Under `### Core Loop` step 3 (`/egm-review`), add a brief note explaining `/egm-resolve`'s two modes (`Propose Resolutions` for batch patching and `Interactive Walkthrough` for guided item-by-item decision triage into `resolve_decisions.md`).

#### 8. `docs/designs/review.md` (**Modify**)

*   **Type / Scope**: Living Design Specification (Markdown).
*   **Proposed Changes**: Under `## The Interactive Resolution Engine (egm-resolve)` and `## Implementation Files`, document the two-mode split (inlined `Propose Resolutions` in `SKILL.md` plus `skills/egm-resolve/references/interactive_walkthrough.md` loaded on demand), cross-linking [`egm_resolve_walkthrough.md`](egm_resolve_walkthrough.md).

#### 9. `docs/designs/README.md` (**Modify**)

*   **Type / Scope**: Design Spec Index (Markdown).
*   **Proposed Changes**: Update the `egm_resolve_walkthrough.md` entry status once Phase 1 and Phase 2 land.

*   **Phase 2 Checkpoint**: Run `python -m pytest tests/unit && ruff check .` and verify `test_marketplace_resolves_shared_package`, `test_runtime_bundle_is_complete_and_reproducible`, and `test_relative_markdown_links_resolve_on_disk` pass (`distributions/claude/` is no longer checked into `main` following `#394`; `scripts/pack_plugin.py` builds runtime bundles on demand).

### Verification Plan

Run from the repository root after each phase (matching `.github/workflows/tests.yml`):

*   **Offline Unit Tests**:
    ```bash
    python -m pytest tests/unit
    ```
    Verifies YAML frontmatter (`test_frontmatter.py`), scenario file structure (`test_scenario_coverage.py`), the 24,000-byte skill body load limit (`test_skill_load_limits.py`), harness and marketplace manifests (`test_harnesses.py`), reproducible Claude and OpenAI runtime bundles containing `skills/egm-resolve/references/interactive_walkthrough.md` (`test_packaging.py`), relative Markdown link resolution (`test_link_integrity.py`), and single-line Markdown table integrity (`test_markdown_tables.py`).
*   **Static Linting**:
    ```bash
    ruff check .
    ```
*   **Manual End-to-End Walkthrough Verification**: Execute the pass/fail checklist in `skills/egm-resolve/TEST.md` against one `consolidated_review_report.md` and one multi-report pair (`zoom_out_report.md` + `critic_report.md`), verifying empty `git diff <TargetFile>` prior to final confirmation, single-entry inline ledger updates in `resolve_decisions.md`, resume-vs-fresh prompting, and accurate batch application of all `RESOLVED` directives.

--------------------------------------------------------------------------------

<!-- Provenance: Indicates initial structural drafting via EGM. -->

*Drafted with EGM*
