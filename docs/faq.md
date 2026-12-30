# FAQ

#### Q: Are there alternatives?

**A**: Yes. Many.

EGM is one of the ways teams are making LLMs work better. It is not *the* way.
There are others with different trade-offs. Regardless of the tool you choose,
please remember: *You own the outcomes.*

#### Q: What concrete artifacts does the EGM process produce?

**A**: EGM produces three core deliverables:

*   **Design Specification**: Either a `classic` single-file Markdown design
    document under `docs/designs/<feature>.md` or an optional OpenSpec Change
    bundle under `openspec/changes/<slug>/` (`proposal.md`, delta
    `specs/<capability>/spec.md`, and `design.md`) capturing intent, system
    invariants, and architectural decisions.
*   **Implementation Checklist**: Identifies the files to create or modify,
    the planned changes, and how to verify them—either under
    `## Detailed Implementation Plan` (`classic`) or in `tasks.md` (OpenSpec
    `full` mode; omitted in OpenSpec `lite` mode).
*   **Enriched Context Loops**: Colocated Markdown documentation (such as README
    hierarchies or canonical `openspec/specs/`) that provides high-quality
    context for future development loops.

#### Q: Does EGM require the OpenSpec CLI? Why does `classic` stay the default?

**A**: No. `classic` single-file Markdown designs under `docs/designs/` require
zero external CLIs and remain the first option in greenfield and hybrid
selection so EGM works out of the box without bundling third-party runtimes.

Optional OpenSpec Change mode (`lite` or `full`) requires
`@fission-ai/openspec` (`>= 1.2.0, < 2.0.0`) on `PATH` and shell access in the
parent session. If the CLI or shell is unavailable:

*   Starting a **new** feature warns and lets you proceed in `classic` mode
    after explicitly acknowledging that output will not be in OpenSpec format.
*   `/egm-review` on an existing Change bundle lets you either halt or run a
    report-only semantic Goldfish review stamped `"CLI validation skipped"`.
*   `/egm-resolve` and resuming `/egm-draft` on an existing Change bundle halt
    with install/shell remediation guidance.
*   `/egm-drift-report` is strictly CLI-free and audits `docs/designs/` or
    canonical `openspec/specs/` without requiring `openspec`.

See [Format resolver](../resources/formats/resolver.md) and
[OpenSpec module](../resources/formats/openspec.md) for full details.

#### Q: Will SWEs become obsolete under EGM?

**A**: In our opinion? No. However, code generation will be increasingly
delegated to automated agents, shifting human engineering focus toward governing
intent and reviewing architectural decisions captured in design documents.

#### Q: Will the increased volume of design documentation create a human review bottleneck?

**A**: It can. Reviewing designs adds work, and excessive documentation can
become a bottleneck. The aim is to catch important problems before implementation;
whether that saves time depends on the change and the quality of the review.

We recommend putting an emphasis on prioritization, at least for now. Use EGM
for "What's important now?", instead of everything, to avoid overloading your
reviewing and release pipelines.

#### Q: Does this workflow degrade developer velocity?

**A**: It depends. Design and review take time and may not pay off for a small,
well-understood change. For uncertain or consequential changes, they may reduce
rework by exposing missing decisions earlier.

Compare total time, useful findings, and rework on your own tasks. Completing
the EGM workflow alone does not demonstrate a productivity improvement.

#### Q: What does a review cost, and how long does it take?

**A**: This answer covers the full review, `/egm-review`; for small changes,
see the last paragraph. Each reviewer is a fresh subagent, and most also read
a document standard. The cost grows with these factors:

*   **Reviewers and stages**: A full review runs five stages, numbered 5 to 9
    in `egm-review`, one after another. Reviewers in the same stage can run in
    parallel. For a design with an implementation plan, the
    `Consolidated report with all review rubrics` preset (uninterrupted mode)
    runs each stage once: 10 reviewer subagents. A design with no
    implementation plan gets Stages 5 to 8 only: 7 reviewers.
    The `Interactive review with all review rubrics` preset pauses after each
    stage and runs Stages 7 and 9 through `egm-review-loop`. Each round of that
    loop starts the stage's 3 reviewers again; it asks you before each new round
    and finishes after two clean rounds in a row. It also stops and asks you at
    5 rounds, where you can choose to continue, and on churn, when a new finding
    sits where a fix was applied and undoing that fix would resolve it. Stages
    5, 6, and 8 can run once more after the design changes, and Stages 7 and 9
    can run their whole loop once more. An interactive review can therefore
    start many more than 10 reviewers, and the number depends on your choices.
