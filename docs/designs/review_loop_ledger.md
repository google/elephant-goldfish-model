# Review Loop Run Record and Status Ledger

*   **Author:** [@mbachaud](https://github.com/mbachaud)
*   **Status:** Draft
*   **Date:** 2026-11-15

--------------------------------------------------------------------------------

## Overview

`egm-review-loop` decides each round whether the round is clean, and when the
loop stops (`skills/egm-review-loop/SKILL.md`, §2.4). Those decisions live
only in the Elephant's context, and each round's report overwrites the one
before. This design keeps each round's report files in one folder per run and
adds a short append-only `ledger.md` that records why the loop stopped. It
changes skill instructions, their test scenarios, and documentation. It adds
no scripts, hooks, or runtime code.

This is a first step. Tracking which findings were re-opened or settled across
rounds is left to later work (see Non-Goals).

Tracking issue: [#278](https://github.com/google/elephant-goldfish-model/issues/278).

## The Problem

Each round, the synthesizer writes `goldfish_review_report.md` with a Reviewer
Status table. `egm-resolve` then overwrites the same file with its annotated
layout, and the next round overwrites it again. In direct dispatch there is no
synthesizer report at all. After context compaction or a new session, no file
shows what reviewers raised in earlier rounds, or why the loop reported
"converged", stopped at the cap, or was halted.

The Elephant decides whether a round is clean before it applies that round's
fixes (§2.4). `egm-resolve` pauses at Step 4 for human input, and the context
can be compacted during that wait. Today the clean decision, the reviewer
status, and the findings that blocked the round are not written down, so they
can be lost before the loop acts on its stop check.

## Goals

*   Each round's review report and resolve report (when resolve runs) survive
    the run under round-numbered names in one run folder. None overwrites
    another.
*   Each finding heading in a round's resolve report starts with its finding
    id, so an id in the ledger can be found in the round files.
*   `ledger.md` gets one round block per round (a heading and a one-row
    table), written before resolve yields to the user: the reviewers that
    completed and did not run, whether the round was clean, the ids of the
    findings that made it not clean, and the §2.4 stop result.
*   The ledger records how the run ended and who decided: converged, the
    user's answer at cap or churn, or a manual halt.
*   The completion message names the run folder.
*   After compaction, the run folder shows the finding ids, the reviewer
    status, each finding's decision, and the next checkpoint. A checkpoint
    still waiting for the user is asked again, never assumed.
*   This design does not change the convergence, cap, and churn rules in
    §2.4, or which findings count as settled. It records what those rules
    decided. Where §2.4 leaves a case open, the design states the reading it
    uses (see Open Questions).

## Non-Goals

*   Changing the convergence, cap, churn, or settled rules.
*   Re-opening behavior: recording which finding in a later round matches an
    earlier one, and whether a settled finding is re-opened.
    [#344](https://github.com/google/elephant-goldfish-model/pull/344)
    proposed a rule for this but was closed without merging, so the work has
    no current owner. The ledger records the Elephant's clean decision and the
    findings that blocked it, not the matching behind that decision.
*   A per-finding status history (one ledger row per resolve decision). The
    per-finding outcome for a round stays in that round's resolve report.
*   Hooks, scripts, hashes, or any new runtime code. Read-only enforcement
    stays with host tool limits
    ([#261](https://github.com/google/elephant-goldfish-model/issues/261),
    [#262](https://github.com/google/elephant-goldfish-model/issues/262)).
*   Resume. The ledger is a record, not state the loop restores from. After
    compaction the Elephant reads it only to find the checkpoint that is
    waiting, and asks it again. It does not pick up a round part-way.
    [#63](https://github.com/google/elephant-goldfish-model/issues/63) owns
    interruption recovery and stale-state invalidation.
*   A new default output folder.
    [#110](https://github.com/google/elephant-goldfish-model/issues/110) stays
    open as is. If
    [#448](https://github.com/google/elephant-goldfish-model/issues/448)
    adds a folder per feature, the run folder goes inside it, with the same
    name.
*   Changing `egm-resolve` when it runs on its own, outside the loop. This
    includes the second `egm-resolve` call that `egm-review` offers at its
    stage checkpoint after the loop returns (see Risks and Mitigations).

## Open Questions

*   Does a finding the user left without an answer count as settled? §2.4 says
    a finding is settled when it is "contested or recorded without a fix". It
    does not say whether that covers an `ESCALATE` item with no answer, or a
    `PROPOSE FIX` item after `continue`. This design reads both as open (see
    the table under Run folder).
    [#433](https://github.com/google/elephant-goldfish-model/issues/433) asks
    the same question for owner questions. If it decides otherwise, the table
    follows it.

Whether a re-raised settled finding goes to resolve again was an open question
in an earlier revision. It belongs to future re-opening work (see Non-Goals).

## Critical User Journeys (CUJs)

### CUJ 1: Check why a run converged after compaction

*   **Given**: A loop on `docs/designs/foo.md` reported "converged" after 4
    rounds, and the Elephant's context was later compacted.
*   **When**: The human opens the run folder named in the completion message.
*   **Then**: `ledger.md` has four round blocks. Rounds 3 and 4 have `yes` in
    the `clean` column and `none` in `blocking`. Round 4 has `converged` in
    `stop`. The ledger ends with a run decision block: after round 4,
    `converged`, decided by `elephant`. Each id in the `blocking` column of
    rounds 1 and 2 is a heading in that round's `round-NN-resolved.md`.

### CUJ 2: Check a run that stopped at the cap

*   **Given**: A loop reached round 5 with a Major still open, and the user
    chose to accept and proceed.
*   **When**: The human opens `ledger.md`.
*   **Then**: Round 5 has `cap` in `stop` and the open Major's id in
    `blocking`. The run decision block says `accepted`, decided by `user`, and
    its `open findings` cell lists the findings the loop showed the user when
    it asked.

### CUJ 3: Direct dispatch

*   **Given**: The harness cannot nest subagents, so the loop dispatches
    reviewers directly and there is no synthesizer report.
*   **When**: A round's reviewers return.
*   **Then**: The Elephant writes `round-NN-review.md` from the reviewer
    outputs, with a first line stating that the file is self-reported. The
    ledger header reads `**Dispatch:** direct (self-reported)`.

### CUJ 4: Compaction while a decision is waiting

*   **Given**: Round 1 is resolved. The user upheld a contest, left an
    escalated owner question without an answer, and has not yet said whether
    to run round 2. The Elephant's context is then compacted.
*   **When**: The Elephant reads the run folder whose full path is in its last
    question to the user.
*   **Then**: It names the id of the settled finding, whose decision is
    `contest upheld`, and of the open owner question, whose decision is
    `no decision`. It names the reviewer status from round 1's block and the
    waiting checkpoint: whether to run another round. It asks the user that
    question again, with the run folder's path, and does not start round 2
    until the user answers.

## Technical Plan (Architecture)

### Run folder

At the start of the first round, the loop creates one folder for the run inside
the artifact directory (the working directory unless `EGM artifact directory:`
names another, per [#118](https://github.com/google/elephant-goldfish-model/pull/118)
and `docs/harnesses.md`):

```text
<artifact dir>/review-loop-<target stem>-<YYYYMMDD-HHMMSS>/
  round-01-review.md     # review report (synthesizer-written; self-reported in direct dispatch)
  round-01-resolved.md   # egm-resolve annotated report, with finding ids
  round-02-review.md
  ...
  ledger.md              # append-only
```

The timestamp is the host's local time, read with a tool call, not guessed. If
that folder already exists, the loop adds `-2`, `-3`, and so on. The loop uses
that path for the whole run and does not resolve the artifact directory again
in later rounds. It states the full path of the run folder when it creates it,
in the loop's Step 3 completion message, and in every question that ends a turn
and waits for the user: the `egm-resolve` Step 4 message and each §2.4 question
(cap, churn, and whether to run another round). The last message before a human
turn therefore carries the path. After compaction the Elephant reads it from
there. A new session has no earlier message, so the user gives it the path. If
the Elephant does not have the path in either case, it asks the user and does
not search for or guess the folder.

The synthesizer already writes to the report file its caller names
(`agents/synthesizer.md`, REVIEW step 4), so the loop passes
`round-NN-review.md` and the synthesizer needs no change. In direct dispatch,
the Elephant writes that file in the synthesizer's REVIEW layout, with the
self-reported line above the title.

`egm-resolve` writes `round-NN-resolved.md` and starts each finding's heading
with its id in place of `[Issue N]`, keeping the rest of today's heading:
``### [<id>] [`<ReviewerPersona>`] - Severity: <severity>``. The ids arrive in
the `FindingsList` (§2.2 step 2 already assigns them). When `ReportPath` is
set, the Step 4 message names it as a full path, so the user's comments go
into the round file and the run folder's path is in that message.

When `ReportPath` is set, resolve writes a `Status: applying fixes` line at the
top of the round file after the user answers Step 4 and before it makes the
first edit to the target. Step 5 replaces that line with `Status: resolved`. A
round file that still says `applying fixes` means the target may already
contain some of the fixes, so they must not be applied again without a check
(see Reading where a run stands).

At Step 5, when it adds the `Status: resolved` line, resolve also adds a
`Decision:` line under each finding heading with what was done with that item:
`fix applied`, `skipped`, `contest upheld`, `contest overruled`,
`confirmed (no change)`, `fact added`, `declined`, `bypassed`, or
`no decision`. `bypassed` is a `CONTEST`, `ESCALATE`, or `DECLINE` item that
auto accept skipped, so a reader can tell it from a contest the user agreed
with. `no decision` is an item the user's reply did not address, for example
after `continue`, after a custom instruction that does not cover the item, or
when the item was left at Discuss. Today these decisions live only in the
Elephant's context.

The loop's settled rule is unchanged. Under §2.4 a finding is settled when it
is contested or recorded without a fix. Read with the finding's
`AI Suggestion` line, which the report already has, each `Decision:` value
maps to that rule as follows:

| AI Suggestion | Decision | This design's reading of §2.4 |
| --- | --- | --- |
| any | `fix applied` | Fixed; not on the settled list |
| `PROPOSE FIX` | `skipped` | Settled: recorded without a fix |
| `PROPOSE FIX` | `no decision` | Open |
| `CONTEST` | `contest upheld` | Settled: contested, user agreed |
| `CONTEST` | `contest overruled` | Not settled; the fix is applied |
| `CONTEST` | `bypassed` or `no decision` | Settled: contested; the user did not rule on it |
| `ESCALATE` | `confirmed (no change)` | Settled: recorded without a fix |
| `ESCALATE` | `fact added` | Fixed; not on the settled list |
| `ESCALATE` | `bypassed` or `no decision` | Open: the owner question has no answer |
| `DECLINE` | `declined` or `bypassed` | Settled: recorded without a fix |
| `DECLINE` | `no decision` | Settled: recorded without a fix |

§2.4 does not name the `Decision:` values, so the table is this design's
reading of it. The two `Open` rows are an open question (see Open Questions).
A `CONTEST` with no ruling from the user counts as settled because §2.4
settles a finding when it is contested, not when the user agrees. For the
same reason, `continue` leaves a `DECLINE` item settled: the suggestion
already records it without a fix, and the user's reply does not change that.
Whether that should change is a question for #433 and future re-opening work;
if §2.4 changes, this table changes with it.

Resolve also copies the round file to `goldfish_review_report.md` when it
writes it at Step 3, and again at Step 5 after marking it resolved, so that
file never shows an older round. Readers of that file see the id in place of
`[Issue N]` and a `Decision:` line under each finding; nothing else changes.
`egm-review`'s resolve step names that file as an alternative source of
findings, and `docs/getting_started.md` uses it and its `Status: resolved` line
to tell users what to run next. That file is the latest view; the round files
are the record.

When a round has no findings, the loop does not call `egm-resolve` and writes
no `round-NN-resolved.md` for that round. §2.3 has no such branch today, so this
design adds one. What the loop sends to resolve in other rounds is unchanged,
apart from `ReportPath`.

### Data flow per round

```text
2.2 swarm ──► round-NN-review.md (synthesizer, or Elephant in direct dispatch)
     │
     ▼
consolidate (ids, not-run reviewers)
     │
     ├── no findings: skip both resolve steps below
     ▼
2.3 egm-resolve Steps 2-3: categorize
     │   ──► round-NN-resolved.md (copied to goldfish_review_report.md)
     ▼
2.4 stop check (clean, churn, cap) ──► ledger.md: append the round block
     │
     ▼
2.3 egm-resolve Steps 4-5: user's choice, fixes, Decision lines
     │
     ▼
2.4 act on the stop result; on converged, a user answer, or a halt,
    append a run decision block to ledger.md
```

§2.4 decides `clean` from the review results, before the round's fixes are
applied. A finding can be contested in the same round, at resolve Step 2, and a
contested finding is settled. So the loop runs the stop check after resolve
Step 3 writes `round-NN-resolved.md`, when every finding has a category, and
before Step 4 asks the user. Resolve runs in the Elephant's own context (§2.3),
so the loop can append the block at that point. The other inputs are known by
then: the cap is a round count, and churn compares a new finding with fixes
applied in earlier rounds. The block then survives compaction during the Step 4
human turn. If the user overrules a contest at Step 4, the fix is applied and
the recorded `clean` value stands, because §2.4 decides it before fixes. The
rules are unchanged; only the point at which their result is written down is
new.

The loop is the only writer of `ledger.md`.

### Ledger format

```markdown
# Review loop ledger

**Target:** `docs/designs/foo.md`

**Run:** `review-loop-foo-20261111-140203`

**Dispatch:** synthesizer

## Round 1

| round | completed | not run | clean | blocking | stop | note |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | egm-design, egm-structural | egm-style | no | `egm-design-1-1`, `egm-structural-1-2` | continue | egm-style timed out twice |

## Round 2

| round | completed | not run | clean | blocking | stop | note |
| --- | --- | --- | --- | --- | --- | --- |
| 2 | egm-design, egm-structural, egm-style | none | yes | none | continue | |
```

A run that reaches the cap, where the user then accepts the open findings,
ends like this:

```markdown
## Run decision

| after round | outcome | decided by | open findings |
| --- | --- | --- | --- |
| 5 | accepted | user | Major: `egm-design-5-2` |
```

Rules:

*   **Round block.** One block per round: a `## Round N` heading and a table
    with one row. It is written after `egm-resolve` Step 3 and before Step 4
    asks the user (or, for a round with no findings, before the loop asks
    whether to run another round).
    *   `completed` and `not run` are the reviewer status from §2.2 step 3.
    *   `clean` is the §2.4 decision. If `not run` is not `none`, `clean` is
        `no`.
    *   `blocking` lists the id of each Blocker or Major finding that made the
        round not clean, or `none`. A round that is not clean only because a
        reviewer did not run has `none` here and the reviewer in `not run`.
    *   `stop` is `continue`, `converged`, `cap`, or `churn`: the result of
        the §2.4 check for that round. It is not how the run ended; the loop
        writes it before it asks the user anything. If the user continues past
        the cap, each later round records `cap` again, unless it is
        `converged` or `churn`, so the loop asks the cap question after every
        extra round.
    *   `note` is free text, used for why a reviewer did not run and, for
        churn, which finding is at the scope of which earlier fix.
    *   Ids in any cell are in backticks.
*   **Run decision block.** How the run ended goes in a one-row `Run decision`
    block, appended after the round block it follows. The loop appends one
    when the round converges (`converged`, decided by `elephant`), when the
    user answers the cap or churn question in §2.4 (`accepted`, `continued`,
    or `returned-to-drafting`, decided by `user`), and when the user declines
    another round or otherwise stops the loop (`halted`, decided by `user`).
    For a cap or churn answer, `open findings` copies the short list of open
    findings by severity that §2.4 already writes before it asks; otherwise it
    is empty. Every outcome except `continued` ends the run. A ledger whose
    last block is a round block has no recorded ending: a checkpoint is still
    waiting for the user. The files cannot tell a run that is waiting from one
    that was abandoned; either way, the next section names the checkpoint.
*   **Append-only.** The loop appends each round block and each run decision
    block when it is decided, and never edits earlier blocks.

### Reading where a run stands

After compaction, the Elephant takes the run folder's path from the last
message before the human turn. In a new session, the user gives it the path
(see Run folder). It can then rebuild the state of the run from that folder
alone:

*   **Finding ids**: the finding headings in each `round-NN-resolved.md`, and
    the `blocking` column.
*   **Reviewer status**: `completed` and `not run` in each round block.
*   **Each finding's decision**: the `Decision:` line under its heading, read
    with the table under Run folder. For example, `contest upheld` is settled; an
    escalated owner question with `bypassed` or `no decision` is still open.
*   **Next checkpoint**: the first row below that matches.

| Run folder shows | Waiting checkpoint |
| --- | --- |
| The newest `round-NN-review.md` has no round block | None: the round was interrupted before the loop asked anything. The Elephant tells the user, and recovering the round stays with #63. |
| Last block is a round block, and that round's `round-NN-resolved.md` says `Status: applying fixes` | Some fixes may already be in the target. The Elephant re-reads the target, shows the user which proposed edits are already there, and asks what to do with the rest. |
| Last block is a round block, and that round's `round-NN-resolved.md` exists with no `Status:` line | `egm-resolve` Step 4: the user's choice for that round's findings |
| Last block is a round block with `stop` `cap` or `churn` | §2.4: accept and proceed, continue past the cap, or return to drafting |
| Last block is a round block with `stop` `continue` | Turn-taking: whether to run another round |
| Last block is a round block with `stop` `converged` | None: the loop appends the `converged` run decision, which needs no answer |
| Last block is a run decision with outcome `continued` | None: the user already chose to go on, so the next round starts |
| Last block is any other run decision | None: the run has ended |

A waiting checkpoint is asked again in full. The Elephant does not take a
missing answer as approval: it does not apply fixes from an unresolved round,
start another round, or write a run decision until the user answers. This is a
read of the record, not resume. Picking up a round part-way, and deciding when
the record no longer matches the target, stay with #63.

### Completion message

The summary in the loop's Step 3 adds the path of the run folder. The loop
writes it in chat on every ending, including before it exits back to a
programmatic caller such as `egm-review`, so the caller's own stage message
does not replace it.

## Risks and Mitigations

| Risk | Mitigation |
| --- | --- |
| Append-only is a written convention. The Elephant could edit an earlier block. | State it as a limit in the skill text. Earlier blocks are also checkable against the round files, which the ledger does not replace. |
| In direct dispatch the Elephant writes `round-NN-review.md`, so the record shows the decisions are consistent with what was recorded, not what reviewers said. | Mark the file and the ledger header self-reported, and state the limit in the skill text. |
| With the synthesizer, `round-NN-review.md` is the synthesizer's consolidated text, not the reviewers' raw output, so a finding it dropped or merged leaves no trace in the run folder. | State it as a limit. The trace runs from the ledger to the review report, not to raw reviewer output. |
| The ledger records which findings blocked a round, not why other findings did not (for example, a finding the Elephant judged already settled). A wrong match is not visible from the ledger. | State it as a limit. Recording matches across rounds is future re-opening work (see Non-Goals). A reader can still compare each round's review report with the earlier resolve reports by hand. |
| Compaction or a session ending during resolve. Fixes may be applied with no record of the user's decisions. | The round block is written before Step 4 asks the user, so the clean decision, the blocking ids, and the stop result survive. Per-finding decisions are in the `Decision:` lines of `round-NN-resolved.md` once resolve marks it resolved at Step 5. Decisions lost before any edit leave the round with no `Status:` line, so Step 4 is asked again. |
| Asking Step 4 again after some fixes were applied could apply them twice. | `Status: applying fixes` is written before the first edit. When a round file still has it, the Elephant checks the target and asks the user before it applies anything (see Reading where a run stands). Resuming the round is #63's scope. |
| Whether the run folder's path survives compaction depends on the harness. | The path is in the last message before each human turn. Only the Claude Code compaction case in the Verification Plan tests this. If the path is lost, the Elephant asks the user for it. |
| Two runs on the same target start in the same second. | Numeric suffix on an existing folder name. |
| `egm-review` calls `egm-resolve` again at its stage checkpoint, after the loop returns. Those decisions are not in the run folder. | State it as a limit. That call is outside the loop and out of scope here. |
| Open work changes the same skills: #433 (`egm-resolve` report template, and possibly §2.4), [#679](https://github.com/google/elephant-goldfish-model/pull/679) (`egm-resolve`; its design, [#678](https://github.com/google/elephant-goldfish-model/pull/678), moves Steps 2-4 to `references/propose_resolutions.md`), and [#699](https://github.com/google/elephant-goldfish-model/pull/699) (`egm-review-loop` and `egm-resolve`). | Whichever lands second rebases. If #679 lands first, the `egm-resolve` changes here go in the file it moves Steps 2-4 to. Replacing `[Issue N]` with the finding id, when `ReportPath` is set, changes existing report text and is the likeliest conflict. The other changes are additive. |

## Alternatives Considered

### Alternative A: Append every round to one report file

*   **Pros**: One file per run.
*   **Cons**: The synthesizer writes a whole file per call, so appending needs
    the Elephant to merge reports, which is the overwrite risk this design
    removes. One long file is harder to diff per round.
*   **Reason for Rejection**: Rejected by author: separate round files need no
    merge step. With the synthesizer, they also keep the review report apart
    from Elephant-written text.

### Alternative B: Round files only, no ledger

*   **Pros**: No new file format.
*   **Cons**: The clean decision, the blocking findings, and the stop result
    are the Elephant's judgments, written in no round file. The run's ending
    is not written anywhere.
*   **Reason for Rejection**: Rejected by author: without the ledger, the run
    folder shows what reviewers said but not why the loop stopped.

### Alternative C: A per-finding ledger with cross-round matching

*   **Pros**: Records every resolve decision, links a re-raised finding to its
    first id, and lets a reader check how each finding became settled.
*   **Cons**: Needs matching rules, a status mapping for every resolve outcome,
    and a pre-resolve findings file. It depends on re-opening rules that are
    not settled (see Non-Goals).
*   **Reason for Rejection**: Deferred at
    [maintainer request on #462](https://github.com/google/elephant-goldfish-model/pull/462#issuecomment-7066291986),
    to start with the round reports and the final decision. An earlier
    revision of this design proposed it. It can follow once the re-opening
    rules are settled, building on the run folder and ledger here.

--------------------------------------------------------------------------------

## Non-Functional Requirements

*   **Security & Privacy**: Round files and the ledger can quote confidential
    target text, including in the ledger's `note` and `open findings` columns.
    They are kept until the user deletes them, like other EGM outputs.
    `docs/privacy.md` gets one line naming the run folder and saying that it
    can quote target text. When the artifact directory is inside a repository,
    users may want to ignore run folders in version control. This design does
    not change `.gitignore`.
*   **Performance & Latency**: Up to two files per round plus the ledger: 11
    at the default cap of 5 rounds, and two more for each round the user
    continues past it. Writing the ledger adds one short table per round and
    one per ending to the Elephant's output.
*   **Rollout & Rollback**: Skill instructions, test scenarios, and
    documentation only. Standalone `egm-resolve` and
    `egm-review` keep their current file names. Rollback is a revert of the
    implementation PR.

--------------------------------------------------------------------------------

### Additional Resources

*   `skills/egm-review-loop/SKILL.md` §2.2–2.4 (since
    [#168](https://github.com/google/elephant-goldfish-model/pull/168))
*   `skills/egm-resolve/SKILL.md` Steps 3–5
*   `agents/synthesizer.md` REVIEW mode
*   `skills/egm-review/SKILL.md`, Stage 7 (Critic Review) and Stage 9
    (Implementation Readiness Test)
*   `docs/harnesses.md`, "Artifact Directory"
    ([#118](https://github.com/google/elephant-goldfish-model/pull/118))
*   `docs/privacy.md`
*   Related:
    [#344](https://github.com/google/elephant-goldfish-model/pull/344)
    (re-open a contested finding when its evidence no longer holds; closed
    without merging),
    [#63](https://github.com/google/elephant-goldfish-model/issues/63)
    (resume),
    [#110](https://github.com/google/elephant-goldfish-model/issues/110)
    (dedicated output folder),
    [#433](https://github.com/google/elephant-goldfish-model/issues/433)
    (evidence basis on each finding; asks whether an owner question blocks a
    clean round),
    [#448](https://github.com/google/elephant-goldfish-model/issues/448)
    (one folder per feature, which would hold the run folder)

### Future Improvements

*   **Per-finding history**: Alternative C, once the re-opening rules are
    settled. It would add a row per resolve decision with a link to the
    finding's first id, and could list findings the user passed over without a
    decision in the completion message.
*   **Record checker**: A read-only Goldfish persona that reads only the run
    folder and the target, checks the Elephant's recorded decisions against
    the round reports, and reports to the human on every exit.
*   **Resume**: #63 could later decide whether the run folder is enough state
    to resume from. This design does not assume it.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

### Target Files to Create/Modify

#### 1. `skills/egm-review-loop/SKILL.md` (Modify)

*   **Type / Scope**: Skill instructions.
*   **Proposed Changes**:
    *   New "Run Record" section: run folder name, location, and collision
        suffix; file names; the ledger format (round block and run decision
        block); the rule that the full run folder path is in every question
        that waits for the user; how to read where a run stands, including
        the `Decision:` mapping to §2.4 and the rule that a waiting checkpoint
        is asked again; and the stated limits from Risks and Mitigations.
    *   §2.2: pass `round-NN-review.md` in the run folder to the synthesizer.
        In direct dispatch, the Elephant writes that file and marks it
        self-reported.
    *   §2.3: pass `ReportPath` (`round-NN-resolved.md`) to `egm-resolve`.
        After resolve Step 3 and before Step 4, run the §2.4 stop check and
        append the round block to `ledger.md`. Skip resolve for a round with
        no findings, and append its round block after consolidating.
    *   §2.4: append a run decision block on converged, on the user's answer
        at cap or churn, and on a halt. State the run folder's full path in
        each question to the user.
    *   Step 3: add the run folder path to the completion summary, and write
        it for programmatic callers too, before exiting.

#### 2. `skills/egm-resolve/SKILL.md` (Modify)

*   **Type / Scope**: Skill instructions.
*   **Proposed Changes**: Optional input `ReportPath`. When it is given, write
    the annotated report there, start each finding's heading with its id in
    place of `[Issue N]`, and name it as a full path in the Step 4 message.
    Write `Status: applying fixes` in it before the first edit to the target,
    and replace that line with `Status: resolved` at Step 5. At Step 5, add a
    `Decision:` line under each finding heading, using `bypassed` for an item
    auto accept skipped. Copy it to `goldfish_review_report.md` at Step 3, and
    again at Step 5 after marking it resolved. Standalone behavior is
    unchanged.

#### 3. `skills/egm-review-loop/test_scenarios.yaml` (Modify)

*   **Type / Scope**: Behavioral eval scenarios.
*   **Proposed Changes**: Scenarios for: round files are not overwritten
    across rounds; direct dispatch marks the round review file and the ledger
    header self-reported; the round block is written before the resolve
    Step 4 question and records `completed`, `not run`, `clean`, `blocking`,
    and `stop`; a Major contested at resolve Step 2 in the same round does not
    block that round; a round past the cap records `cap` again; a
    reviewer that did not run makes the round not clean; a round with no
    findings skips resolve and still gets a round block; each ending
    (converged, each answer at cap or churn, and a halt) appends a run
    decision block with who decided, and a cap answer copies the open
    findings; the completion message and each question that waits for the
    user name the run folder's full path; and, given a run folder whose
    ledger ends on a round block, the loop names the waiting checkpoint and
    asks it again instead of starting the next round; and, given a round file
    that says `Status: applying fixes`, the loop checks the target and asks
    the user before it applies anything.

#### 4. `skills/egm-review-loop/TEST.md` (Modify)

*   **Type / Scope**: Test description.
*   **Proposed Changes**: Describe the new scenarios.

#### 5. `skills/egm-resolve/test_scenarios.yaml` (Modify)

*   **Type / Scope**: Behavioral eval scenarios.
*   **Proposed Changes**: With `ReportPath`, each finding heading in the
    report starts with its id, the Step 4 message names the full path, each
    finding gets a `Decision:` line at Step 5 (`bypassed` for a `CONTEST`,
    `ESCALATE`, or `DECLINE` item under auto accept, `no decision` for each
    item after `continue`), `Status: applying fixes` is written before the
    first edit to the target, and `goldfish_review_report.md` is also written.
    Without it, behavior matches today.

#### 6. `skills/egm-resolve/TEST.md` (Modify)

*   **Type / Scope**: Test description.
*   **Proposed Changes**: Describe the new scenario.

#### 7. `docs/designs/review.md` (Modify)

*   **Type / Scope**: Design doc.
*   **Proposed Changes**: Additive note on the run folder and round files.

#### 8. `docs/designs/synthesizer.md` (Modify)

*   **Type / Scope**: Design doc.
*   **Proposed Changes**: Note that the loop names a round-numbered report
    file.

#### 9. `docs/privacy.md` (Modify)

*   **Type / Scope**: Data handling notice.
*   **Proposed Changes**: One line: review-loop runs keep round files and a
    ledger in a run folder in the artifact directory until the user deletes
    them, and those files can quote target text.

#### 10. `docs/designs/README.md` (Modify)

*   **Type / Scope**: Design index.
*   **Proposed Changes**: The design PR already registers this document. Update
    the entry's description when the implementation lands.

### Verification Plan

*   **Compilation/Build**: `python3 scripts/pack_plugin.py --target claude
    --output <dir>` builds the runtime package without error. `main` no
    longer holds a generated copy to update
    ([#387](https://github.com/google/elephant-goldfish-model/issues/387)).
*   **Unit Tests**: `pytest tests/unit`, including packaging, frontmatter,
    link integrity, scenario coverage, and the 24,000-byte skill load limit
    (`skills/egm-review-loop/SKILL.md` is about 11,000 bytes today; the Run
    Record section is short enough to stay inline).
*   **Static Analysis & Linting**: N/A beyond the unit checks; the change adds
    no code.
*   **Test Coverage Requirement**: Each new rule in the "Run Record" section
    has at least one scenario in item 3 or 5.
*   **E2E/Integration**: Run `egm-review-loop` on a sample design doc for at
    least three rounds, once with the synthesizer and once in direct
    dispatch. Check that no round file is overwritten, that every round has
    one round block written before its Step 4 question, that each `blocking`
    id is a heading in that round's resolve report, that the ledger ends with
    a run decision block, and that the completion message names the run
    folder.
*   **Compaction case (Claude Code)**: Following
    [the validation case on #278](https://github.com/google/elephant-goldfish-model/issues/278#issuecomment-7101543824),
    run the loop in Claude Code until round 1 is resolved with a settled
    finding (a contest the user upholds), an owner question left without an
    answer (an escalated item with `no decision`), and the question whether
    to run round 2 still waiting. Compact the context at that point using
    Claude Code's own compaction, not a Messages API tool runner. Check that
    the Elephant finds the run folder from the path in its last question,
    without a search, and that, reading it, it names both findings' ids and
    decisions, the reviewer status from round 1's block, and the waiting
    question, and that it asks the question again and does not start round 2
    until the user answers. The implementation PR records how compaction was
    triggered (`/compact` or automatic), the Claude Code version, and the
    host OS.

--------------------------------------------------------------------------------

<!-- Provenance: Indicates initial structural drafting via EGM. -->

*Drafted with EGM*
