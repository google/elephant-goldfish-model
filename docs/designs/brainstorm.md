# EGM Brainstorm: Zero-Doc Upstream Ideation & Multi-Lens Shootdown

*   **Author:** Brian Suchy ([@briansuchy](https://github.com/briansuchy))
*   **Status:** Current
*   **Date:** 2026-07-31
*   **Last Updated:** 2026-12-13

--------------------------------------------------------------------------------

## Overview

The **EGM Brainstorm Skill** (`/egm-brainstorm`) is a fast way to validate
ideas. It is intended to be run early when a human doesn't know what solution
they want yet. It gives early access to a Goldfish swarm for "half-baked"
concepts and can be used before any formal design discussion begins.

## The Problem

Drafting formal technical design documents too early in the ideation cycle leads
to two major failure modes:

1.  **Premature Commitment to Flawed Hypotheses**: When developers write full
    design documents for early-stage ideas, they invest significant effort
    specifying details for a premise that may be unnecessary.

2.  Standard AI chat brainstorming without adversarial review runs the risk of
    sycophancy.

## System Architecture & Workflow

```mermaid
sequenceDiagram
    autonumber
    actor Human as Software Engineer
    participant Brainstorm as egm-brainstorm Skill
    participant Synth as Synthesizer Persona (Mode: BRAINSTORM)
    participant Swarm as 7-Lens Goldfish Swarm
    participant Artifact as Scratch Artifact: concepts_brief.md (Outside openspec/)
    participant Repo as Target Output (classic RFC or openspec/changes/<slug>/proposal.md)

    Human->>Brainstorm: /egm-brainstorm (Raw Feature Idea)
    loop Multi-Turn Chat Drilling
        Brainstorm->>Human: Open-ended probing questions (no multiple-choice modals)
        Human->>Brainstorm: Clarifications & constraints
    end
    Brainstorm->>Human: Summarize anchored hypothesis & confirm readiness
    Human->>Brainstorm: Confirm ready for shootdown
    Brainstorm->>Synth: invoke_subagent (Mode: BRAINSTORM, FeatureConcept, ScratchDir)
    Synth->>Swarm: Parallel shootdown across 7 lenses
    Swarm-->>Synth: Raw critiques & feasibility risks
    Synth->>Artifact: write_to_file (ScratchDir/concepts_brief.md)
    Synth-->>Brainstorm: send_message (Completion & artifact link)
    Brainstorm->>Human: Highlight top objections & invite iteration
    Human->>Brainstorm: Refine or finalize handoff (Step 4)
    opt Option 0/1 Format Handoff
        Brainstorm->>Repo: Resolve Format Module (resolver.md) -> classic RFC or single-file OpenSpec proposal.md
    end
```

### 1. Step 1: Open-Ended Problem Drilling

*   The skill deliberately avoids structured multiple-choice question modals
    (`ask_question`) during early ideation, forcing open-ended exploration in
    chat across multiple turns.
*   Probes the root bottleneck, consuming systems, hard non-negotiable
    invariants, and explicit non-goals.
*   Constructs a 2-3 sentence anchored hypothesis and requires explicit human
    approval before spawning the subagent swarm.
*   Steps 1–3 never invoke external format CLIs (`openspec`).

### 2. Step 2: The 7 Goldfish Brainstorming Lenses

The `synthesizer` persona spawns seven concurrent Goldfish subagents to audit the
concept from distinct, conflicting perspectives:

| Lens / Persona | Core Objective | Key Question Challenged |
| :------------- | :------------- | :---------------------- |
| **1. Contrarian / YAGNI** | Complexity minimization | *Can existing libraries, APIs, or services solve this without new code?* |
| **2. Cost & Resource Economics** | Budget & infrastructure scaling | *What is peak QPS, memory footprint, storage load, or token cost at scale?* |
| **3. UX & Developer Ergonomics** | Usability & cognitive overhead | *Is the CLI/API intuitive? Are error messages actionable, or does it add developer friction?* |
| **4. Migration & Compatibility** | Rollout safety & version skew | *How do existing clients/data migrate? Does this break serialized formats or persistent storage?* |
| **5. Observability & SRE** | Telemetry & debuggability | *Are operations traceable with distributed tracing? Are monitoring metrics and alerts actionable for oncalls?* |
| **6. Tech Debt & Maintenance** | Long-term maintainability | *Does this introduce tightly coupled state machines that will become tech debt in 2 years?* |
| **7. Inventive Catalyst** | Contradiction elimination & inventive transforms | *What fundamental trade-off is this design accepting as inevitable? How can we resolve this conflict using proven software transforms to achieve the Ideal Final Result without compromise?* |

### 3. Step 3: Synthesis into `concepts_brief.md`

The synthesizer receives an explicit resolved scratch directory from
`egm-brainstorm` (the harness artifact directory or configured
`EGM artifact directory` outside `openspec/`, else `cwd` outside `openspec/`,
else `<OPENSPEC_ROOT>/` with outside-working-directory confirmation — **never**
inside `openspec/`) and consolidates multi-lens feedback into
`concepts_brief.md`:

*   Executive Summary & Problem Framing
*   Multi-Lens Analysis & Risk Matrix
*   Scope Boundaries (Goals vs. Non-Goals)
*   Alternatives Weighed (each option rejected during ideation, with the reason the author rejected it)
*   Key Architectural Decisions

### 4. Step 4: Iterative Refinement & Handoff

The engineer reviews the brief, addresses key objections, and decides whether
to:

*   Continue refining the hypothesis with additional Goldfish shootdown passes
    or conclude and keep `concepts_brief.md` for later (both CLI-free).
*   Publish an RFC or transition into **`egm-draft`**:
    *   Loads [`resources/formats/resolver.md`](../../resources/formats/resolver.md)
        and the active Format Module (`classic.md` or `openspec.md`; `classic`
        listed first on greenfield/hybrid gates without `(Recommended)` tags).
    *   **`classic` mode**: Publishes `docs/designs/<feature_name>.md` (updating
        `SITEMAP.md` or `README.md`) or hands `concepts_brief.md` directly to
        `egm-draft`.
    *   **`openspec` Change mode**: Runs pre-mutation preflight (shell check,
        `openspec >= 1.2.0` on `PATH` outside repo root, `config.yaml` literal
        `spec-driven`, and `openspec templates --schema spec-driven --json`
        confirming built-in `package` source — with acknowledged `classic`
        fallback if shell/CLI is unavailable), scans `openspec/specs/` slugs,
        creates `openspec/changes/<slug>/` via
        `openspec new change <slug> --schema spec-driven` (collision prompt on
        exit `1`; never `openspec init`), fetches
        `openspec instructions proposal --change <slug> --json`, writes **one**
        file (`openspec/changes/<slug>/proposal.md`, temporarily appending
        `## Alternatives & Risks`), skips `docs/designs/SITEMAP.md`, and directs
        handoff to `/egm:egm-draft openspec/changes/<slug>/`.

## Implementation Files & Referenced Components

The brainstorm capability is implemented via its core skill definition and
delegates directly to the shared EGM subagent swarm, Format Modules, and
document standards:

### Core Skill Files

| File Path | Type | Purpose & Reason for Existence |
| :-------- | :--- | :----------------------------- |
| `skills/egm-brainstorm/SKILL.md` | Skill Definition | Implements `/egm-brainstorm` workflow, multi-turn open-ended drilling, shootdown delegation, non-`openspec/` scratch placement, and `classic` / OpenSpec Step 4 handoff. |
| `skills/egm-brainstorm/TEST.md` | Unit Tests | Verification test scenarios validating brainstorm ideation, multi-lens critique, and `classic` vs. OpenSpec Step 4 handoff. |
| `skills/egm-brainstorm/test_scenarios.yaml` | Evaluation Benchmark | Benchmark test suite evaluating brainstorm ideation, multi-lens critique, and OpenSpec handoff guardrails. |
| `resources/formats/resolver.md` | Format Resolver | Resolves `classic` vs. `openspec` Change mode at Step 4. |
| `resources/formats/classic.md` | Format Module | Defines `classic` RFC publication and `concepts_brief.md` handoff. |
| `resources/formats/openspec.md` | Format Module | Defines OpenSpec Step 4 preflight, single-file `proposal.md` output, and non-`openspec/` scratch path resolution. |

### Referenced Personas & Infrastructure Components

The ideation shootdown swarm relies on intermediate orchestration and
specialized Goldfish personas defined in `agents/` and document standards:

*   **Intermediate Orchestration**:
    [`agents/synthesizer.md`](../../agents/synthesizer.md) (`Mode: BRAINSTORM`)
    coordinates the parallel fan-out and compiles `concepts_brief.md`.
*   **7-Lens Goldfish Personas**:
    *   [`agents/zoom_out.md`](../../agents/zoom_out.md): Contrarian / YAGNI Lens.
    *   [`agents/design_critic.md`](../../agents/design_critic.md): Cost, Quota & Resource Economics Lens.
    *   [`agents/comprehension.md`](../../agents/comprehension.md): UX & Developer Ergonomics Lens.
    *   [`agents/implementation_readiness.md`](../../agents/implementation_readiness.md): Migration & Compatibility Lens.
    *   [`agents/codebase_details.md`](../../agents/codebase_details.md): Observability & SRE Debuggability Lens.
    *   [`agents/structural.md`](../../agents/structural.md): Maintainability & Tech Debt Lens.
    *   [`agents/inventive_catalyst.md`](../../agents/inventive_catalyst.md): Contradiction Elimination & Inventive Transforms Lens.
*   **Referenced Standards**: Evaluates concepts against
    [`zoom-out-standard.md`](../../resources/document_standards/zoom-out-standard.md)
    and [`heilmeier-standard.md`](../../resources/document_standards/heilmeier-standard.md).

## References

*   Dave Rensin, [Elephants, Goldfish, and the New Golden Age of Software Engineering](https://medium.com/@drensin/elephants-goldfish-and-the-new-golden-age-of-software-engineering-c33641a48874) (Medium, 2026).
*   DARPA, [The Heilmeier Catechism](https://www.darpa.mil/about/heilmeier-catechism).
*   [OpenSpec Change-Mode Integration Design](openspec.md).
