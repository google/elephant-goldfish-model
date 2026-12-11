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

This skill guides the user through drafting a technical specification based on
the aligned problem and requirements from the brainstorm phase—defaulting to a
`classic` single-file design document (`docs/designs/<feature>.md`), or
delegating to another Format Module resolved via `resources/formats/resolver.md`
(such as `resources/formats/openspec.md` or a trusted host-registered
descriptor).

## Execution Constraints

1.  You **MUST** read and apply the execution instructions in
    `resources/execution_instructions.md`. When a non-`classic` Format Module
    resolved via `resources/formats/resolver.md` is active, its
    `## Stage Artifacts`, `## Validation Commands`, and `## Write Boundary`
    override classic-only `*Drafted with EGM*` watermarking, `Author` headers,
    `SITEMAP.md` indexing, and `references/design_doc.md` templates, while
    preserving no-code guardrails, silent compliance, and one-question-at-a-time
    pacing.
2.  **Artifact-First Delivery (MANDATORY)**: You are **STRICTLY FORBIDDEN** from
    presenting large proposals, drafts, summaries, or plans directly in the chat
    pane. In the default `classic` baseline, write `design_draft.md` to the
    resolved scratch directory (the harness artifact directory or configured
    `EGM artifact directory: <path>` outside `openspec/`, else the working
    directory outside `openspec/`, else `<OPENSPEC_ROOT>/` with the
    outside-working-directory confirmation gate — **never** inside `openspec/`).
    When another Format Module is active, write stage artifacts strictly inside
    its `## Write Boundary` and keep any scratch files outside `openspec/`. Tell
    the user in chat the file path and ask for review.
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

*   **`Context File` or Target Bundle** (Optional): File path to a predecessor
    document (`docs/designs/<feature_name>.md`, `concepts_brief.md`, or
    `discussion_summary.md`) or a Format Module target bundle (for example
    `openspec/changes/<slug>/`). If omitted, the skill consumes predecessor
    context (`concepts_brief.md` or `discussion_summary.md`).

## Execution Workflow

Follow these steps sequentially. Execute steps in order but allow the user to
revisit old phases in case they forgot something. Do not skip ahead without
explicit consensus from the user to confirm we can proceed between steps. Write
the document iteratively as the conversation progresses between sections or
Format Module artifact stages.

### Section Approval Gate (Steps 2–5)

In the default `classic` baseline, run this gate after drafting each section in
`design_draft.md`. When a non-`classic` Format Module is active, run this gate
once per artifact stage specified in its `## Stage Artifacts`. Follow this
strict generation order in the same turn:

1.  **Visible Chat Summary & Link (FIRST)**: You **MUST** output conversational
    markdown text before the question gate. State which section or stage
    artifact was drafted or updated, highlight 2–3 key decisions or additions,
    and provide a link or path to the file (e.g.,
    `[design draft](/absolute/project/design_draft.md)` in Codex).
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

1.  **Resolve Active Format Module**: Load `resources/formats/resolver.md` and
    load the selected Format Module (built-in `resources/formats/classic.md`,
    `resources/formats/openspec.md`, or a trusted host-registered descriptor;
    halting on any rejected path without falling through to `classic`). When a
    non-`classic` Format Module is selected, execute its Step 1 preflight,
    profile selection, and bundle setup or resume rules from
    `## Stage Artifacts` and `## Validation Commands`.
2.  **Context File / Polymorphic Intake**: If `Context File` is specified, read
    and parse it directly (alongside existing bundle files when resuming a
    multi-file Format Module target). Otherwise discover predecessor context in
    strict priority order:
    *   **Priority 1 (`concepts_brief.md`)**: Check `./concepts_brief.md`, the
        conversation artifact directory, or `scratch/concepts_brief.md`.
    *   **Priority 2 (`discussion_summary.md`)**: If `concepts_brief.md` is not
        found, check `./discussion_summary.md`, the conversation artifact
        directory, or `scratch/discussion_summary.md`. Do **NOT** warn of
        deprecation.
    *   **Priority 3 (Interactive Chat Prompt)**: If neither file exists, prompt
        the user in chat for the problem statement, goals, and technical
        context, or suggest starting `egm-brainstorm` with the host's command
        form (for example `/egm:egm-brainstorm` in Claude Code and agy CLI, or
        the skill picker in Codex).
3.  **Verify State & Consensus**: Present a quick confirmation of the ingested
    context (and active Format Module) and get explicit approval to start
    drafting.
