# EGM Goldfish Review Protocol & Resolution Engine

*   **Authors:** Brandon Tearse ([@tearseb](https://github.com/tearseb)), Brian Suchy ([@briansuchy](https://github.com/briansuchy)), Sean Stappas ([@seanstappas](https://github.com/seanstappas))
*   **Status:** Current
*   **Date:** 2026-12-18

--------------------------------------------------------------------------------

## Overview

The **Goldfish Review Protocol** is the verification engine of the Elephant &
Goldfish Model (EGM). It stress-tests draft design specifications using
isolated, zero-context AI subagents ("Goldfish") evaluating the document against
strict qualitative rubrics.

This document specifies:

1.  The multi-stage review pipeline (`/egm-review`).
2.  The review orchestration driver (`egm-review-loop`).
3.  The complete catalog of specialized reviewer personas.
4.  The mapping to document standards, format modules, and evaluation rubrics
    (`resources/document_standards/` and `resources/formats/`).
5.  The interactive resolution engine (`egm-resolve`).

## The Problem

Self-review by the authoring LLM suffers from severe confirmation bias. When the
same context window drafts and reviews a plan:

1.  **Blind Spots Persist**: The model assumes the context it holds in memory is
    obvious from the text, overlooking unstated assumptions and undefined terms.
2.  **Hallucination Masking**: Invalid API assumptions made during discussion go
    untested against actual source code.
3.  **Premature Implementation Approval**: Implementation plans lacking concrete
    file paths or test strategies are rubber-stamped without scrutiny.

The Goldfish model mitigates this by spawning fresh, stateless subagents that
read only the target specification scope and explicitly referenced source files.

## Review Pipeline Architecture (`/egm-review`)

Before executing review passes, `/egm-review` reads
[`resources/formats/resolver.md`](../../resources/formats/resolver.md) to select
and read the active Format Module. The active descriptor maps the target to
`(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)` (where `RelativeRoot`
is the repository root), specifies any format-specific validation checks, and
resolves the scratch report directory outside any format-managed specification
directories.

When an active Format Module requires an external CLI or shell tool that is
unavailable in the host environment, `/egm-review` applies the degraded-mode
gate defined in the active descriptor's `## Validation Commands` (for example,
halting with remediation guidance or running a report-only **degraded
semantic-only review** that skips CLI calls, bypasses `egm-review-loop` Step
2.3 `egm-resolve` remediation, and stamps reports accordingly).

The full review pipeline executes five sequential evaluation phases:

```mermaid
flowchart TD
    Start([Target Specification]) --> Resolve[Resolve Active Format Module via resolver.md]
    Resolve --> Step5["Step 5: Initial Strategic Review (Zoom Out + Inventive Catalyst)"]
    Step5 --> Gate5{Pass / Abort?}
    Gate5 -- Abort --> FixArch[Refactor Architecture]
    Gate5 -- Pass --> Step6[Step 6: Comprehension Test]
    Step6 --> Gate6{Gaps Found?}
    Gate6 -- Yes --> UpdateContext[Clarify Definitions / Context]
    Gate6 -- No --> Step7[Step 7: Critic Review]
    Step7 --> Loop7["egm-review-loop: design_critic + style (+ structural or Format Module checks)"]
    Loop7 --> Resolve7[egm-resolve]
    Resolve7 --> Step8[Step 8: Intermediate Zoom Out Review]
    Step8 --> Gate8{YAGNI / Bloat Found?}
    Gate8 -- Yes --> PruneBloat[Prune Defensive Over-Engineering]
    Gate8 -- No / Resolved --> Step9["Step 9: Implementation Readiness Test (skipped if DetailedScope empty)"]
    Step9 --> Loop9[egm-review-loop: implementation_readiness + codebase_details + style]
    Loop9 --> Resolve9[egm-resolve]
    Resolve9 --> Done([Ready for Human Peer Review])
```

### Stage Breakdown

1.  **Step 5: Initial Strategic Review (Altitude & Contradiction Check)**:
    *   *Target*: Active Format Module Stage 5 scope (full single file `1..EOF` in
        classic mode; `FeatureScope` in multi-file bundles) with any
        format-bound `ReadOnlyContextFiles` mapped by the active Format Module's
        `## Review Scope Mapping`.
    *   *Personas*: [`zoom_out`](../../agents/zoom_out.md) (Skeptical Architect), [`inventive_catalyst`](../../agents/inventive_catalyst.md) (Inventive Catalyst).
    *   *Standards*: `zoom-out-standard.md` (for `zoom_out`), Inlined Pattern Catalog (for `inventive_catalyst`).
    *   *Focus*: Validates problem framing, rejects speculative features
        (YAGNI), identifies technical contradictions, suggests pattern resolutions,
        and verifies reuse of existing infrastructure before investing in
        detailed review passes.
2.  **Step 6: Comprehension Test (Self-Containment Check)**:
    *   *Target*: Combined `FeatureScope + DetailedScope` (full single file or
        all active bundle files) with any format-bound `ReadOnlyContextFiles`.
    *   *Persona*: [`comprehension`](../../agents/comprehension.md) (Naive Reader).
    *   *Standard*: Baseline Self-Containment (zero codebase context).
    *   *Focus*: Reads the target scope with zero prior context. Identifies missing
        prerequisites, unexplained acronyms, and conceptual gaps.
3.  **Step 7: Critic Review (Antagonistic Stress-Test)**:
    *   *Target*: `FeatureRange` / `FeatureScope` with any format-bound
        `ReadOnlyContextFiles`.
    *   *Personas*: [`design_critic`](../../agents/design_critic.md) and
        [`style`](../../agents/style.md) in all formats; plus
        [`structural`](../../agents/structural.md) unless the active Format
        Module sets `stage7_structural: skip` (in which case `egm-structural` is
        filtered before dispatch). The parent session runs any Critic Review
        deterministic checks defined in the active Format Module's
        `## Validation Commands` and merges results into `critic_report.md`.
    *   *Standards*: `feature-spec-standard.md` for `design_critic` (and
        `structural` when enabled); `style` gets no standard.
    *   *Focus*: Probes single points of failure (SPOFs), scaling limits,
        failure modes, and edge cases across the active scope.
4.  **Step 8: Intermediate Zoom Out Review (Post-Critic Pruning)**:
    *   *Target*: Active Format Module Stage 8 scope (full single file `1..EOF` in
        classic mode; `FeatureScope` in multi-file bundles) with any
        format-bound `ReadOnlyContextFiles`.
    *   *Persona*: [`zoom_out`](../../agents/zoom_out.md) (Skeptical Architect).
    *   *Standard*: `zoom-out-standard.md`.
    *   *Focus*: Incremental audit focusing on additions, modifications, and
        defensive mitigations introduced during Comprehension and Critic
        reviews. Purges speculative complexity and YAGNI elements before task
        planning, while avoiding re-flagging decisions accepted in Step 5.
5.  **Step 9: Implementation Readiness Test (Actionability Check)**:
    *   *Target*: `DetailedRange` / `DetailedScope` with `FeatureRange` /
        `FeatureScope` mounted in `ReadOnlyContextFiles`. Skipped cleanly when
        `DetailedRange` / `DetailedScope` is empty.
    *   *Personas*: [`implementation_readiness`](../../agents/implementation_readiness.md),
        [`codebase_details`](../../agents/codebase_details.md), [`style`](../../agents/style.md).
    *   *Standards*: `implementation-readiness-standard.md` for
        `implementation_readiness` and `codebase_details`; `style` gets no
        standard. The parent session also runs any Implementation Readiness
        deterministic checks defined in the active Format Module's
        `## Validation Commands` and merges results into
        `implementation_readiness_report.md`.
    *   *Focus*: Verifies that every file touched is listed as an explicit
        repository-relative write boundary with rationale, API signatures match
        current codebase reality, and step-by-step test plans exist.

In Uninterrupted Full Flow, `consolidated_review_report.md` opens with a compact
**Intent Check** (carrying forward Stage 6's verbatim `What this proposes` and
`How the existing system works, per this document` paraphrases) and a
severity-by-file summary table ahead of prioritized tasks and the Traceability
Matrix.

--------------------------------------------------------------------------------

## Reviewer Persona Catalog

All reviewer persona prompts reside under [`agents/`](../../agents/) and remain
format-agnostic, accepting uniform `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)`
parameters and emitting `<repo-relative-path> (lines X-Y, <section>)` citations:

| Persona File | Role Title | Core Responsibilities |
| :----------- | :--------- | :-------------------- |
| [`agents/zoom_out.md`](../../agents/zoom_out.md) | Skeptical Architect | Audits for over-engineering, YAGNI, and unneeded complexity. Searches codebase for existing utilities to prevent reinvention. |
| [`agents/comprehension.md`](../../agents/comprehension.md) | Naive Reader | Assumes no prior knowledge. Identifies undefined jargon, assumed system context, and missing architectural diagrams. |
| [`agents/design_critic.md`](../../agents/design_critic.md) | Analytical Design Critic | Evaluates system reliability, scale limits, operational risks, failure recovery, and trade-off justification. |
| [`agents/implementation_readiness.md`](../../agents/implementation_readiness.md) | Tech Lead Auditor | Ensures implementation plans contain unambiguous, deterministic instructions, complete file lists, and verification steps. |
| [`agents/codebase_details.md`](../../agents/codebase_details.md) | Codebase Auditor | Cross-references referenced paths, classes, and function signatures against live source code to prevent drift and hallucinated APIs. |
| [`agents/structural.md`](../../agents/structural.md) | Layout Validator | Enforces standard heading hierarchy, table formatting, and document template conformance when enabled by the active Format Module (`stage7_structural: enabled`). |
| [`agents/style.md`](../../agents/style.md) | Technical Copy Editor | Strips conversational filler, enforces factual, objective tone, calibrates defensive caveats (`DROP` / `CALIBRATE` / `RELOCATE` / `KEEP`), and preserves structured specification keywords, scenario headers, and task checkboxes. |
| [`agents/inventive_catalyst.md`](../../agents/inventive_catalyst.md) | Inventive Catalyst | Applies TRIZ principles to identify technical contradictions, false compromises, and pattern-based resolutions. |
| [`agents/synthesizer.md`](../../agents/synthesizer.md) | Review Synthesizer | Spawns reviewers in parallel, deduplicates multi-file findings, drops leaked findings against `ReadOnlyContextFiles`, formats file links, and writes consolidated report artifacts to the caller-supplied scratch directory. |

[`agents/bootstrap_orchestrator.md`](../../agents/bootstrap_orchestrator.md)
is also under `agents/`. `egm-bootstrap` uses it, and it is not part of the
review pipeline.

--------------------------------------------------------------------------------

## Document Standards & Rubrics (`resources/document_standards/`)

Reviewers evaluate drafts against the versioned standards listed in the
[shared runtime resources](../../resources/README.md). Format Modules under
`resources/formats/` (selected via [`resolver.md`](../../resources/formats/resolver.md))
pair with those qualitative rubrics by defining artifact layouts, stage-to-scope
bindings, deterministic validation commands, and write boundaries without
coupling `agents/*.md` or `resources/document_standards/*.md` to format-specific
paths. Read the actual standard and active Format Module for their requirements;
the stage breakdown above maps each review to its standards and does not replace
those rubrics.

--------------------------------------------------------------------------------

## The Interactive Resolution Engine (`egm-resolve`)

When Goldfish reviewers complete their audit, the **Elephant Resolution Engine**
ingests the flat findings list across `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)`
and manages interactive triage.

### 1. Evaluation & Categorization

For each finding, the Elephant determines:

*   **`PROPOSE FIX`**: The critique is valid. Generates exact replacement
    strings or structural edits targeting an allowed path in `ActiveScopeFiles`
    (or a new file permitted by `## Write Boundary` for the active scope,
    outside `ReadOnlyContextFiles`).
*   **`CONTEST`**: The critique is invalid or based on a misunderstanding. Cites
    concrete codebase evidence defending the current text.
*   **`ESCALATE`**: The critique is invalid, but only knowledge outside the
    reviewed files refutes it. The user decides. The Elephant does not add
    context that only a zero-context reviewer needs.
*   **`DECLINE`**: The finding is a Nit. It is recorded and not fixed.

A contest must cite evidence the reviewer could read. Comprehension gaps and any
non-contestable deterministic blockers defined in the active Format Module's
`## Validation Commands` cannot be contested (`PROPOSE FIX` is mandatory).
Severities cannot be changed without a contest.

### 2. Write Boundaries & Post-Resolution Verification

`egm-resolve` enforces the prompt-enforced `## Write Boundary` and
`## Validation Commands` declared by the active Format Module:

*   Edits are strictly limited to allowed target paths in `ActiveScopeFiles`
    and new files permitted by `## Write Boundary` for the active scope
    (outside `ReadOnlyContextFiles`); read-only metadata, archived directories,
    and canonical base specs excluded by the active Format Module are never
    modified directly.
*   Before editing format-managed artifacts, `egm-resolve` runs any pre-edit
    instruction lookups required by the active Format Module.
*   At exit (Step 5), `egm-resolve` runs the active Format Module's
    post-resolution verification checks and halts with raw diagnostics if
    unfixed blocking errors remain.

### 3. User Triage Modes

The engineer reviews `goldfish_review_report.md` (written to the resolved
scratch directory outside any format-managed specification directories, listing
all active targets and per-file locations) via four interaction modes:

*   **Auto Accept**: Batch-applies all `PROPOSE FIX` suggestions and skips
    `CONTEST` items.
*   **Interactive Breakdown**: Sequential, item-by-item chat walkthrough with
    detailed explanations and overrule capabilities.
*   **Artifact Comments**: Inline comments on the artifact parsed and applied by
    the Elephant.
*   **Wildcard Requests**: Pauses the review to answer ad-hoc questions or run
    exploratory commands before resuming triage.

### 4. Iteration & Checkpoint Gating

After fixes are applied, the loop presents a mandatory checkpoint asking the
user whether to run another review pass or complete the workflow. Findings that
were contested or recorded without a fix stay settled across rounds. A fixed
finding re-opens if a later review raises it again. A round is clean when its
review results contain no unsettled Blocker or Major finding and no remaining
non-contestable deterministic blocker from the active Format Module's
`## Validation Commands`.
The process concludes after two consecutive clean rounds, or when the engineer
halts the loop. At 5 rounds, or when a new finding would be resolved by
reverting an earlier fix, the loop asks the engineer to accept, continue, or
return to drafting.

## Implementation Files

| File Path | Type | Purpose & Reason for Existence |
| :-------- | :--- | :----------------------------- |
| `resources/formats/resolver.md` | Format Resolver | Selects the active Format Module and enforces reject-first path classification. |
| `resources/formats/*.md` | Format Modules | Per-format `## Review Scope Mapping`, `## Validation Commands`, `## Write Boundary`, and Scratch Reports contracts loaded dynamically by `resolver.md`. |
| `skills/egm-review/SKILL.md` | Skill Definition | Entry point orchestrating the multi-stage review pipeline across single-file and multi-file Format Modules (Zoom Out $\rightarrow$ Comprehension $\rightarrow$ Critic $\rightarrow$ Intermediate Zoom Out $\rightarrow$ Readiness). |
| `skills/egm-review/TEST.md` | Unit Tests | Verification test scenarios testing `/egm-review` multi-stage flow, Format Module routing, degraded semantic-only review, and checkpoint gating. |
| `skills/egm-review/test_scenarios.yaml` | Evaluation Benchmark | Benchmark test suite evaluating model review precision, Format Module handling, and recall. |
| `skills/egm-review-loop/SKILL.md` | Skill Definition | Central review driver managing multi-file scope propagation, `stage7_structural` filtering, deterministic check merging, and findings collection. |
| `skills/egm-review-loop/TEST.md` | Unit Tests | Verification test scenarios testing goldfish review loop dispatch and multi-file scope propagation. |
| `skills/egm-review-loop/test_scenarios.yaml` | Evaluation Benchmark | Benchmark test suite evaluating goldfish review loop dispatch. |
| `skills/egm-resolve/SKILL.md` | Skill Definition | Elephant resolution engine managing multi-file `CONTEST` vs `PROPOSE FIX` triage, non-contestable deterministic checks, write boundaries, and exit re-validation. |
| `skills/egm-resolve/TEST.md` | Unit Tests | Verification test scenarios validating finding categorization, Format Module write boundaries, and resolution loop behavior. |
| `skills/egm-resolve/test_scenarios.yaml` | Evaluation Benchmark | Benchmark test suite evaluating model resolution and fix proposal accuracy. |
| `agents/*.md` | Persona Prompts | Format-agnostic system prompt instructions for the Goldfish reviewers, the Synthesizer, and the bootstrap orchestrator. |
| `resources/document_standards/*.md` | Document Standards | Evaluation rubrics and standards for feature specs, implementation readiness, and simplicity. |

## References

*   Dave Rensin, [Elephants, Goldfish, and the New Golden Age of Software Engineering](https://medium.com/@drensin/elephants-goldfish-and-the-new-golden-age-of-software-engineering-c33641a48874) (Medium, 2026).
*   [OpenSpec Change-Mode Integration Design](openspec.md).
