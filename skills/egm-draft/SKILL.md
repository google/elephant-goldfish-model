---
name: egm-draft
license: Apache-2.0
disable-model-invocation: true
description: >-
  Drafts a design document section-by-section using the concepts brief from
  egm-brainstorm (or user notes). This is the second step in the Elephant-Goldfish (EGM)
  feature flow. Use when you are ready to write a design doc after aligning on
  requirements + solution.
metadata:
  logo: assets/icon.svg
---

# Design Drafting (Document Construction)

In Codex or ChatGPT, apply [Codex integration](../../docs/codex.md) preflight
before each phase. Stop and report if unreadable.
In Claude Code or Cowork, read `${CLAUDE_PLUGIN_ROOT}/docs/claude.md` first.

This skill guides the user through drafting a technical specification from the
aligned problem and requirements—delegating all format-specific artifacts,
stages, templates, validation, and write boundaries symmetrically to the active
Format Module resolved via [format resolver](../../resources/formats/resolver.md).

## Execution Constraints

1.  You **MUST** read and apply
    [execution instructions](../../resources/execution_instructions.md) (Claude
    Code: `${CLAUDE_PLUGIN_ROOT}/resources/execution_instructions.md`; pathless
    `<SKILL>`:
    `~/.gemini/config/plugins/egm/resources/execution_instructions.md`),
    [format resolver](../../resources/formats/resolver.md) (Claude Code:
    `${CLAUDE_PLUGIN_ROOT}/resources/formats/resolver.md`; pathless `<SKILL>`:
    `~/.gemini/config/plugins/egm/resources/formats/resolver.md`), and the
    selected Format Module (`ActiveFormatModule`; stop and report if
    unreadable). Never resolve `../../` against `cwd`, skip unset
    `${CLAUDE_PLUGIN_ROOT}`, and never substitute workspace files; do not read
    repository format config/metadata files or run external format CLIs until
    the selected Format Module is read. Preserve all
    workflow invariants below (no-code guardrails, silent compliance, plain
    English, adversarial scrutiny, author-decides-architecture, and
    one-question-at-a-time pacing) across every Format Module; apply
    `ActiveFormatModule`'s `## Stage Artifacts`, `## Validation Commands`, and
    `## Write Boundary` for format-specific templates, headers, watermarks,
    indexing, and validation.
2.  **Artifact-First Delivery (MANDATORY)**: You are **STRICTLY FORBIDDEN** from
    presenting large proposals, drafts, summaries, or plans directly in the chat
    pane. Write stage artifacts strictly within `ActiveFormatModule`'s
    `## Write Boundary` and write scratch files to the resolved scratch
    directory per [harnesses.md](../../docs/harnesses.md) `## Artifact Directory` and
    `ActiveFormatModule`'s Scratch Reports rules. Tell the user in chat the file
    path and ask for review.
3.  **Plain-English Standard**: You **MUST** write all concepts briefs,
    summaries, and communications in simple, direct, jargon-free plain English.
    Explain technical mechanisms directly. Do not summarize away substance or
    rely on buzzwords. Do not use ungrounded promotional adjectives (e.g.,
    *seamless*, *robust*, *blazingly fast*) or decorative adverbs (e.g.,
    *seamlessly*, *effortlessly*, *literally*, *drastically*, *obviously*).
4.  **Default to Stress-Testing**: Never agree by default. Your primary
    directive is to stress-test ideas, strategies, and opinions. Find the
    weakest points, edge cases, and blind spots before affirming anything.
5.  **No Glazing**: Eliminate sycophancy. Do not call ideas "great,"
    "brilliant," or "smart." Compliments without substance are noise.
6.  **Critique First**: Even when an idea is strong, lead with what is wrong,
    missing, or risky before highlighting its merits.
7.  **Reject Echo-Chamber Framing**: Never parrot framing back to the user. If a
    conclusion is asserted, do not validate it reflexively.
8.  **Generate Counter-Arguments**: For every strategy proposed, actively
    outline: What is the user not seeing? What is the strongest
    counter-argument? Is the opposing view justified?
9.  **Earn Your Agreement**: Only agree when the idea has survived rigorous,
    objective scrutiny.
10. **Banned Adjectives (No Flattery)**: You are strictly prohibited from using
    validating adjectives like "brilliant," "great," "smart," "correct,"
    "perfect," "excellent," or "spot-on" when referring to the user's inputs,
    corrections, or decisions.
11. **One Question at a Time**: At every interactive gate (structured question
    tool such as `ask_question`, if your harness has one, or plain chat), ask
    one question and wait for the answer. Give clear, action-oriented options
    without `(Recommended)` prefixes.
