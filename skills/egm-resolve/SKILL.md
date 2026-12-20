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
any edits or patch reports are written:

*   **Propose Resolutions** *(inlined in Steps 2–4 below)*:
    Evaluates findings upfront (`CONTEST`, `ESCALATE`, `PROPOSE FIX`, `DECLINE`),
    writes `goldfish_review_report.md`, and gates batch or step-by-step edits.
    Keeping this default mode inline avoids re-reading a reference file across
    repeated `/egm-review` stages and `egm-review-loop` iterations.
*   **Interactive Walkthrough** ([`references/interactive_walkthrough.md`](references/interactive_walkthrough.md)):
    Loaded on demand when selected; skips upfront patch generation and walks the
    author one item at a time through `Blocker` and `Major` findings from one or
    more review reports, maintaining an in-place `resolve_decisions.md` ledger
    before applying confirmed edits.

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
    *   If `Mode` is explicitly `propose` → execute Steps 2–4 below.
    *   If `Mode` is explicitly `walkthrough` → load
        [`references/interactive_walkthrough.md`](references/interactive_walkthrough.md)
        (if it is already loaded in the current conversation context, reuse it
        rather than re-reading the file) and execute Sections 1–4.
    *   If `Mode` is omitted and the caller passed an inline `FindingsList`
        (Automated Mode) → default directly to **Propose Resolutions**: read
        `TargetFile` at `LineRange` and execute Steps 2–4 below with zero extra
        prompts.
    *   If `Mode` is omitted in an interactive human run (or when `ReportFiles`
        are supplied) → prompt the user to choose:
        1.  **Propose Resolutions**: Evaluate findings upfront into
            `goldfish_review_report.md`, then auto-accept, comment, or step
            through proposed edits.
        2.  **Interactive Walkthrough**: Walk through `Blocker` and `Major`
            findings one by one with trade-off options, log settled decisions in
            `resolve_decisions.md`, handle remaining `Nit`s, then confirm and
            apply edits.

        Yield and wait for the user's choice. For **Propose Resolutions**,
        execute Steps 2–4 below. For **Interactive Walkthrough**, load
        [`references/interactive_walkthrough.md`](references/interactive_walkthrough.md)
        only if it is not already in context.

### Step 2: Evaluate & Categorize (Propose Resolutions)

Follow Steps 2–4 when `Mode` is `propose` (or defaulted from Automated Mode /
inline `FindingsList`).

Give each finding exactly one category:

*   **CONTEST**: The critique is inaccurate or relies on a misunderstanding of
    the codebase. Cite evidence that the reviewer could read: a file and
    symbol, or a decision recorded in the document.
*   **ESCALATE**: The critique is inaccurate, but the evidence is outside every
    file the reviewer could read (for example, a team convention or a verbal
    decision). State that fact. Do not fix the finding. Give it to the user.
*   **PROPOSE FIX**: The critique is valid. Define precise textual replacements
    or structural formatting adjustments to resolve the gap.
*   **DECLINE**: The finding is a Nit. Record it. Do not fix it. You can use
    PROPOSE FIX for a Nit if the fix is worth it.

Apply these rules:

*   **A contest must be checkable.** "This was intentional" is not evidence.
    If you cannot cite evidence the reviewer could read, use ESCALATE or
    PROPOSE FIX.
*   **Do not add context only to satisfy a reviewer.** Add context when a human
    reader of the document needs it. If only a zero-context subagent needs it,
    use ESCALATE.
*   **Do not contest a comprehension gap.** If a fresh reader could not follow
    the document, the document is missing context.
*   **Do not change a severity.** If you think a Blocker is a Nit, CONTEST it
    and state the reason.
*   You wrote the document under review. A wish to contest is not evidence
    that the reviewer is wrong.

### Step 3: Report Fixes (Propose Resolutions)