*   **Extra subagents**: When a run nests reviewers under `egm-synthesizer`
    (not every host can; see [Delegation](harnesses.md#delegation)), each stage
    or loop round that uses it adds a synthesizer, and the synthesizer may start
    two copies of each reviewer. Any reviewer that fails is started once more.
    The counts above are minimums.
*   **Design and context size**: Every reviewer reads the design, so a longer
    design costs more in each one. Reviewers in every stage except Stage 6
    also read `GoldfishContext`: the files you pass, the files the design links
    to inside the working directory, and any outside links or saved pages you
    approve. Some reviewers also search the code.
*   **Your own session**: The main session runs `egm-resolve` after each loop
    round and writes the reports, except those a synthesizer writes. An
    interactive review also waits for your answer at each checkpoint.

Two measured runs follow. Each is one run, not an average.

*   **Antigravity CLI, 2026-10-22**: Antigravity CLI 1.4.5 ran brainstorm,
    draft, and review on a test design for a tool that counts nonblank lines.
    Approvals were given in advance, and the review ran in uninterrupted mode,
    one pass per stage, with reviewers dispatched directly. The session used the
    CLI's default model. The whole run, brainstorm and draft included, took
    1,398.7 seconds and reported 309,915 tokens. The five review stages took 17
    minutes 56 seconds, from the first Stage 5 reviewer start to the last Stage
    9 reviewer finish. Its review stages ran 9 reviewers; Stage 5 has since
    added `egm-inventive-catalyst`. See the
    [run report](https://github.com/google/elephant-goldfish-model/pull/103#issuecomment-6350669488).
*   **Claude Code, 2026-11-15**: Claude Code 2.1.325 reviewed a 169-line
    design with no implementation plan, in uninterrupted mode, one pass per
    stage, with reviewers dispatched directly. The main session used Opus 5.5.
    The reviewers were set to Sonnet by hand instead of using the main
    session's model. `GoldfishContext` held `README.md` and `docs/harnesses.md`.
    That EGM version did not yet add `egm-inventive-catalyst` to Stage 5, so
    Stages 5 to 8 ran 6 reviewers. Claude Code reported 20,196 to 38,044 tokens
    per reviewer, 176,520 in total, and each reviewer took 27 to 44 seconds. A
    later Stage 7 re-audit of the revised 176-line design ran the same 3
    reviewers and used another 84,505 tokens.
    See the
    [run report](https://github.com/google/elephant-goldfish-model/pull/412#issuecomment-6892400593).

The run reports do not record the Antigravity run's model name or design size,
whether its token count includes the reviewers' own sessions, or the Claude
Code run's main-session tokens and total duration. No run measures an
interactive review or `egm-review-loop`, and no record gives a cost in money.

On a plan with a usage limit, such as a subscription plan, a review can reach
the limit before it finishes. On 2026-10-22, a Claude Cowork run of brainstorm,
draft, and review (Opus 5.5 Medium) reached its usage limit during review
Stage 8; see the
[harness test record](https://github.com/google/elephant-goldfish-model/blob/main/TESTING.md#harness-test-record).
If a review stops this way, you can run the remaining stages later, one at a
time, with the `Step` input of `egm-review` (stage numbers `5` to `9`).

For a small, well-understood change, use
[EGM Lite](../skills/egm-lite/SKILL.md) (`/egm-lite`) or your normal workflow
instead. Save the full review for uncertain or consequential designs, as the
[answer on developer velocity](#q-does-this-workflow-degrade-developer-velocity)
explains.

#### Q: Is expecting design documentation to be complete enough for a zero-context agent realistic?

**A**: Sometimes, but not always. EGM's approach captures strategy and an
execution plan, with Goldfish agents improving the quality, but LLMs are still
non-deterministic.

You need to use your judgment the same way you would for coaching a new software
engineer. If it is making a minor mistake, adjust it. If it is wildly off base,
maybe you need to go back to the drawing board and correct your design. This is
part of the process and gets easier the more you use it.

#### Q: Should I open big pull requests?

**A**: No. Generally, the answer for this (and many other questions) is "The
answer is the same as when you built things without AI."

#### Q: How can I share a review example safely?

**A**: Sharing is optional. EGM writes files locally and does not publish or
send data (see [EGM data handling](privacy.md)).

Before publishing, remove secrets, credentials, personal names, internal paths
or URLs, and private project data. Check both the design excerpt and the review
findings, since outputs can repeat text from the inputs. Do not post raw session
transcripts.

A useful example includes:

*   The design excerpt before the review.
*   The finding and its evidence.
*   The document owner's decision and reason, including rejected findings.
*   The design excerpt after the change, if revised.
*   The duration and cost.

You can share sanitized examples in
[Show and tell](https://github.com/google/elephant-goldfish-model/discussions/categories/show-and-tell).
