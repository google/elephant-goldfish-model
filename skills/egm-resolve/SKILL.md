---
name: egm-resolve
license: Apache-2.0
disable-model-invocation: true
description: >-
  The Elephant resolution skill. Ingests flat deficiency reports from
  concurrent Goldfish reviewers, applies automated fixes for PROPOSE FIX
  items via UI multiple-choice gates, and presents interactive
  negotiation/re-sync checkpoints.
metadata:
  logo: assets/icon.svg
---

# Goldfish Review: Resolve

In Codex or ChatGPT, apply [Codex integration](../../docs/codex.md) preflight
before each phase. Stop and report if unreadable.
In Claude Code or Cowork, read `${CLAUDE_PLUGIN_ROOT}/docs/claude.md` first.

## Overview

This skill instructs the agent on how to operate within the primary Elephant
context window to parse flat deficiency reports from concurrent Goldfish
reviewers. It defends accurate design choices, applies automated textual
repairs, and manages interactive negotiation checkpoints.

## Prerequisites & Context Strategy

*   **Context Recommendation (Elephant Memory)**: This skill should be run in
    the persistent conversation session that generated the target document (the
    Elephant) to recall earlier reasoning and craft higher-quality fixes.

## Inputs

The caller or orchestration driver provides exactly these parameters:

