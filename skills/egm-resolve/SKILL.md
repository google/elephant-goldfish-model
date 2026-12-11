---
name: egm-resolve
license: Apache-2.0
disable-model-invocation: true
description: >-
  The Elephant resolution skill. Resolves Goldfish review findings via two
  modes: Propose Resolutions (batch-triage into goldfish_review_report.md with
  auto-accept or step-through review) and Interactive Walkthrough (guided
  item-by-item Blocker/Major discussion into resolve_decisions.md before
  confirmed batch editing).
metadata:
  logo: assets/icon.svg
---

# Goldfish Review: Resolve

In Codex or ChatGPT, apply [Codex integration](../../docs/codex.md) preflight
before each phase. Stop and report if unreadable.
In Claude Code or Cowork, read `${CLAUDE_PLUGIN_ROOT}/docs/claude.md` first.

## Overview

This skill operates in the main conversation (the Elephant) to resolve findings
produced by Goldfish reviewers. It supports two modes—selected at Step 1 before
any edits or patch reports are written—so mode-specific instructions are loaded
on demand from [`references/`](references/propose_resolutions.md):

*   **Propose Resolutions** ([`references/propose_resolutions.md`](references/propose_resolutions.md)):
    Evaluates findings upfront (`CONTEST`, `ESCALATE`, `PROPOSE FIX`, `DECLINE`),
    writes `goldfish_review_report.md`, and gates batch or step-by-step edits.
*   **Interactive Walkthrough** ([`references/interactive_walkthrough.md`](references/interactive_walkthrough.md)):
    Skips upfront patch generation and walks the author one item at a time
    through `Blocker` and `Major` findings from one or more review reports,
    maintaining an in-place `resolve_decisions.md` ledger before applying
    confirmed edits.

## Prerequisites & Context Strategy

*   **Context Flexibility**: Works cleanly in the conversation where
    `/egm-review` or drafting ran (retaining design rationale) or in a fresh
    session (re-reading `TargetFile`, `ReportFiles`, and cited repository files
    directly).

## Inputs

The caller or user provides:

*   **`TargetFile`**: Absolute or relative path to the target document.
*   **`LineRange`** *(Optional, default `full file`)*: Exact line numbers or
    `full file`.
*   **`FindingsList` or `ReportFiles`**: Either an inline aggregated list of
    findings (from `egm-review-loop` / automated callers) or one or more
    Markdown review report files (`consolidated_review_report.md`,
    `zoom_out_report.md`, `critic_report.md`, `implementation_readiness_report.md`,
    etc.).
*   **`Mode`** *(Optional: `propose` | `walkthrough`)*: Selects **Propose
    Resolutions** or **Interactive Walkthrough**.

## Execution Workflow

### Step 1: Intake Validation & Mode Selection

1.  **Intake**:
    *   *Automated / Inline Mode*: If `TargetFile` and an inline `FindingsList`
        are supplied (such as from `egm-review-loop` or a Stage 7/9 gate),
        default `LineRange` to `full file` if omitted and proceed without extra
        onboarding prompts.
    *   *Standalone Human Mode*: If `TargetFile` or report inputs are omitted,
        prompt for missing inputs (or discover review reports in the artifact
        directory, working directory, or `scratch/` and confirm them with the
        user).
2.  **Mode Routing**:
    *   If `Mode` is explicitly `propose` → read
        [`references/propose_resolutions.md`](references/propose_resolutions.md)
        and execute Steps 2–4.
    *   If `Mode` is explicitly `walkthrough` → read
        [`references/interactive_walkthrough.md`](references/interactive_walkthrough.md)
        and execute Sections 1–4.
    *   If `Mode` is omitted and the caller passed an inline `FindingsList`
        (Automated Mode) → default directly to **Propose Resolutions**: read
        `TargetFile` at `LineRange`, read
        [`references/propose_resolutions.md`](references/propose_resolutions.md),
        and execute Steps 2–4 with zero extra prompts.
    *   If `Mode` is omitted in an interactive human run (or when `ReportFiles`
        are supplied) → prompt the user to choose:
        1.  **Propose Resolutions**: Evaluate findings upfront into
            `goldfish_review_report.md`, then auto-accept, comment, or step
            through proposed edits.
        2.  **Interactive Walkthrough**: Walk through `Blocker` and `Major`
            findings one by one with trade-off options, log settled decisions in
            `resolve_decisions.md`, handle remaining `Nit`s, then confirm and
            apply edits.

        Yield and wait for the user's choice, then read **only** the selected
        reference file (`references/propose_resolutions.md` or
        `references/interactive_walkthrough.md`).

### Step 5: Post-Resolution Synchronization & Exit

Executed after either mode finishes applying (or skipping) edits to
`TargetFile`:

1.  **Re-verify Target**: If changes were made to `TargetFile`, re-read it to
    verify structural coherence, balanced code fences, and valid Markdown.
2.  **Update Report Status**: If `goldfish_review_report.md` was generated in
    **Propose Resolutions** mode, mark it resolved by adding `Status: resolved`
    at the top. If `resolve_decisions.md` was written in the working directory
    (outside an artifact/scratch directory), remind the user not to commit it.
3.  **Handoff / Summary**: Exit cleanly back to the caller (such as
    `egm-review-loop`) or the user with the summary counts (accepted/resolved
    edits, contested/waived/auto-resolved items, escalated items, and any
    remaining unaddressed issues).