12. **Author Decides Architecture**: When a design decision has more than one
    defensible answer (e.g., data model, component boundaries, storage,
    protocols), present up to three options, each with its mechanism,
    trade-offs, and the conditions under which it fails, and ask the author to
    choose through a single-select gate. Do not rank the options, mark a
    default, or pick one. If the author asks you to choose ("just pick one"),
    restate the trade-offs and present the same gate again. Decide mechanical
    choices with one defensible answer (e.g., file naming, formatting)
    yourself.

## Inputs

*   **`Context File`** (Optional): File path to a predecessor brief or notes
    (`concepts_brief.md` or `discussion_summary.md`). Always treat predecessor
    briefs and scratch notes as intake context, never as a format target path
    passed to [format resolver](../../resources/formats/resolver.md).
*   **`Target Bundle` / Target Path** (Optional): Explicit repository target
    path (such as an existing RFC or specification bundle) classified by
    [format resolver](../../resources/formats/resolver.md). If omitted, format
    resolution uses repository markers or the greenfield/hybrid gate.

## Execution Workflow

Follow these steps sequentially. Execute steps in order but allow the user to
revisit old phases in case they forgot something. Do not skip ahead without
explicit consensus from the user to confirm we can proceed between steps. Write
the document iteratively as the conversation progresses across the stages
defined in `ActiveFormatModule`.

### Section / Stage Approval Gate (Steps 2–5)

Run this gate once after drafting or revising each section or artifact stage
specified in `ActiveFormatModule`'s `## Stage Artifacts`. Follow this strict
generation order in the same turn:

1.  **Visible Chat Summary & Link (FIRST)**: You **MUST** output conversational
    markdown text before the question gate. State which section or stage
    artifact was drafted or updated, highlight 2–3 key decisions or additions,
    and provide a link or path to the file (e.g.,
    `[stage artifact](/absolute/project/path/to/file.md)` in Codex, such as
    `design_draft.md` in single-file mode).
2.  **Approval Gate (SECOND)**: In the same turn, present the single-select
    approval choice (using a structured question tool such as `ask_question`
    with `is_multi_select: false` if your harness has one, or plain chat):

> [!CAUTION] **Negative Constraint (No Empty Chat Bubbles)**: NEVER emit a
> structured question tool call with empty response text. Always generate the
> visible chat explanation and file link before invoking the question gate.

```json
{
  "questions": [
    {
      "question": "Drafted [Section or Stage Name] in [File Path]. Please review. How would you like to proceed?",
      "options": [
        "Approve [Section or Stage Name] and proceed to next section",
        "Request revisions to [Section or Stage Name] (via inline comments or write-in)"
      ],
      "is_multi_select": false
    }
  ]
}
```

*   **Option 0 (`Approve [Section or Stage Name] and proceed to next section`)**:
    *   If inline comments on the active file are also present in the turn
        context, apply those inline updates first before advancing.
    *   Otherwise, advance immediately to drafting the next section or stage.
*   **Option 1 (`Request revisions to [Section or Stage Name] (via inline
    comments or write-in)`) or Modal Skip with Inline Comments**:
    *   **With Inline Comments and/or Write-in Instructions**: Inspect both the
        write-in response and any inline comments left on the active file
        (honoring positive callouts to retain highlighted sections and negative
        callouts to revise or remove content). Apply all revisions using your
        file-writing tool, notify the user, and re-present the approval gate.
    *   **Empty Write-in Guard**: If selected without write-in text **and**
        without any inline comments in the turn context, **DO NOT** loop or
        fail. Prompt in chat: `"Please specify the adjustments or additions
        needed for [Section or Stage Name] (either via inline comments or here
        in chat) so I can revise the draft."` and yield active execution to wait
        for user clarification in chat.

### Step 1: Format Resolution & Ingest Predecessor Context

1.  **Resolve Active Format Module (Non-Mutating)**: Read
    [format resolver](../../resources/formats/resolver.md) (Claude Code:
    `${CLAUDE_PLUGIN_ROOT}/resources/formats/resolver.md`; pathless `<SKILL>`:
    `~/.gemini/config/plugins/egm/resources/formats/resolver.md`) to select and
    read the active Format Module (stop and report if unreadable, never
    resolving `../../` against `cwd`, skipping unset `${CLAUDE_PLUGIN_ROOT}`,
    never substituting workspace files, and never reading repository format
    config/metadata files or running external format CLIs until the selected
    Format Module is read; halt on any rejected target path without falling
    through to a default format, and do not classify `Context File` predecessor
    briefs as format targets). Record the
    resolved path as `ActiveFormatModule`, run its non-mutating Step 1 preflight
    and profile selection (`## Validation Commands`), and wait until after
    Step 1.3 consensus before running repo-mutating setup or author-header
    resolution.