4.  **Resolve Author (`classic` baseline; skipped if overridden by the active
    Format Module)**: Use the `Author` from the ingested brief if it has one.
    Otherwise use `git config user.name`, then `GIT_AUTHOR_NAME`. If neither is
    set, prompt the user in chat and record it in the document header.

### Steps 2–5: Iterative Drafting (Classic Baseline or Active Format Module Stages)

If a non-`classic` Format Module is active, execute the stage-by-stage drafting
order, live template lookups, trade-off migration, and approval gates specified
in its `## Stage Artifacts` (within its `## Write Boundary`), then proceed to
Step 6. Otherwise, execute the default `classic` single-file baseline below:

#### Step 2: Draft Overview, Goals & Problem Statement

1.  Frame the business problem and user pain points ("The Problem", "Overview",
    "Goals", and "Non-Goals") in plain English Markdown following
    `references/design_doc.md`, emphasizing the *why* over the *how*.
2.  Save this initial draft to `design_draft.md` in the resolved scratch
    directory (no chat dumps) and present the Section Approval Gate for
    `Overview & Goals`.

#### Step 3: Draft Technical Plan

1.  Describe the proposed architecture, new components, modified files, API
    changes, and Mermaid/ASCII data-flow diagrams in clear prose.
2.  Update `design_draft.md` with the "Technical Plan" section (no chat dumps)
    and present the Section Approval Gate for `Technical Plan`.

#### Step 4: Draft Alternatives

1.  Read rejected alternatives from `Alternatives Weighed` in the ingested
    context (do not rely on memory; if absent, ask the user which alternatives
    were rejected and why).
2.  Write "Alternatives Considered" in plain English, recording author
    rejections as `Rejected by author: [technical rationale]` (never
    `Rejected by maintainer` unless linking an upstream issue, discussion, or PR
    URL).
3.  Update `design_draft.md` (no chat dumps) and present the Section Approval
    Gate for `Alternatives Considered`.

#### Step 5: Draft Implementation

1.  Draft one unified "Detailed Implementation Plan" enumerating EVERY file to
    create, modify, or delete with concrete rationale, relative links
    (`./sub/README.md`, `../sibling/README.md`), and verification steps (**NO
    implementation code**; pseudocode, APIs, or schemas are allowed).
2.  Update `design_draft.md` (no chat dumps) and present the Section Approval
    Gate for `Detailed Implementation`.

### Step 6: Write Design Document Finalization

1.  **Reconcile against the Predecessor Context (All Formats)**: Do not grade
    the draft against the Zoom Out standard here (`egm-review` Stage 5 runs that
    check from a fresh context). Re-read the Step 1 predecessor context and
    compare it with the drafted document or bundle:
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

2.  **Active Non-`classic` Format Module Finalization**: If a non-`classic`
    Format Module is active, skip Steps 6.3–6.6 below and execute the active
    Format Module's Step 6 finalization, validation commands (halting to repair
    on blocking errors), and `egm-review` handoff from `## Stage Artifacts` and
    `## Validation Commands`.

3.  **Target Directory (`classic` baseline)**: If the user specified a target
    directory or file, use it. Otherwise, probe the workspace for existing
    design directories (from `Context File` directory, `docs/designs/`, or
    `<project>/docs/designs/`), bind `[DiscoveredPath]` (defaulting to
    `docs/designs/`), and present a single-select gate:

    ```json
    {
      "questions": [
        {
          "question": "Where should the design be saved?",
          "options": [
            "Save to detected directory: [DiscoveredPath]",
            "Specify custom target directory"
          ],
          "is_multi_select": false
        }
      ]
    }
    ```

    *   **Option 0**: Set `<DESIGN_DIR>` to `[DiscoveredPath]`.
    *   **Option 1**: Set `<DESIGN_DIR>` to the supplied path (if empty
        write-in, prompt in chat and yield execution).

4.  **Update Design Index (`classic` baseline)**: If `<DESIGN_DIR>/SITEMAP.md`
    exists, register the new design there (Link, Date, Author, Components,
    Description); otherwise register in `<DESIGN_DIR>/README.md` if it exists.

5.  **Write & Format (`classic` baseline)**: Write `design_draft.md` to
    `<DESIGN_DIR>/<FEATURE>.md` following [template](references/design_doc.md)
    (including `*Drafted with EGM*`), with clean standard Markdown formatting,
    valid table syntax, and balanced code fences.

6.  **Handoff (`classic` baseline)**: Provide a clickable link to the finalized
    design and recommend that the user review it by starting `egm-review` on
    `<DESIGN_PATH>` with the host's command form (for example
    `/egm:egm-review <DESIGN_PATH>` in Claude Code and agy CLI, or the skill
    picker in Codex).