*   **`TargetFile` / `ActiveScopeFiles`**: Path to a single target document or multi-file scope tuple `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)` (`RelativeRoot` = repository root) resolved via [format resolver](../../resources/formats/resolver.md).
*   **`LineRange`** (Optional): Exact line numbers (`full file` or active scope label; optional whenever `ActiveScopeFiles` carries the active range or targets a multi-file bundle).
*   **`FindingsList`**: Aggregated flat list of findings from Goldfish reviewers and root-session deterministic checks.
*   **`ActiveFormatModule`** (Optional): Path to the already-resolved Format Module when passed by a parent caller (`egm-review` / `egm-review-loop`).
*   **`ScratchDir`** (Optional): Resolved scratch directory for `goldfish_review_report.md` (per the active Format Module's Scratch Reports rules).

## Execution Workflow

### Step 1: Intake Validation & Gather Context

1.  **Hybrid Execution UX**: Detect if execution arguments are present:

    *   *Automated Mode*: If all parameters are provided, execute silently as a
        subprocess.
    *   *Standalone Human Mode*: If parameters are omitted, trigger a friendly
        onboarding flow. Prompt for one piece of input at a time, waiting for
        the user's response after each turn. Once all inputs are specified,
        display the final setup and verify the user is ready to continue.

2.  Read the *Plugin-Root Resource Paths* section of [execution instructions](../../resources/execution_instructions.md) (Claude Code: `${CLAUDE_PLUGIN_ROOT}/resources/execution_instructions.md`; pathless `<SKILL>`: `~/.gemini/config/plugins/egm/resources/execution_instructions.md`; do not apply the drafting-only section here), then read [format resolver](../../resources/formats/resolver.md) (Claude Code: `${CLAUDE_PLUGIN_ROOT}/resources/formats/resolver.md`; pathless `<SKILL>`: `~/.gemini/config/plugins/egm/resources/formats/resolver.md`) to select and read the active Format Module (or read the caller-supplied `ActiveFormatModule`; stop and report if unreadable; never resolve `../../` or `../` against `cwd`, skip unset `${CLAUDE_PLUGIN_ROOT}`, never substitute workspace files, and do not read repository format config/metadata files or run external format CLIs until the selected Format Module is read). Run the active Format Module's Step 1 preflight (`## Validation Commands`). If invoked standalone on a bundle path without caller-supplied scope tuples, bind `ActiveScopeFiles` and `ReadOnlyContextFiles` via `## Review Scope Mapping` (binding `DetailedScope` with `FeatureScope` read-only for detailed-only findings, `FeatureScope` + `DetailedScope` with canonical base specs read-only for mixed-scope reports such as `consolidated_review_report.md`, and `FeatureScope` with canonical base specs read-only otherwise). Read `ActiveScopeFiles` (or `TargetFile` at `LineRange`) and parse `FindingsList`.

### Step 2: Evaluate & Categorize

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
*   **Active Format Module deterministic & boundary rules**: Follow the active Format Module's `## Validation Commands` (resolution/non-contestable triage and pre-edit rules) and `## Write Boundary`.

### Step 3: Report Fixes

Construct the final report and save it named `goldfish_review_report.md` in the resolved scratch directory (per `docs/harnesses.md` `## Artifact Directory` and the active Format Module's Scratch Reports rules) using your file-writing tool. Use this layout:

```markdown
# Goldfish Annotated Review Report

**Target:** `[BundleRoot or TargetFile]` *(for single-file runs: `LineRange`)*
**Active Scope Files:** *(include when reviewing multiple files)*
- `<repo-relative-path>`

## Prioritized Findings & AI Suggestions

{{range findings, ordered by Severity}}
### [Issue 1] [`[ReviewerPersona]`] - Severity: [Blocker | Major | Nit]
*   **Affected Scope:** [[RelativePath]:L[Start]-L[End]]([RelativePath]#L[Start]-L[End]) ([Sub-header]) *(list each affected file when a finding spans multiple active files)*
*   **Discrepancy Description:** [copied from FindingsList]
*   **Rationale:** [copied from FindingsList]
*   ***AI Suggestion:*** [CONTEST | ESCALATE | PROPOSE FIX | DECLINE]
*   ***Justification:*** [Detailed reason]
*   ***Proposed Edit:*** *(repeat `Location` / `Change` for each affected file when a fix spans multiple active files)*
    *   Location: `[RelativePath]` — [Line/Header]
    *   Change: [Precise replacement string or deletion note]
{{end}}
```

### Step 4: Interactive Resolution Gate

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
-   **Interactive breakdown**: Reply "interactive breakdown" for a guided,
    item-by-item walkthrough in chat with detailed explanations for each
    proposed edit or contested finding before making decisions.
-   **Custom instruction / Wildcard request**: Reply with any custom
    instruction, question, or out-of-band request."*

You **MUST** immediately yield active execution by calling **zero tools** in
this turn payload. You must stop execution and go idle, waiting for the human
developer to comment on/edit the artifact or reply in the chat.

Interpret the user's action/response as follows (every edit branch below MUST stay strictly within `ActiveScopeFiles` / active `LineRange` plus new files permitted by `## Write Boundary` for the active scope outside `ReadOnlyContextFiles`, enforce `## Write Boundary` and all pre-edit rules in `## Validation Commands`, and route to Step 5 before exiting):

-   **"Auto accept" / "Accept all suggestions" / User clicks "Proceed" without
    contesting**: Apply all fixes where the AI suggestion was `PROPOSE FIX`
    strictly within `ActiveScopeFiles` / active `LineRange` (plus new files
    permitted by `## Write Boundary` for the active scope, outside
    `ReadOnlyContextFiles`), `## Write Boundary`, and pre-edit rules in
    `## Validation Commands`
    in a single batch using your file-editing tool. Any items categorized as
    `CONTEST`, `ESCALATE`, or `DECLINE` are explicitly bypassed. Then proceed
    to Step 5.
-   **"Continue to next phase" / "No changes"**: Do not apply any automated
    fixes. Then proceed to Step 5.
-   **"Interactive breakdown"**: Enter a sequential breakdown loop over ALL
    finding items (all categories except `DECLINE`):

    1.  For each item `i`, output a visible chat message formatting the full
        finding details and explanation in rich markdown:

        ```markdown
        ### Breakdown Item [i]: [Issue Title] [`[ReviewerPersona]`]
        * **Scope:** [[RelativePath]:L[Start]-L[End]]([RelativePath]#L[Start]-L[End]) ([Sub-header]) *(list each affected file when a finding spans multiple active files)*
        * **Description:** [Description]
        * **AI Suggestion:** [CONTEST | ESCALATE | PROPOSE FIX]
        * **Explanation & Justification:** [Detailed reason and background explaining why the fix is proposed or why the finding is contested]
        * **Proposed Edit:** [Precise per-file `Location` and replacement text or deletion note for each affected file]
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
        them strictly within `ActiveScopeFiles` / active `LineRange` (plus new
        files permitted by `## Write Boundary` for the active scope, outside
        `ReadOnlyContextFiles`), `## Write Boundary`, and pre-edit rules in
        `## Validation Commands` using your file-editing tool, and proceed to
        Step 5.

-   **Custom instruction / Out-of-band edit**: If the user provides targeted
    instructions, apply them strictly within `ActiveScopeFiles` / active
    `LineRange` (plus new files permitted by `## Write Boundary` for the active
    scope, outside `ReadOnlyContextFiles`), `## Write Boundary`, and pre-edit
    rules in `## Validation Commands`, then proceed to Step 5.

### Step 5: Post-Resolution Synchronization & Exit

1.  **Re-verify Target**: If changes were applied, execute the active Format Module's post-resolution checks in `## Validation Commands` and halt with raw diagnostics if unfixed blocking errors remain.
2.  **Gate `Status: resolved`**: Mark the report as resolved (add a `Status: resolved` line at the top) **only** when zero non-contestable blocking findings from the active Format Module's `## Validation Commands` remain unresolved (if the user chose `"no changes"` or skipped a non-contestable blocker, leave `Status: unresolved` and report the remaining blockers).
3.  **Handoff**: Exit cleanly back to the caller (such as `egm-review-loop`)
    with the count of accepted fixes, contested items, escalated items,
    declined items, and remaining unaddressed issues.