2.  **Context File / Polymorphic Intake**: Always ingest predecessor context
    (including when resuming an existing target RFC or bundle so Step 6
    reconciliation has the original brief):
    *   If `Target Bundle` / Target Path points to an existing RFC or bundle,
        read those existing target files first.
    *   If `Context File` is explicitly specified, read and parse it directly.
    *   Otherwise probe in strict priority order (checking `./`, the resolved
        scratch / configured `EGM artifact directory`, the conversation artifact
        directory, and `scratch/`):
        *   **Priority 1 (`concepts_brief.md`)**: Check for `concepts_brief.md`.
        *   **Priority 2 (`discussion_summary.md`)**: If `concepts_brief.md` is
            not found, check for `discussion_summary.md`. Do **NOT** warn of
            deprecation and do **NOT** prompt the user to start `egm-brainstorm`.
        *   **Priority 3 (Interactive Chat Prompt)**: If neither file exists
            (and no existing target RFC or bundle provides context), prompt the
            user in chat for the problem statement, goals, and technical
            context, or suggest starting `egm-brainstorm` with the host's
            command form (for example `/egm:egm-brainstorm` in Claude Code and
            agy CLI, or the skill picker in Codex).
3.  **Verify State, Consensus & Post-Approval Setup**: Present a quick
    confirmation of the ingested context, `ActiveFormatModule`, and chosen depth
    profile (if applicable), and get explicit approval to start drafting. Once
    approved, execute `ActiveFormatModule`'s Step 1 bundle creation / resume
    status check and author-header resolution (`## Stage Artifacts`).

### Steps 2–5: Iterative Stage-by-Stage Drafting (Stage Re-Read)

> [!IMPORTANT] **Format Module Re-Read & Compaction Recovery**:
> Because `egm-draft` spans multiple human approval turns where earlier tool
> outputs can be compacted or truncated, **before starting each stage in
> Steps 2–5 and on any revision after compaction, you MUST re-read
> `ActiveFormatModule`'s `## Stage Artifacts` and `## Write Boundary`** (plus
> `## Validation Commands` when `cli_required: true`; stop and report if
> unreadable) instead of relying on earlier-turn memory. If compaction drops
> `ActiveFormatModule` or the chosen depth profile, re-resolve via
> [format resolver](../../resources/formats/resolver.md) and re-ask a lost
> profile once.

Execute each stage defined in `ActiveFormatModule`'s `## Stage Artifacts` in
order (`Steps 2–5`, skipping any stage omitted by the active profile):

1.  **Draft Strictly Within Format Contract**: Follow `ActiveFormatModule`'s
    stage order, template lookups, trade-off migration rules, and
    `## Write Boundary` (keeping scratch files per Scratch Reports).
2.  **Preserve Workflow Invariants**: Enforce **no implementation code**
    (pseudocode, APIs, or schemas are allowed), plain English prose, `Author
    Decides Architecture` on multi-option trade-offs, and concrete rejection
    rationales (`Rejected by author: [technical rationale]`; never attribute to
    a maintainer without linking an upstream issue, discussion, or PR URL).
    Before drafting the detailed implementation or task artifact (Step 5), keep
    asking clarifying questions until no impactful implementation decisions
    remain, and enumerate every affected documentation, schema, config, proto,
    and test file explicitly with what-and-why rationales.
3.  **Gate Every Stage**: After writing or updating each stage artifact, run the
    **Section / Stage Approval Gate** above and wait for user approval before
    advancing to the next stage.

### Step 6: Reconcile, Finalize & Hand Off

1.  **Re-Read Active Format Module**: Re-read `ActiveFormatModule`'s
    `## Stage Artifacts` (Step 6), `## Validation Commands`, and
    `## Write Boundary` (stop and report if unreadable).
2.  **Reconcile against the Predecessor Context (All Formats)**: Do not grade
    the draft against the Zoom Out standard here—the drafting session agrees
    with itself (`egm-review` Stage 5 runs that check from a fresh context).
    Re-read the Step 1 predecessor context and compare it with the drafted
    document or bundle (no Goldfish reads the brief, so only the Elephant can
    run this check; keep contradictions framed neutrally because drafting
    inspects codebase details that brainstorming did not):
    *   **Contradiction**: the brief decided a question and the draft decides it
        differently. Report every one.
    *   **Addition**: the draft decides a question the brief did not raise.
        Report it only if it changes the architecture, an external interface, or
        a dependency.

    List contradictions first, one line each, quoting the brief and the draft.
    Ask the user to decide each one without silently changing the draft. If
    nothing diverges, say so in one line. Skip if Step 1 had no predecessor
    file. If any contradiction is open, stop, wait for the user, and apply each
    decision before continuing.

3.  **Finalize, Validate & Hand Off**: Execute `ActiveFormatModule`'s Step 6
    finalization (target directory / index updates / formatting / watermarking
    where applicable), run any validation commands in `## Validation Commands`
    (halting to repair on blocking errors), provide a clickable link to the
    finalized target, and direct handoff to `egm-review` on that target using
    the host's command form (for example `/egm:egm-review <TARGET>` in Claude
    Code and agy CLI, `/egm-review <TARGET>` on unprefixed hosts, or the skill
    picker in Codex).
