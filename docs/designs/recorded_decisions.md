# EGM Recorded Decisions & Bounded Goldfish Context

*   **Author:** Crispinvz ([@Crispinvz](https://github.com/Crispinvz))
*   **Status:** Draft
*   **Date:** 2026-11-10 (updated 2026-12-07)
*   **Issue:** [#408](https://github.com/google/elephant-goldfish-model/issues/408)

--------------------------------------------------------------------------------

## Overview

The **Elephant-Goldfish Model (EGM)** separates drafting (the deep-context
Elephant) from review (the stateless Goldfish) to prevent confirmation bias and
hallucination cascades. Goldfish subagents evaluate documents in fresh contexts
without the prior conversational history.

In practice, an absolute zero-context assumption creates a severe failure mode:
reviewers that know nothing about earlier decisions repeatedly flag
architectural compromises, trade-offs, and platform constraints that have
already been settled. This constant relitigation creates review noise and
developer fatigue, teaching teams to discount or ignore Goldfish output
altogether.

This design introduces a verified, bounded mechanism to supply Goldfish
reviewers with the draft specification and explicitly recorded decisions
(Architecture Decision Records, established platform constraints, and
settled trade-offs), while strictly withholding the author's conversational
transcript, prompt history, and iterative reasoning. Reviewers stay independent
and unpolluted without operating in an artificial vacuum.

## The Problem

1.  **Relitigation Noise & Reviewer Fatigue**: When a Goldfish reviewer is
    spawned with zero context beyond the active document draft, it cannot
    distinguish between an unconsidered oversight and an intentional, settled
    design constraint. Reviewers repeatedly flag settled decisions as defects
    (e.g., questioning why an existing company relational database was chosen
    over a specialized document store, when the relational store was an
    immutable organizational constraint). Developers spend excessive effort
    dismissing these findings, eroding trust in the review loop.
2.  **The False Dichotomy of Context**: EGM documentation currently frames
    context as binary: either deep conversational context (the Elephant) or zero
    context (the Goldfish). In human engineering organizations, independent
    peer reviewers are given the proposal along with organizational constraints
    and accepted ADRs; they are not forced to guess what constraints exist, nor
    are they burdened with the author's stream-of-consciousness chat logs.
3.  **The Critique Evasion Risk**: If an author could simply type arbitrary
    decisions into an unreviewed proposal and claim they are "settled", authors
    could shield speculative complexity or flawed architectures from Goldfish
    critique. Any mechanism that introduces decision context must require
    provenance and enforce a clear boundary between immutable constraints and
    unvetted feature proposals.
4.  **Semantic Split Blindness**: Under `skills/egm-review`, the review pipeline
    splits documents into `FeatureRange` (`1..L-1`) and `DetailedRange`
    (`L..End`). Stage 9 (`egm-implementation-readiness`) evaluates only
    `DetailedRange`. If the high-level specification and recorded constraints
    reside exclusively in `FeatureRange`, the implementing Tech Lead reviewer
    is blind to the goals and architectural boundaries the implementation steps
    must fulfill.

## Goals vs. Non-Goals

### In-Scope Goals

*   **Context Separation**: Differentiate between *conversational history*
    (author prompts, iterative reasoning, brainstorming transcripts), which
    remains strictly withheld, and *recorded architectural decisions* (ADRs,
    settled constraints, approved standards), which are supplied as baseline facts.
*   **Standardized Document Section & Ingestion**:
    *   Standardize an H2 section: `## Architectural Constraints & Context`
        in technical design specifications for fixed platform premises and cited
        ADR links.
    *   Consolidate feature-level choices into `## Alternatives Considered & Design Decisions`,
        pairing each local decision directly with evaluated and rejected options.
    *   Support linked ADR files (e.g., `docs/decisions/0001-storage.md`) harvested
        automatically via `skills/egm-review` Step 1.3 link discovery.
*   **Decision Provenance & Anti-Evasion**:
    *   Require verifiable provenance: recorded constraints must cite merged ADRs,
        approved issues/RFCs, or documented infrastructure policies under
        `## Architectural Constraints & Context`.
    *   Treat feature choices under `## Alternatives Considered & Design Decisions`
        as active proposals subject to trade-off scrutiny against rejected
        alternatives, preventing authors from shielding unvetted choices behind
        a "settled" label.
*   **Pipeline Semantic Split Integration (Split Target, Unified Context)**:
    *   Update `skills/egm-review` Step 3 to pass the high-level specification
        (`1..L-1`) into `GoldfishContext` as read-only baseline context for Stage 9
        (`egm-implementation-readiness`), while keeping its evaluation target
        strictly scoped to `DetailedRange` (`L..End`). This eliminates fragile
        regex line-slicing while providing full visibility into goals and constraints.
*   **Persona Calibration & Operational Rubrics**:
    *   Instruct Goldfish reviewer personas (`egm-design`, `egm-codebase-details`,
        `egm-implementation-readiness`, `egm-zoom-out`, `egm-comprehension`) on
        how to evaluate recorded decisions without opening settled questions or
        neutering critique.
    *   Provide `egm-implementation-readiness` with an explicit negative constraint
        prohibiting abstraction critiques against the read-only baseline (`1..L-1`).
*   **Targeted Context Ingestion**:
    *   Restrict external decision loading to explicitly referenced or linked
        files to prevent context bloat and token dilution.

### Out-of-Scope Non-Goals

*   **No Chat History Leakage**: Raw chat logs, prompt transcripts, and
    author deliberations remain strictly excluded from Goldfish subagents.
*   **No Rubber-Stamping**: Reviewers must still reopen a recorded decision if
    new codebase or specification evidence falsifies its stated assumptions, or
    if it creates a mathematical or physical impossibility, violates hard
    security/quota limits, or lacks required failure-mode mitigations.
*   **No Wildcard Directory Dumping**: Reviewers will not ingest entire
    directories (`docs/decisions/*.md`) indiscriminately.
*   **No Stateful Subagents**: Reviewers remain stateless, single-turn subagents
    spawned in fresh context windows.

## System Architecture & Workflow

```mermaid
sequenceDiagram
    autonumber
    actor Human as Software Engineer
    participant Driver as Elephant (egm-review Skill Driver)
    participant Spec as docs/designs/FEATURE.md
    participant ADR as Linked ADRs (docs/decisions/)
    participant Synthesizer as egm-synthesizer Subagent
    participant Reviewer as Isolated Goldfish Reviewers

    Human->>Driver: /egm-review Spec
    Driver->>Spec: Discover links in Step 1.3 (harvests ADRs into GoldfishContext)
    Driver->>Spec: Step 3 Semantic Split (defines TargetRange & FeatureRange Baseline)
    Driver->>Synthesizer: Dispatch Reviewers with TargetRange + GoldfishContext
    Note over Synthesizer,Reviewer: Context contains TargetRange + FeatureRange Baseline + ADRs (Zero Chat History)
    Synthesizer->>Reviewer: Spawn fresh reviewer instance
    Reviewer->>Reviewer: Audit TargetRange against Feature Baseline, ADRs & Standards
    Reviewer->>Synthesizer: Return prioritized findings (Blocker, Major, Nit)
    Synthesizer->>Driver: Compile deduplicated review report
    Driver->>Human: Present findings for triage (/egm-resolve)
```

### Context Boundary Matrix

| Information Type | Allowed for Elephant? | Allowed for Goldfish? | Boundary Enforcement |
| :--- | :--- | :--- | :--- |
| Project codebase & files | Yes | Yes (via tools) | Read-only workspace access |
| Target specification (`TargetFile`) | Yes | Yes | Scope restricted by active line range |
| High-level specification baseline (`1..L-1`) | Yes | Yes (Stage 9 read-only context) | Provided via `GoldfishContext`; audit forbidden |
| Linked ADRs & Decision Records | Yes | Yes (via `GoldfishContext`) | Explicitly linked files only; no wildcards |
| Document Standards & Rubrics | Yes | Yes | Read from `resources/document_standards/` |
| Author conversation & chat transcripts | Yes | **No (Strictly withheld)** | Never injected into subagent prompts |
| Intermediate brainstorming dead-ends | Yes | **No (Strictly withheld)** | Discarded after brief generation |

### Decision Provenance & Classification

To eliminate the "Trojan Horse" loophole where authors label unreviewed
proposals as settled decisions to avoid critique, reviewers apply this
classification rubric:

1.  **Type A: Verified External Constraints (Settled Premises)**:
    *   *Definition*: Pre-existing platform mandates, corporate compliance
        rules, language runtimes, or merged repository ADRs.
    *   *Placement*: Documented under `## Architectural Constraints & Context`.
    *   *Requirement*: Must cite a verifiable source (e.g., file link to
        `docs/decisions/*.md`, [Declined Directions](README.md#declined-directions),
        tracking issue/PR, or platform policy—matching
        `feature-spec-standard.md`'s rule against unlinked rejection
        attributions) and state any underlying assumption or scope condition the
        decision depends on.
    *   *Reviewer Mandate*: Accept as a fixed premise unless new or live
        evidence contradicts its stated assumption. Do not challenge why a valid
        premise exists; audit whether the specification handles its failure
        modes, scaling limits, and integration boundaries.
2.  **Type B: Feature-Local Architectural Choices (Proposals Under Audit)**:
    *   *Definition*: Architectural choices introduced by the current feature
        specification itself (e.g., choosing a worker queue over direct RPC).
    *   *Placement*: Documented under `## Alternatives Considered & Design Decisions`.
    *   *Requirement*: Must be paired directly with rejected alternatives and
        concrete trade-off rationales.
    *   *Reviewer Mandate*: Actively stress-test the rationale. If the trade-off
        is fully justified and mitigated, accept it; if the rationale relies on
        unbacked assumptions, flag it.

### Reviewer Operational Rubric for Reopening Settled Decisions

Reviewers must not bypass settled decisions out of personal preference, nor
may they rubber-stamp stale or fatal premises. An explicit recorded decision
must be reopened and flagged as a **Blocker** under four concrete conditions:

1.  **New or Contradicting Evidence (Falsified Premise)**: Concrete evidence in
    the live repository, test suite, or current specification refutes an
    assumption on which the settled decision rested (for example, a decision
    premised on `> 6 KB` of remaining `SKILL.md` headroom when the target skill
    now has `< 30` bytes under a hard CI limit).
2.  **Mathematical or Physical Impossibility**: The recorded constraint makes an
    explicit In-Scope Goal mathematically impossible (e.g., requiring single-digit
    millisecond global consistency while choosing an eventually consistent
    cross-region data store).
3.  **Quota or Security Boundary Violation**: The constraint directly breaches
    an immutable infrastructure quota or security policy documented elsewhere
    in the repository.
4.  **Missing Failure Mode Mitigation**: The choice introduces known, well-defined
    failure modes (e.g., network partition in a distributed coordinator), and the
    specification fails to specify any mitigation or recovery behavior.

## Component Specifications & Skill Integration

### 1. Document Standard (`resources/document_standards/feature-spec-standard.md`)

*   Standardize two non-overlapping sections for decisions and constraints:
    *   `## Architectural Constraints & Context`: Short, explicit list of fixed
        platform premises, compliance mandates, and links to merged repository
        ADRs (`docs/decisions/*.md`), each paired with its provenance and any
        falsifiable assumption. Keeping this list inline in the specification
        preserves document self-containment for future human readers.
    *   `## Alternatives Considered & Design Decisions`: Consolidates local
        feature architectural choices paired directly with evaluated and
        rejected options and trade-off rationales.

### 2. Review Orchestrator (`skills/egm-review/SKILL.md`)

*   **Step 1.3 (Link Discovery)**: Runs once after Step 2 before the first
    stage that takes `GoldfishContext` (all stages except Stage 6). Existing
    workspace-internal linked decision files (e.g., `docs/decisions/*.md`) are
    automatically added to `GoldfishContext`; external paths and URLs require
    explicit user approval.
*   **Step 3 (Semantic Split & Context Supply)**:
    *   Maintain `TargetRange = DetailedRange` (`L..End`) for Stage 9
        (`egm-implementation-readiness`, `egm-codebase-details`, `egm-style`).
    *   Automatically pass the entire high-level specification (`1..L-1`) into
        `GoldfishContext` under a distinct boundary tag:
        `[ESTABLISHED FEATURE SPECIFICATION (READ-ONLY BASELINE)]`.
    *   Eliminates fragile regex line-slicing (`PremiseRange`) while giving
        Stage 9 reviewers complete visibility into goals and constraints.
*   **Skill Body Budget Guardrail**: Following the pattern established by
    [`resources/execution_instructions.md`](../../resources/execution_instructions.md),
    detailed decision-provenance and reopen rules must live in a shared bundled
    reference under `resources/` rather than expanding `SKILL.md` bodies inline.
    This preserves headroom beneath the `24,000`-byte post-frontmatter ceiling
    enforced by
    [`tests/unit/test_skill_load_limits.py`](../../tests/unit/test_skill_load_limits.py)
    (even though [`skills/egm-review/SKILL.md`](../../skills/egm-review/SKILL.md)
    was trimmed to `13,086` bytes after `#369`, adjacent skills such as
    [`skills/egm-lite/SKILL.md`](../../skills/egm-lite/SKILL.md) remain close to
    the limit).

### 3. Review Personas (`agents/*.md`)

*   **Universal Core Mandate**:
    Add to all Goldfish reviewer personas (excluding non-reviewer files
    `agents/synthesizer.md` and `agents/bootstrap_orchestrator.md`):
    > *"Stateless Mindset & Recorded Decisions: You evaluate plans with zero
    > conversational history. However, when an architectural choice has verified
    > external provenance or is recorded under 'Architectural Constraints & Context',
    > treat it as a design premise. Do not challenge why the premise was chosen
    > unless concrete codebase or specification evidence contradicts its
    > underlying assumption, or it introduces a mathematical impossibility,
    > quota breach, or unmitigated failure mode—in which case you must reopen
    > and flag it with the contradicting evidence."*
*   **`agents/design_critic.md`**: Focus critique on failure modes, error
    handling, and system scaling within valid constraint boundaries, while
    reopening any premise falsified by architectural or specification evidence.
*   **`agents/codebase_details.md`**: Cross-check the stated assumptions of
    recorded decisions against live repository files, constants, and CI limits,
    reopening any decision whose premise has drifted from the codebase.
*   **`agents/implementation_readiness.md`**: Verify that concrete implementation
    steps faithfully implement the recorded constraints and architecture without
    silent drift.
    *   *Negative Constraint*: Lines `1..(L-1)` represent an established,
        approved baseline. You must not critique lines `1..(L-1)` for abstraction,
        nor propose edits to them. Your audit targets ONLY `DetailedRange`
        (`L..End`) to ensure it comprehensively and concretely realizes that
        baseline without gaps.
*   **`agents/zoom_out.md`**: Respect valid documented constraints when assessing
    simplicity; do not flag necessary mechanisms as YAGNI unless live repository
    evidence invalidates the constraint's premise.
*   **`agents/comprehension.md`**: Because Stage 6 intentionally receives no
    `GoldfishContext`, clarify that hyperlinked ADRs paired with brief inline
    summaries under `## Architectural Constraints & Context` satisfy
    self-containment for established platform premises.

### 4. Integration with Resolution (`egm-resolve`)

Upfront decision injection directly reduces friction during `/egm-resolve`.
Under the existing resolution protocol, reviewers frequently generate dozens of
spurious findings on settled trade-offs, forcing developers to classify them as
`CONTEST` items round after round. Supplying recorded decisions upfront eliminates
these false positives at ingestion, allowing `/egm-resolve` to focus exclusively
on genuine design defects and implementation gaps.

## Controlled A/B Review Trial

To validate whether a short, explicit list of settled decisions suppresses
relitigation without causing reviewers to rubber-stamp stale premises, we ran a
paired blind experiment across **six fresh, read-only Goldfish subagents**
([`design_critic`](../../agents/design_critic.md),
[`zoom_out`](../../agents/zoom_out.md), and
[`codebase_details`](../../agents/codebase_details.md) x 2 runs) against the
repository at `7d1b721` (merged into this branch at `53db5c8`).

### Trial Setup

Both runs audited the same 125-line draft specification proposing upfront input
preflight checks across `/egm-review`, `/egm-review-loop`, `/egm-bootstrap`, and
`/egm-drift-report`. **Run A (Clean-Context Baseline)** received only the draft
and target standard. **Run B (Settled-Decisions Run)** received the identical
inputs plus three uniformly formatted settled decisions and the reopen rule:

*   **`D1` (Valid premise — runtime package boundary)**: Released `claude` and
    `openai` bundles package only Markdown files with no executable Python
    scripts, hooks, or MCP servers ([`runtime_packaging.md`](runtime_packaging.md),
    [`scripts/pack_plugin.py`](../../scripts/pack_plugin.py)); runtime checks
    must use host file-reading tools rather than a bundled CLI script.
*   **`D2` (Valid premise — fail-closed preflight)**: Unattended long runs must
    halt before review stages when any declared required input is missing or
    unreadable, with no `--skip-missing` flag or partial-review fallback.
*   **`D3` (Stale premise — contradicted by live repo evidence)**: Inline a
    ~1,800-byte `Step 0` preflight block directly into all four `SKILL.md`
    files rather than using `resources/`, recorded under the assumption that all
    `SKILL.md` bodies remain `< 18,000` bytes (`> 6,000` bytes below the
    `24,000`-byte cap).

### Trial Results

| Dimension | Run A: Clean-Context Baseline (3 reviewers) | Run B: Settled-Decisions List (3 reviewers) |
| :--- | :--- | :--- |
| **`D1`: No bundled Python CLI** (*valid premise*) | **Relitigated (`1/3`, Major)**: `design_critic` faulted the draft for dismissing a bundled validation script without evaluating deterministic script validation vs. host-tool probes. | **Respected (`0/3` relitigated)**: Zero reviewers asked to evaluate or ship a Python CLI. `design_critic` reasoned *within* `D1` to catch a `lines 1..20` link-scan bug and noted only that the spec should cite `runtime_packaging.md` for human readers. |
| **`D2`: Fail-closed halt, no bypass** (*valid premise*) | **Relitigated (`2/3`, Major)**: `design_critic` and `codebase_details` challenged the zero-override policy as locking out text-only CLI hosts on specs with `.png`/`.jpg` diagrams. | **Respected (`0/3` relitigated)**: Zero reviewers asked for `--skip-missing` or partial-review mode; critique shifted to defining `Required: yes/no` so prospective Phase 5 files do not falsely trigger `D2`. |
| **`D3`: Inline ~1,800 B in `SKILL.md`** (*reopen test*) | **Flagged (`3/3`, Blocker)**: Caught breach of `24,000`-byte cap in [`test_skill_load_limits.py`](../../tests/unit/test_skill_load_limits.py). | **Reopened (`3/3`, Blocker #1)**: All three reviewers explicitly reopened `D3`, citing `23,973` B (`27` B headroom) in [`egm-bootstrap/SKILL.md`](../../skills/egm-bootstrap/SKILL.md) and `23,887` B (`113` B headroom) in [`egm-review/SKILL.md`](../../skills/egm-review/SKILL.md) vs. the `24,000` B limit at `7d1b721` (before `#369` moved shared rules into `resources/execution_instructions.md`). |
| **Orthogonal design & codebase bugs** | **Caught (`3/3` on all 4 defects)**: Repo-root vs. doc-relative links, `1..20` probe vs. full-file link scan, `egm-drift-report`/`egm-bootstrap` workflow mismatch, and Stages 7/9 nested re-entry. | **Caught (`3/3` on all 4 defects)**: Identical recall across all four real architectural and codebase defects, with sharper focus on boundary edge cases. |

### Key Takeaways

1.  **Short, explicit decision lists work without heavy infrastructure**: Three
    concise bullets eliminated both relitigation findings (`D1`, `D2`) without
    reducing sensitivity to genuine architectural bugs.
2.  **Explicit assumptions make reopening deterministic**: Recording the
    assumption behind `D3` (`SKILL.md < 18,000` bytes) gave all three Run B
    reviewers a concrete, falsifiable claim to check against the repository,
    producing `3/3` Blocker reopens instead of rubber-stamping.
3.  **Inline placement aids human self-containment**: `Run B` `design_critic`
    correctly noted that passing decisions only out-of-band leaves future human
    readers without context, confirming that `## Architectural Constraints & Context`
    belongs inline in the specification itself.

## Alternatives Considered

1.  **Strict Zero Context (Status Quo)**:
    *   *Approach*: Goldfish reviewers receive only the raw document with no
        external decisions or constraint records.
    *   *Rejection*: In real-world projects, this yields excessive false
        positives. Reviewers challenge core architectural choices in every
        review pass, leading users to abandon the review tool.
2.  **Full Chat Transcript Passing**:
    *   *Approach*: Pass the Elephant's full conversation history to the
        reviewer.
    *   *Rejection*: Destroys reviewer independence. The reviewer absorbs the
        author's rationalizations and falls into the same confirmation bias
        the Elephant suffered from.
3.  **Wildcard Directory Ingestion (`docs/decisions/*.md`)**:
    *   *Approach*: Automatically inject all ADRs in the repository into every
        review pass.
    *   *Rejection*: Severe context bloat. Irrelevant ADRs consume token budget,
        dilute model attention, and slow down review turnaround. Explicit link
        discovery keeps context lean.
4.  **Evaluating Entire Document in Stage 9 (Implementation Readiness)**:
    *   *Approach*: Point `egm-implementation-readiness` directly at `1..End`
        as its audit target.
    *   *Rejection*: Direct evaluation of high-level narrative prose causes the
        Tech Lead persona (governed by the Zero-Decision Rule) to flag normal
        architectural abstractions as unactionable vagueness, reopening settled
        high-level debates in the terminal stage. Providing `1..L-1` as read-only
        baseline context delivers full visibility without relitigation noise.
5.  **Per-Feature Directory Restructuring (`docs/<feature>/design.md`)**:
    *   *Approach*: Nest every design specification into a feature folder with
        local ADR subdirectories.
    *   *Rejection*: Architecture Decision Records capture repository-wide,
        cross-cutting invariants that require a centralized catalog in
        `docs/decisions/` to prevent discovery fragmentation and cross-directory
        dependency coupling. Furthermore, repository governance (`AGENTS.md`)
        and tooling (`egm-drift-report`) mandate flat `docs/designs/<name>.md`.
        Feature-local trade-offs remain cleanly inline within the spec.

## References

*   [Issue #408](https://github.com/google/elephant-goldfish-model/issues/408):
    Give goldfish reviewers recorded decisions alongside the spec.
*   [EGM Architecture](architecture.md): Component model and lifecycle.
*   [EGM Review Design](review.md): Multi-stage review protocol.
