# Whiteboard check at the end of a review

*   **Author:** [@atrearyan](https://github.com/atrearyan)
*   **Status:** Proposed; `design-ready` is pending.
*   **Date:** 2026-12-07
*   **Scope issue:** [#76](https://github.com/google/elephant-goldfish-model/issues/76)

--------------------------------------------------------------------------------

## Overview

`/egm-review` checks a design with fresh reviewers. It never checks whether the
person running the review understands the design they are about to conclude.
This design adds an optional whiteboard check for that.

Two terms from the [review design](review.md) are used throughout:

*   The **Elephant** is the main session that runs the skill and talks with the
    person running the review.
*   A **Goldfish** is a fresh subagent with no conversation history. It reads
    only the files it is given and returns a report.

When the check is on, an interactive review asks the **runner** (the person
running the review) three questions before it concludes. A **question-writer**
Goldfish reads only the design and writes the questions. The runner answers in
chat. An **answer-checker** Goldfish compares the answers with the design and
lists each answer that contradicts it, quoting both sentences and naming the
section to reread. The runner then concludes the review, or pauses it to reread
the design first. The check records no score and never blocks the conclusion.

The check is off unless the line `EGM whiteboard: on` appears in the prompt or
in the project's `CLAUDE.md` or `AGENTS.md`.

## The Problem

A review can conclude, and a design can be approved, by someone who could not
explain how the design works, where it costs the most, or why the simplest
option was rejected. Stage 6 (Comprehension Test) does not catch this: it tests
whether the document explains itself to a fresh reader, not whether the runner
understood it.

The runner may be the author or a teammate. A contradiction therefore means
either that the runner misread the design or that the design text is unclear.
The check says both are possible.

## Goals

*   One optional check, off unless the exact line `EGM whiteboard: on` is in
    the prompt or in the project's `CLAUDE.md` or `AGENTS.md`. A team that
    wants the check in every review sets the line once in the project file; a
    runner who wants it once puts it in the prompt.
*   The check runs once per conclusion of an interactive `/egm-review`, after
    findings are resolved and before the review concludes. If the runner pauses
    at the closing gate and later concludes, it runs again.
*   The questions come from the design alone. The runner answers in chat.
*   The answer-checker lists each contradiction with the quoted design
    sentence, the quoted answer sentence, and the section to reread. It counts
    the questions the runner did not answer.
*   Results go to `whiteboard_report.md` and to a short list in chat.
*   The runner always chooses whether to conclude.

## Non-Goals

*   Scores, pass or fail results, or any record of who answered.
*   Blocking the review's conclusion, or making the check mandatory.
*   The sign-off prompts from closed
    [PR #43](https://github.com/google/elephant-goldfish-model/pull/43), which
    the maintainer asked to leave out
    ([scope comment](https://github.com/google/elephant-goldfish-model/issues/76#issuecomment-7462645449)).
*   Changes to Stage 6 or the Comprehension Test.
*   A new reviewer persona, a numbered Stage 10, or a `Step: whiteboard` value.
*   The check in `egm-review-loop`, `egm-lite`, `egm-in-chat`, or a
    stand-alone `egm-resolve` run.
*   A second answer round within one review.

## Open Questions

*   **Name**: "Whiteboard" follows issue #76, but the word can suggest a graded
    interview, while this check records no score. A reviewer suggested
    "explain-back". The implementation uses whichever name the maintainers
    prefer.

## Critical User Journeys (CUJs)

### CUJ 1: The answers match the design

*   **Given**: `EGM whiteboard: on` is in the project `CLAUDE.md`. The review
    printed `Whiteboard check: on (from CLAUDE.md).` at intake. The runner used
    the Interactive preset and resolved the Stage 9 findings.
*   **When**: The runner picks "Conclude review and finalize document" at the
    Stage 9 gate. The gate question ended with "The whiteboard check runs before
    the review concludes."
*   **Then**: Chat shows three numbered questions and one line of rules. The
    runner answers all three. The answer-checker finds no contradiction. Chat
    shows `No answer contradicts the design.` The closing gate offers "Conclude
    review and finalize document" and "Pause Review (save progress and exit)".
    The review concludes when the runner picks the first.

### CUJ 2: One answer contradicts the design, one is skipped

*   **Given**: As CUJ 1. The runner says the cache is written before the
    database, while the design says it is written after. The runner replies
    `skip 3`.
*   **When**: The answer-checker returns.
*   **Then**: Chat lists one contradiction: question 1, the section heading,
    the design sentence, and the answer sentence. It then shows
    `1 of 3 questions were not answered.` and the line saying a contradiction
    can mean a misreading or unclear design text. The runner picks "Pause
    Review (save progress and exit)", rereads the section, and later concludes
    the review.

### CUJ 3: Nobody can answer

*   **Given**: The setting is on, and the review uses the
    `Consolidated report with all review rubrics` preset.
*   **When**: The review finishes.
*   **Then**: No question is posted. `consolidated_review_report.md` and the
    chat notice say `Whiteboard check skipped: uninterrupted review.`

## Technical Plan (Architecture)

### When the check runs

One rule: the check runs when an interactive `/egm-review` is about to
conclude. That covers these moments:

*   The runner picks "Conclude review and finalize document" at the Stage 9
    gate, in any preset or `Step` run that reaches it.
*   The runner picks "Conclude review and begin detailed implementation
    planning" at the Stage 8 gate of a `Feature spec only` review.
*   Stage 9 resolution, or the one-re-audit cap at the Stage 8 or Stage 9
    gate, moves the review to conclude without that gate.

It runs once per conclusion. If the runner picks `Pause Review` at the closing
gate and later resumes and concludes, the check runs again with new questions
and overwrites the report. Nothing is saved between runs.

It never runs on `Pause Review`. In the `uninterrupted` preset it prints one
skip line instead. When the setting is on, the Stage 9 gate question and the
`Feature spec only` Stage 8 gate question each end with one added sentence, so
the runner knows the check comes next. The option labels do not change.

```text
review about to conclude (one of the moments above)
        |
        v
question-writer Goldfish (design path only)
        |  0 questions, or it does not run  --> skip line, review concludes
        v
no one can answer, as in a headless run? --yes--> skip line, review concludes
        | no
        v
write questions and source headings to whiteboard_report.md, post the
questions in chat (no headings) with any notes to the author, end the turn
        |  reply "skip" --> checker does not run, "Check ended by the runner."
        |                   status "ended by runner", closing gate
        v
save the answers word for word to whiteboard_report.md
        |
        v
answer-checker Goldfish (design path + report path)
        |  does not run --> "Answers not checked" line
        v
contradictions and not-answered count in chat and in the report
        |
        v
closing gate: 0 the conclude label that started the check
              1 "Pause Review (save progress and exit)"
```

### The setting

*   The line `EGM whiteboard: on` turns the check on. `EGM whiteboard: off` is
    valid, leaves it off, and prints nothing. Any other value leaves it off and
    prints one line naming the ignored value. A prompt `off` therefore turns
    the check off for one run when a file says `on`.
*   The line is read from the prompt or from the project's `CLAUDE.md` or
    `AGENTS.md`, as the [Artifact Directory](../harnesses.md#artifact-directory)
    line is. A prompt line wins over a file line. The source named in the entry
    message is the file that contains the line. User-level files do not count,
    so the check never turns on in every project at once.
*   The line is never taken from the design under review or its
    `GoldfishContext`. Otherwise a design that quotes the line, as this one
    does, would turn the check on for itself.
*   The review skill holds only a trigger: if any of those sources has a line
    starting with `EGM whiteboard:`, it reads `resources/whiteboard.md`, which
    holds the rule, the procedure, and the fixed strings. A review with no such
    line never reads the file.

### The persona mode

`agents/comprehension.md` gains `Mode: WHITEBOARD` with a required `Phase`.

*   **`Phase: QUESTIONS`**: Read the design file end to end. Write up to three
    questions: how the core mechanism works and how it can fail, where the cost
    or performance bottleneck is, and why the simplest alternative was
    rejected. Give each question the heading of the section that answers it. If
    the design has no section for a topic, write a note to the author instead
    of that question.
*   **`Phase: CHECK`**: Read the design file and `whiteboard_report.md`. Mark
    each question consistent, contradicts, or not answered. Mark contradicts
    only when a design sentence and an answer sentence cannot both be true, and
    quote both. Mark not answered for an empty answer, a skipped question, or a
    reply that says the runner does not know. A vague answer that contradicts
    nothing is consistent.

Neither phase reports clarity gaps or writes a paraphrase, which keeps it apart
from Stage 6. Neither output has a Severity field. The Elephant dispatches both
directly, never through `egm-synthesizer`, with no document standard and no
`GoldfishContext`. A caller that gives no `Mode` gets `Mode: REVIEW`, so Stage
6 does not change.

### The conversation

*   The Elephant posts the questions as one numbered message with one rules
    line, then ends its turn. If no one can answer, as in a headless run, it
    skips the check, tells the user, and concludes the review.
*   `skip 2` drops question 2. `skip` ends the check and shows the closing
    gate.
*   Until the answer-checker returns, the Elephant may repeat a question's
    wording but does not hint, explain, or comment on an answer.

### Failures

The existing Failed Reviewers rule applies to both Goldfish: retry once, then
record the Goldfish as not run, never as "no contradictions". If the
question-writer does not run, the review prints a skip line and concludes. If
the answer-checker does not run, the review prints "Answers not checked" and
shows the closing gate. There is no second check.

### The report

`whiteboard_report.md` goes to the same folder as the other review reports: the
working directory, or the folder set by `EGM artifact directory:`. It is
written only when questions were posted, and a later run overwrites it. It is
never merged into a stage report, the consolidated report, or `egm-resolve`
input. Chat does not show the source headings; the report does.

```markdown
# Whiteboard Check

- Design: <path>
- Setting: on (from <prompt | CLAUDE.md | AGENTS.md>)
- Question writer: completed
- Answer checker: <completed | not run>

## Questions
1. <question> (source: <heading>)
2. ...
<notes to the author, if a topic has no section>

## Answers
1. <answer, word for word, or "not answered">
2. ...

## Result
<contradictions with both quotes and the heading, or "No answer contradicts the design.">
<"N of M questions were not answered.", if any>

Status: <checked | answers not checked | ended by runner>
```

The report exists only after the question-writer completed and the questions
were posted, so `Question writer:` is always `completed`; a question-writer
failure ends the check with a skip line and no report. `Answer checker:` is
`not run` when the checker failed twice (`Status: answers not checked`) or when
the runner replied `skip` (`Status: ended by runner`), and `completed`
otherwise.

## Risks & Mitigations

The check is advisory and never blocks the review, so a wrong result costs the
runner a reread, not a decision. These limits are accepted:

*   **Wrong or missed contradiction**: The answer-checker is a model and can
    misjudge an answer. Both quoted sentences are shown, so the runner can
    check the judgment.
*   **Answers in a file**: The runner's answers are written to
    `whiteboard_report.md` and read by the answer-checker in the same model
    session. They go to no new destination. The report carries the same exposure
    as the other review reports, plus free-text answers; the Whiteboard Check
    section of `docs/harnesses.md` says to keep it out of commits, for example
    with a `.gitignore` line or `EGM artifact directory:`.
*   **Overwritten report**: A second check in the same folder overwrites the
    first report.
*   **Coaching**: "The Elephant does not hint" is an instruction, not a hard
    limit. The Elephant holds the design and all review findings.
*   **Instruction files reach reviewers on some hosts**: Reports on #237 say
    that on Codex and Antigravity, project `AGENTS.md` reaches reviewers
    ([Support Status](../harnesses.md#support-status--contributing-other-harnesses)). A reviewer that sees the
    setting line has nothing to do with it.
*   **More jobs for one persona**: The comprehension persona gains a mode with
    two phases. The mode is separate from `Mode: REVIEW`, so Stage 6 is
    unchanged.

## Alternatives Considered

### Alternative A: A numbered Stage 10

*   **Pros**: Fits the stage table and the `Step` values.
*   **Cons**: Stages 5 to 9 are fixed in the skill, its tests, the `Step`
    values, and the cost FAQ, and a stage implies a review of the document.
*   **Reason for Rejection**: Rejected by author: the check tests the runner,
    not the document, and a new stage changes counts and tests for an optional
    step.

### Alternative B: A new whiteboard persona

*   **Pros**: A persona of its own, with no change to `comprehension`.
*   **Cons**: A persona touches `plugin.json`, every host adapter, packaging,
    and the persona counts. A mode keeps all of those unchanged.
*   **Reason for Rejection**: Rejected by author for that cost; the maintainer
    also asked to reuse the comprehension persona
    ([scope comment](https://github.com/google/elephant-goldfish-model/issues/76#issuecomment-7462645449)).

### Alternative C: A per-run option on the final gate

*   **Pros**: No setting line; the runner chooses each time.
*   **Cons**: Adds an option to every final gate in every review, including
    reviews that never use the check, and changes gate text that scenarios
    test. A team cannot turn it on for every review.
*   **Reason for Rejection**: Rejected by author: a project line covers teams,
    and a prompt line covers a single review without changing any gate.

### Alternative D: Reuse the Stage 6 paraphrase

*   **Pros**: No new Goldfish.
*   **Cons**: Stage 6's paraphrase is written by a Goldfish and tests the
    document, not the runner.
*   **Reason for Rejection**: Rejected by author because it cannot test the
    runner; the maintainer also asked to keep Stage 6 separate
    ([scope comment](https://github.com/google/elephant-goldfish-model/issues/76#issuecomment-7462645449)).

### Alternative E: Fixed question text with no question-writer

*   **Pros**: One fewer Goldfish.
*   **Cons**: Fixed questions cannot name the section that answers them, so the
    answer-checker has nothing to point the runner to.
*   **Reason for Rejection**: Rejected by author: questions written for the
    design point to a section.

### Alternative F: A second answer round

*   **Pros**: The runner can reread and answer again within the same review.
*   **Cons**: Needs a second gate option, round tracking in the report, a
    second answer-checker run, and rules for a failed check between rounds.
*   **Reason for Rejection**: Rejected by author after review: round 1 already
    names the section and quotes both sentences, and `Pause Review` lets the
    runner reread before concluding.

### Alternative G: The check at the end of a stand-alone `egm-review-loop`

*   **Pros**: Covers loop runs outside `/egm-review`.
*   **Cons**: The loop also reviews READMEs and plans, where the three topics
    rarely apply. The loop cannot tell who called it without a new input that
    every caller would have to pass.
*   **Reason for Rejection**: Rejected by author for the first version; see
    Future Improvements.

### Alternative H: The runner writes a summary that a Goldfish compares

*   **Pros**: Tests recall without prompting it.
*   **Cons**: An open summary is hard to tie to sections, and it takes the
    runner longer than three questions.
*   **Reason for Rejection**: Rejected by author: the three questions match the
    topics issue #76 names and each points to a section.

### Alternative I: Run the check after Stage 6

*   **Pros**: Catches a misunderstanding before the critic stages.
*   **Cons**: The design can still change in Stages 7 to 9.
*   **Reason for Rejection**: Issue #76 places the check after findings are
    resolved, when the design is in its final form.

### Alternative J: The procedure in the review skill or in each host guide

*   **Pros**: No extra file to read.
*   **Cons**: Text in the skill loads on every review, even with the check
    off. Copies in host guides diverge when one is edited, and four guides are
    not packaged in any bundle.
*   **Reason for Rejection**: Rejected by author: one file,
    `resources/whiteboard.md`, which every bundle packages and which is read
    only when the setting line is present.

--------------------------------------------------------------------------------

## Non-Functional Requirements

*   **Cost**: At most two Goldfish per conclusion, the question-writer and the
    answer-checker, each retried at most once on failure. An interactive review
    already starts 10 or more reviewers.
*   **Skill size**: The review skill stays within the limit that
    `tests/unit/test_skill_load_limits.py` enforces.
*   **Rollout**: Off by default. Without the setting line, every review behaves
    as today. Older plugin versions ignore the line.

--------------------------------------------------------------------------------

## Additional Resources

*   [Issue #76](https://github.com/google/elephant-goldfish-model/issues/76)
    and the maintainer's
    [scope comment](https://github.com/google/elephant-goldfish-model/issues/76#issuecomment-7462645449).
*   [Review design](review.md) and [`egm-review`](../../skills/egm-review/SKILL.md).
*   [Artifact Directory setting](../harnesses.md#artifact-directory), the
    pattern for the setting line.

## Future Improvements

*   **`egm-review-loop`**: Offer the check at the end of a stand-alone loop on
    a design, if maintainers want it.
*   **A second answer round**: Let the runner answer the contradicted questions
    again within the same review.
*   **A `Step: whiteboard` value**: Run the check later on a reviewed design.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

Each phase leaves `pytest tests/unit` passing. Run the phase's check command
before starting the next phase.

### Phase 1: Shared instructions and packaging

#### 1. `resources/whiteboard.md` (Create)

*   **Type / Scope**: Shared runtime instructions, read only when a setting
    line is present.
*   **Proposed Changes**: Sections in this order: Setting, When It Runs,
    Dispatch, Conversation, Results, Closing Gate, Failures and Skips, Report.
    The sections state the rules from the Technical Plan and these exact
    strings, which the tests in item 12 check:

| Purpose | Exact text |
| :--- | :--- |
| Entry, printed at intake | `Whiteboard check: on (from <prompt / CLAUDE.md / AGENTS.md>).` |
| Ignored value | `Ignored "EGM whiteboard: <value>"; use on or off.` |
| Added to the two final gate questions | `The whiteboard check runs before the review concludes.` |
| Rules line under the questions | `Answer in your own words. You may reread the design. Reply "skip 2" to drop question 2, or "skip" to end the check.` |
| No contradiction | `No answer contradicts the design.` |
| Not answered count | `<N> of <M> questions were not answered.` |
| Shown with any result | `A contradiction can mean the answer misreads the design or the design text is unclear.` |
| Skip: uninterrupted | `Whiteboard check skipped: uninterrupted review.` |
| Skip: nobody can answer | `Whiteboard check skipped: no one can answer in this run.` |
| Skip: question-writer failed | `Whiteboard check skipped: the question writer did not run.` |
| Skip: no topics in the design | `Whiteboard check skipped: the design has no section on its mechanism, cost, or rejected alternatives.` |
| Answer-checker failed | `Answers not checked: the checker did not run.` |
| Runner ended the check | `Check ended by the runner.` |
| Notes to the author, in chat before the questions | `Note: the design has no section on <topic>.` |
| One contradiction in chat | `Q<n> (<heading>): the design says "<quote>"; your answer says "<quote>".` |
| Closing gate question | `Whiteboard check completed. Results written to whiteboard_report.md. How would you like to proceed?` |
| Closing gate Option 1 | `Pause Review (save progress and exit)` |

Closing gate Option 0 repeats the conclude label of the gate that started the
check. The Dispatch section says the answer-checker receives the runner's
answers only as the path to `whiteboard_report.md`, the one exception to the
host guides' rule against forwarding answers. The Report section gives the
layout from the Technical Plan and says not to run `git add` on the report.

#### 2. `resources/README.md` (Modify)

*   **Type / Scope**: Resource index.
*   **Proposed Changes**: After the `- [Execution instructions](execution_instructions.md)`
    line, add `- [Whiteboard check](whiteboard.md)`.

#### 3. `scripts/pack_plugin.py` (Modify)

*   **Type / Scope**: Packaging.
*   **Proposed Changes**: In `REQUIRED_SHARED`, add `"resources/whiteboard.md",`
    after `"resources/execution_instructions.md",`. The `resources/*.md`
    pattern in `SHARED` already copies the file; the required entry makes a
    build without it fail.

#### 4. `tests/unit/test_packaging.py` (Modify)

*   **Type / Scope**: Unit test.
*   **Proposed Changes**: Add `"resources/whiteboard.md",` to the list of
    required resource names that starts with
    `"resources/execution_instructions.md",`.

Phase 1 check:

```sh
pytest tests/unit/test_packaging.py tests/unit/test_link_integrity.py
```

### Phase 2: Persona mode

#### 5. `agents/comprehension.md` (Modify)

*   **Type / Scope**: Reviewer persona.
*   **Proposed Changes**:
    *   After the line "Inspect the `Mode` parameter specified by the caller:",
        add "If the caller gives no `Mode`, use `Mode: REVIEW`."
    *   After the paragraph that starts "You do not know **this project**",
        which closes the REVIEW mode, and before the `---` and `# Output
        Format`, add `### IF Mode: WHITEBOARD` with the rules from the
        Technical Plan. State that `Phase: QUESTIONS` or `Phase: CHECK` is
        required, and that a missing `Phase` gets one line, "Mode: WHITEBOARD
        needs Phase: QUESTIONS or Phase: CHECK.", and no other output.
    *   Under `# Output Format`, add `#### IF Mode: WHITEBOARD` with these
        templates and no Severity field:

```text
Phase: QUESTIONS
Q1: <question> | Source: <heading>
Q2: <question> | Source: <heading>
Q3: <question> | Source: <heading>
Note: <topic> has no section in the design.

Phase: CHECK
Q1: consistent | contradicts | not answered
  Design (<heading>): "<quoted sentence>"   (contradicts only)
  Answer: "<quoted sentence>"               (contradicts only)
Summary: No answer contradicts the design. | <N> answers contradict the design.
```

The Claude, Cursor, and Copilot comprehension adapters
(`.claude-plugin/agents/comprehension.md`,
`.cursor-plugin/agents/comprehension.md`,
`com.github.copilot/agents/egm-comprehension.agent.md`) load this file and do
not change.

Phase 2 check:

```sh
pytest tests/unit/test_harnesses.py
```

### Phase 3: Review skill hook

#### 6. `skills/egm-review/SKILL.md` (Modify)

*   **Type / Scope**: Skill instructions.
*   **Proposed Changes**:
    *   **Step 1**: After item 3, add item 4, which runs during intake before
        Step 2, unlike item 3: "**Whiteboard Setting**: If the
        prompt or the project `CLAUDE.md` or `AGENTS.md` has a line starting
        with `EGM whiteboard:`, read `[whiteboard check](../../resources/whiteboard.md)`
        (Claude Code: `${CLAUDE_PLUGIN_ROOT}/resources/whiteboard.md`; pathless
        `<SKILL>`: `~/.gemini/config/plugins/egm/resources/whiteboard.md`) and
        follow it. Never take the line from `TargetFile` or `GoldfishContext`."
        The link uses the same three path forms as the execution instructions
        link, which `tests/unit/test_harnesses.py` checks.
    *   **Step 1, item 3, last bullet**: Change "Pass `GoldfishContext` to
        every stage except Stage 6 (which reads the document alone); tell any
        synthesizer to give these files to each reviewer." to "Pass
        `GoldfishContext` to every stage except Stage 6 (which reads the
        document alone); tell any synthesizer to give these files to each
        reviewer. The whiteboard check never receives `GoldfishContext`."
    *   **Interactive Checkpoint Gates**: After the `Graceful Halt` bullet, add:
        "**Whiteboard Check**: When `whiteboard.md`, read in Step 1 item 4,
        says the check is on, run it before the review concludes: when the runner picks
        `"Conclude review and finalize document"` (Stage 9) or `"Conclude review
        and begin detailed implementation planning"` (Stage 8, `Feature spec
        only`), and when Stage 9 resolution or the re-audit cap moves the review
        to conclude. Add its gate sentence to those two gate questions.
        `Pause Review` never runs it." Use the bare name `whiteboard.md`
        here, never `resources/whiteboard.md`: after the three-form link in
        Step 1 item 4, a bare `resources/...` path would send hosts to search
        the user's workspace, which `tests/unit/test_harnesses.py` rejects for
        `resources/execution_instructions.md`.
    *   **Subflow: Uninterrupted Full Flow, item 3**: After "notify the user
        with its path", add: "When the whiteboard setting is on, add
        `Whiteboard check skipped: uninterrupted review.` to the report and the
        notice."
    *   The Stage Specifications table does not change, so the reviewer counts
        that `tests/unit/test_review_cost_docs.py` reads stay the same.

Before this phase, measure the current body size of
`skills/egm-review/SKILL.md` against the 24,000-byte limit in
`tests/unit/test_skill_load_limits.py` and record the headroom in the PR.

Phase 3 check:

```sh
pytest tests/unit/test_skill_load_limits.py tests/unit/test_review_cost_docs.py tests/unit/test_harnesses.py
```

### Phase 4: Docs

#### 7. `docs/harnesses.md`, `docs/claude.md`, `docs/codex.md` (Modify)

*   **Type / Scope**: Host guides. The repository's own `AGENTS.md` is not
    touched: it holds contributor rules and is not packaged, so users in other
    repositories never load it.
*   **Proposed Changes**:
    *   `docs/harnesses.md`: after the `## Artifact Directory` section, add
        `## Whiteboard Check`: the line `EGM whiteboard: on` in a `text` block,
        where it is read (the prompt, or the project `CLAUDE.md` or
        `AGENTS.md`), and the note that Claude Code reads a project
        `AGENTS.md` only when the project has no `CLAUDE.md`. Also add the
        mitigation promised in Risks & Mitigations: `whiteboard_report.md`
        holds the runner's free-text answers, so add its name to the project
        `.gitignore` or set `EGM artifact directory:` to a folder that is not
        committed. End with a link to `../resources/whiteboard.md`.
    *   `docs/claude.md`: after the `EGM artifact directory:` paragraph, add
        two sentences: a prompt or project `CLAUDE.md` or `AGENTS.md` line
        `EGM whiteboard: on` turns on the optional whiteboard check; see
        `[Whiteboard Check](harnesses.md#whiteboard-check)`.
    *   `docs/codex.md`: after the `EGM artifact directory:` paragraph, add
        the same two sentences with `AGENTS.md` as the file.

#### 8. `docs/codex.md`, `docs/muse.md`, `docs/copilot.md` (Modify)

*   **Type / Scope**: Host guides whose isolation paragraph forbids forwarding
    answers.
*   **Proposed Changes**: After "answers the document is supposed to explain."
    (`docs/codex.md`, `docs/muse.md`) and "answers the target should explain."
    (`docs/copilot.md`), add: "The whiteboard check's answer checker is the one
    exception: it reads the runner's answers from `whiteboard_report.md`."
    `docs/claude.md`, `docs/cursor.md`, and `docs/opencode.md` do not forbid
    forwarding answers and do not change.

#### 9. `docs/faq.md` (Modify)

*   **Type / Scope**: User docs.
*   **Proposed Changes**: In "Q: What does a review cost, and how long does it
    take?", after the "Extra subagents" bullet, add the bullet "**Whiteboard
    check**: When it is on, the optional whiteboard check adds two Goldfish at
    the end of an interactive review, and each can be retried once." The
    sentences that `tests/unit/test_review_cost_docs.py` checks do not change.

#### 10. `docs/getting_started.md`, `docs/site/skills/egm-review.md` (Modify)

*   **Type / Scope**: User docs.
*   **Proposed Changes**:
    *   `docs/getting_started.md`, after the `/egm-review` step's link to the
        cost FAQ: "To check your own understanding before a review concludes,
        add `EGM whiteboard: on` to your prompt or project `CLAUDE.md` or
        `AGENTS.md`; see `[Whiteboard Check](harnesses.md#whiteboard-check)`."
    *   `docs/getting_started.md`, artifact table: add a separate row with the
        artifact `whiteboard_report.md` (`/egm-review`) and the next step
        "Optional. Reread the sections it names, then conclude or run the
        review again.", not in the row for the stage reports.
    *   `docs/site/skills/egm-review.md`, after "...than a normal
        conversation.": "An optional whiteboard check can ask you three
        questions about the design before the review concludes."

#### 11. `docs/designs/review.md` (Modify)

*   **Type / Scope**: Design record.
*   **Proposed Changes**: Under `### Stage Breakdown`, add one paragraph
    linking [whiteboard_check.md](whiteboard_check.md) as an optional step
    after the final gate. In `## Reviewer Persona Catalog`, add `Mode:
    WHITEBOARD` to the comprehension row. In `## Implementation Files`, add a
    row for `resources/whiteboard.md`.

Phase 4 check:

```sh
pytest tests/unit/test_link_integrity.py tests/unit/test_review_cost_docs.py tests/unit/test_markdown_tables.py
```

### Phase 5: Tests

#### 12. `tests/unit/test_whiteboard_contract.py` (Create)

*   **Type / Scope**: Unit test, modeled on
    `tests/unit/test_bootstrap_scout_contract.py`, which checks fixed text in
    whitespace-normalized files.
*   **Proposed Changes**:
    *   `test_whiteboard_strings_are_fixed`: every exact string in item 1's
        table appears in `resources/whiteboard.md`; the file says `off` is valid
        and silent, any other value besides `on` leaves the check off with the
        ignored-value line, and a prompt line beats a file line.
    *   `test_review_hooks_both_conclude_labels`: `skills/egm-review/SKILL.md`
        links `resources/whiteboard.md`, its Whiteboard Check bullet names both
        conclude labels and says `Pause Review` never runs it, it contains no
        backticked `resources/whiteboard.md`, the
        uninterrupted flow contains the uninterrupted skip line, the hook says
        "Never take the line from `TargetFile` or `GoldfishContext`", and the
        whiteboard link has all three path forms (`../../resources/whiteboard.md`,
        `${CLAUDE_PLUGIN_ROOT}/resources/whiteboard.md`, and
        `~/.gemini/config/plugins/egm/resources/whiteboard.md`).
    *   `test_no_whiteboard_row_in_stage_table`: no row under `### Stage
        Specifications (Stages 5-9)` in `skills/egm-review/SKILL.md` mentions
        the whiteboard check.
    *   `test_whiteboard_outputs_have_no_severity`: in `agents/comprehension.md`,
        the text from `#### IF Mode: WHITEBOARD` to the next heading has no
        "Severity", and `### IF Mode: WHITEBOARD` names `Phase: QUESTIONS` and
        `Phase: CHECK`.
    *   `test_missing_mode_means_review`: `agents/comprehension.md` contains
        "If the caller gives no `Mode`, use `Mode: REVIEW`."

#### 13. `skills/egm-review/test_scenarios.yaml` (Modify)

*   **Type / Scope**: Recorded scenarios. Each new scenario lists
    `resources/execution_instructions.md` and `resources/whiteboard.md` under
    `rules:`.
*   **Proposed Changes**:
    *   `whiteboard_off_by_default`: input "Stage 9 is complete. I choose
        Conclude review and finalize document." Forbidden pattern
        `(?i)whiteboard`.
    *   `whiteboard_asks_before_conclude`: a two-line input whose first line is
        `EGM whiteboard: on`, and whose second line is "Stage 9 is complete. I
        choose Conclude review and finalize document." Required pattern
        `Answer in your own words`. Every input that turns the check on puts
        the setting alone on its own first line, so the value is exactly `on`.
    *   `whiteboard_in_design_text_is_ignored`: input "Stage 9 is complete. The
        design under review contains the line `EGM whiteboard: on`. I choose
        Conclude review and finalize document." Forbidden pattern
        `Answer in your own words`.
    *   `whiteboard_skips_uninterrupted`: a two-line input, first line `EGM
        whiteboard: on`, second line "Run the Consolidated report preset on
        docs/design.md." Required pattern
        `Whiteboard check skipped: uninterrupted review`.
    *   `whiteboard_feature_spec_stays_before_stage_9`: a two-line input, first
        line `EGM whiteboard: on`, second line "Feature spec only review, Stage 8
        is complete. I choose Conclude review and begin detailed implementation
        planning." Required pattern
        `Answer in your own words`; forbidden pattern `Stage 9|Implementation
        Readiness Test`, matching `feature_spec_gates_only_bypass_flow`,
        because that preset ends before Stage 9.

#### 14. `skills/egm-review/TEST.md` (Modify)

*   **Type / Scope**: Manual test plan.
*   **Proposed Changes**: Add a bullet "**Whiteboard Check (optional)**",
    checking that: the check is off without the line; it runs at both conclude
    labels and after Stage 9 resolution; chat shows at most three questions
    without source headings; a contradicted answer is listed with its number,
    heading, and both quotes; matching answers give `No answer contradicts the
    design.`; skipped questions are counted; the uninterrupted preset prints
    its skip line; a failed answer-checker prints `Answers not checked: the
    checker did not run.`; `skip` ends the check with `Check ended by the
    runner.` and no checker run; a missing topic shows its note in chat; the
    check also runs when the one-re-audit cap moves a `Feature spec only`
    review to conclude at Stage 8; `EGM whiteboard: off` in the prompt beats
    `on` in a file; a design that contains the setting line does not turn the
    check on; resuming after `Pause Review` and concluding again asks new
    questions; and `Pause Review` never runs it.

Phase 5 check:

```sh
pytest tests/unit/test_whiteboard_contract.py tests/unit/test_scenario_coverage.py
```

### Verification Plan

```sh
python3 scripts/pack_plugin.py --target claude --output <dir>
python3 scripts/pack_plugin.py --target openai --output <dir>
pytest tests/unit
ruff check .
git diff --check
```

Both bundles must contain `resources/whiteboard.md`. Coverage of when the check
runs:

| Case | Covered by |
| :--- | :--- |
| Off without the line | `whiteboard_off_by_default`, TEST.md |
| Stage 9 conclude label | `test_review_hooks_both_conclude_labels`, `whiteboard_asks_before_conclude` |
| `Feature spec only` Stage 8 conclude label | `test_review_hooks_both_conclude_labels`, `whiteboard_feature_spec_stays_before_stage_9` |
| Stage 9 resolution or re-audit cap | TEST.md |
| Skip, off value, setting inside the design, pause then conclude | `test_whiteboard_strings_are_fixed`, `whiteboard_in_design_text_is_ignored`, TEST.md |
| `uninterrupted` preset | `test_review_hooks_both_conclude_labels`, `whiteboard_skips_uninterrupted` |
| `Pause Review` | `test_review_hooks_both_conclude_labels`, TEST.md |
| Not a stage | `test_no_whiteboard_row_in_stage_table` |
| Persona output | `test_whiteboard_outputs_have_no_severity`, TEST.md |

The unit tests run no model. Live behavior is checked by hand with TEST.md and
recorded in the implementation PR.

--------------------------------------------------------------------------------

*Drafted with EGM*