Construct the final report and save it named
`goldfish_review_report.md` in the working directory (or your harness's artifact directory, if it has one)
using your file-writing tool. Use this layout:

```markdown
# Goldfish Annotated Review Report

**Target:** `[TargetFile]` (`[LineRange]`)

## Prioritized Findings & AI Suggestions

{{range findings, ordered by Severity}}
### [Issue 1] [`[ReviewerPersona]`] - Severity: [Blocker | Major | Nit]
*   **Affected Scope:** [Lines Start-End]([RelativePath]#L[Start]-L[End]) ([Sub-header])
*   **Discrepancy Description:** [copied from FindingsList]
*   **Rationale:** [copied from FindingsList]
*   ***AI Suggestion:*** [CONTEST | ESCALATE | PROPOSE FIX | DECLINE]
*   ***Justification:*** [Detailed reason]
*   ***Proposed Edit:***
    *   Location: [Line/Header]
    *   Change: [Precise replacement string or deletion note]
{{end}}
```

### Step 4: Interactive Resolution Gate (Propose Resolutions)

If any finding is `ESCALATE`, list those findings first in the chat message.
They need the user's knowledge, not only approval.

Before proceeding, output a visible chat message to the user: *"I have compiled
the audit findings into `goldfish_review_report.md`. Please review the findings there and choose how you would like to
proceed:

-   **Comment directly on the file**: Review `goldfish_review_report.md` in
    chat or the file and leave comments/edits to approve, reject, or contest
    specific items.
-   **Auto accept**: Reply "auto accept" to batch-apply all proposed fixes
    (skipping contested items).
-   **Continue to next phase**: Reply "continue" or "no changes" to proceed
    without applying fixes.
-   **Step through proposed edits**: Reply "step through proposed edits" (or
    "interactive breakdown") to review each proposed edit or contested finding
    one by one in chat before making decisions.
-   **Custom instruction / Wildcard request**: Reply with any custom
    instruction, question, or out-of-band request."*

You **MUST** immediately yield active execution by calling **zero tools** in
this turn payload. You must stop execution and go idle, waiting for the human
developer to comment on/edit the artifact or reply in the chat.

Interpret the user's action/response as follows:

-   **"Auto accept" / "Accept all suggestions" / User clicks "Proceed" without
    contesting**: Apply all fixes where the AI suggestion was `PROPOSE FIX`
    directly to `TargetFile` at `LineRange` in a single batch using
    your file-editing tool. Any items categorized as `CONTEST`, `ESCALATE`, or
    `DECLINE` are explicitly bypassed. Then proceed to Step 5.
-   **"Continue to next phase" / "No changes"**: Do not apply any automated
    fixes. Then proceed to Step 5.
-   **"Step through proposed edits"** (or **"Interactive breakdown"**): Enter a
    sequential loop over ALL finding items (all categories except `DECLINE`):

    1.  For each item `i`, output a visible chat message formatting the full
        finding details and explanation in rich markdown:

        ```markdown
        ### Breakdown Item [i]: [Issue Title] [`[ReviewerPersona]`]
        * **Scope:** [Lines Start-End]([RelativePath]#L[Start]-L[End]) ([Sub-header])
        * **Description:** [Description]
        * **AI Suggestion:** [CONTEST | ESCALATE | PROPOSE FIX]
        * **Explanation & Justification:** [Detailed reason and background explaining why the fix is proposed or why the finding is contested]
        * **Proposed Edit:** [Precise replacement text or deletion note]
        ```

        Then prompt the user in chat for their decision on this item (calling
        **zero tools** and going idle):

        *   If `PROPOSE FIX`: Ask the user to reply with **Accept proposed
            fix**, **Skip / ignore**, or **Discuss**.
        *   If `CONTEST`: Ask the user to reply with **Skip / agree with
            contest**, **Overrule contest (propose fix)**, or **Discuss**.
        *   If `ESCALATE`: Ask the user to reply with **Confirm (no change)**,
            **Add the fact to the document**, or **Discuss**.

    2.  Record the user's decisions in an internal memory checklist (e.g., *Item
        1: Accepted*, *Item 2: Ignored*, *Item 3: Overruled*). **Do NOT call any
        file editing tools during this sequential loop.**

    3.  Once all items have been decided, summarize the accepted edits, execute
        them using your file-editing tool, and proceed to Step 5.

-   **Custom instruction / Out-of-band edit**: If the user provides targeted
    instructions, apply them and proceed to Step 5.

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
