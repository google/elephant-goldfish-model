# EGM Architecture & System Lifecycle

*   **Authors:** Jim Quinn ([@quinnjim](https://github.com/quinnjim)), Elise Ewing ([@eewing314](https://github.com/eewing314)), Dave Rensin ([@drensin](https://github.com/drensin))
*   **Status:** Current
*   **Date:** 2026-12-18

--------------------------------------------------------------------------------

## Overview

The **Elephant-Goldfish Model (EGM)** is an implementation of Spec-Driven
Development (SDD) based on [Elephants, Goldfish, and the New Golden Age of Software Engineering](https://medium.com/@drensin/elephants-goldfish-and-the-new-golden-age-of-software-engineering-c33641a48874).
It emphasizes collaborative use of AI for design and review, maintaining verified
technical specifications checked directly into the codebase.

This document specifies the overarching system architecture of EGM: its
component model, its end-to-end dataflow, and its lifecycle across coding agent
runtimes.

## The Problem

Unstructured, conversational AI code generation suffers from four systemic
failure modes:

1.  **Hallucination Cascades & Context Pollution**: When a single LLM thread
    interviews the developer, creates the design, and writes the code, the
    session context accumulates speculative hypotheses and conversational bias.
    The model validates its own faulty assumptions instead of detecting errors.
2.  **Premature Implementation ("Weeds Syndrome")**: Coding agents default to
    writing code immediately in nearby files, bypassing high-level architectural
    placement, simplicity checks (YAGNI), and existing infrastructure reuse.
3.  **Chat Dump Fatigue**: Presenting multi-page design specs or lengthy review
    feedback directly in chat windows clutters conversation history, degrades
    LLM context performance, and creates poor user ergonomics.
4.  **Documentation Drift**: Design documents written during project kickoff
    routinely rot as code evolves, breaking future AI agent onboarding.

## Design Principles

*   **The Elephant & The Goldfish**:

    *   **The Elephant**: A deep-context agent loaded with system history, CUJs,
        and codebase maps to explore requirements and draft designs.
    *   **The Goldfish**: Subagents that start with fresh conversation context
        and review a draft using supplied material and rubrics. Access to
        workspace files, host instructions, and memory depends on the
        [harness](../harnesses.md).

*   **Human Ownership**: AI is a tool for exploration and review; the human
    engineer is responsible for architectural decisions, trade-offs, and owns
    the outcome.

*   **Artifact-First UX**: All long-form deliverables (drafts, summaries, review
    reports) are saved as dedicated artifacts or workspace files (keeping
    scratch outputs outside `openspec/`).

*   **Living Specifications & Pluggable Format Modules**: Specifications are
    checked-in artifacts in the source tree—either `classic` single-file designs
    under `docs/designs/` (zero external CLI required, listed first in greenfield
    selection) or optional OpenSpec Change bundles under `openspec/changes/<slug>/`
    and canonical `openspec/specs/`—and are checked for drift when requested.

## System Architecture & Component Model

The open-source EGM framework is organized into four decoupled subsystems:

### 1. Skills Layer (`skills/`)
Modular agent capabilities executable via slash commands or direct invocation:
*   `egm`: Entry-point router that selects or resumes the next workflow from project context and current artifacts.
*   `egm-brainstorm`: 7-lens shootdown swarm for early concept exploration.
*   `egm-draft`: Section-by-section (`classic`) or stage-by-stage (`openspec`) specification compiler.
*   `egm-review`: Orchestrator for the multi-stage review pipeline.
*   `egm-review-loop`: Concurrent subagent review dispatcher.
*   `egm-resolve`: Interactive resolution and patch application.
*   `egm-drift-report`: CLI-free agent workflow comparing checked-in specs (`docs/designs/` and canonical `openspec/specs/`) and READMEs to code via host search and file-reading tools.
*   `egm-bootstrap`: Recursive bottom-up codebase documentation generator.
*   `egm-lite`: Rapid ad-hoc 5-phase protocol for small iterations and fixes.

### 2. Personas Layer (`agents/`)
Stateless, format-agnostic system prompt instructions for isolated Goldfish
reviewer subagents (Zoom Out, Comprehension, Design Critic, Implementation
Readiness, Codebase Auditor, Structural Validator, Style Editor, and Inventive
Catalyst), the Synthesizer, and the bootstrap orchestrator that `egm-bootstrap`
uses. Review personas accept uniform `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)`
parameters without hardcoding format-specific paths.

### 3. Document Standards & Format Modules (`resources/`)
*   **Document Standards (`resources/document_standards/`)**: Goldfish reviewers
    load the versioned qualitative rubrics listed in the
    [shared runtime resources](../../resources/README.md).
*   **Format Modules (`resources/formats/`)**: Checked-in descriptors
    (`resolver.md`, `classic.md`, `openspec.md`) define layout detection,
    stage-to-scope bindings, optional root-session CLI contracts, write
    boundaries, and drift scopes without adding new slash commands or coupling
    personas to repository layouts.

### 4. Living Documentation (`docs/`)
User guides (`getting_started.md`, `faq.md`, `harnesses.md`, `privacy.md`) and
technical design specifications (`docs/designs/`).

## End-to-End Lifecycle & Dataflow

The EGM development pipeline transitions artifacts through five disciplined
phases:

```mermaid
sequenceDiagram
    autonumber
    actor Human as Software Engineer
    participant Elephant as Elephant (Brainstorm & Draft)
    participant Artifact as Spec Output (docs/designs/ or openspec/changes/<slug>/)
    participant Reviewer as Goldfish Reviewers
    participant VCS as Version Control (PR)
    participant Coder as Implementation Agent

    Human->>Elephant: /egm-brainstorm (Multi-Lens Ideation & Shootdown)
    Elephant->>Artifact: Write concepts_brief.md (scratch) & optional proposal.md / RFC
    Human->>Elephant: /egm-draft
    Elephant->>Artifact: Write docs/designs/FEATURE.md or openspec/changes/<slug>/
    Human->>Reviewer: /egm-review <target>
    Reviewer->>Artifact: Write review reports & findings (scratch outside openspec/)
    Human->>Reviewer: Triage & resolve findings (/egm-resolve)
    Human->>VCS: Open Pull Request with specification
    VCS-->>Human: Spec Approved & Merged
    Human->>Coder: Implement against approved specification
```

### Phase 1: Upstream Ideation & Multi-Lens Shootdown (The Elephant)

*   **Command**: `/egm-brainstorm`
*   **Mechanics**: The Elephant interviews the engineer to anchor a core hypothesis,
    then spawns a 7-lens Goldfish swarm to shoot down flawed assumptions.
*   **Output**: A structured brief written to `concepts_brief.md` in the
    resolved scratch directory (never inside `openspec/`). At Step 4 handoff,
    optionally publishes a `classic` RFC under `docs/designs/<feature>.md` or
    initializes a single-file `openspec/changes/<slug>/proposal.md`.

### Phase 2: Spec Authoring

*   **Command**: `/egm-draft`
*   **Mechanics**: Resolves the active Format Module via `resources/formats/resolver.md`
    and converts the concepts brief (or discussion notes) into either a
    `classic` design document (`docs/designs/<feature>.md`) or an OpenSpec
    Change bundle (`openspec/changes/<slug>/{proposal.md, design.md, specs/*/spec.md}`
    plus `tasks.md` in `full` profile).

### Phase 3: Isolated Verification (The Goldfish)

*   **Command**: `/egm-review`
*   **Execution**: The [review skill](../../skills/egm-review/SKILL.md) maps
    the target via the active Format Module into `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)`
    and runs the five-stage review (skipping Implementation Readiness cleanly
    when `DetailedRange`/`tasks.md` is absent, and substituting root-session
    deterministic OpenSpec checks for `egm-structural` on OpenSpec bundles).
*   **Delegation**: The parent launches the comprehension reviewer directly.
    Other stages can use the synthesizer or direct dispatch, depending on the
    workflow and harness. Goldfish review requires fresh-context delegation.

### Phase 4: Human Review & Submission

*   The human engineer resolves or rejects Goldfish findings using
    `/egm-resolve`, updates the design doc or active Change bundle (within its
    prompt-enforced write boundary), and submits the specification via Pull
    Request for human peer review.

### Phase 5: Implementation & Drift Monitoring

*   **Execution**: An implementation-readiness report, when available, informs
    the human approval decision. A feature-spec-only or OpenSpec `lite` review
    covers the spec. Once the human authorizes implementation, coding agents
    follow the approved design and its file write boundary / tasks list.
*   **Phase Write Boundaries**: Phases 1–4 should write only design and review
    materials: scratch briefs/drafts/reports (always outside `openspec/`),
    `docs/designs/<feature>.md` plus `SITEMAP.md`/`README.md` (`classic`), or
    `openspec/changes/<slug>/{proposal.md, design.md, tasks.md, specs/<capability>/spec.md}`
    (`openspec`, strictly excluding `.openspec.yaml`, canonical `openspec/specs/**`,
    `openspec/changes/archive/**`, `openspec/config.yaml`, `openspec/config.yml`,
    and `openspec/schemas/**`). User-approved external review context can be saved
    in the resolved scratch directory outside `openspec/`. Treat saved context as
    reference material. Production source and dependency edits belong to Phase 5.
    Skills express this boundary as an instruction. The allowed-output list is a
    convention in that instruction, not a boundary the host enforces. Whether a
    write outside the list is refused depends on the host's permissions. An
    acceptance check is to attempt a write outside the list, to a disposable file
    that is not production source, and see whether the host refuses it. If the
    write succeeds, the host permissions do not enforce the boundary.
*   **Maintenance**: Run `/egm-drift-report` (CLI-free in all formats) as
    needed to detect divergence between codebase implementations and checked-in
    design docs (`docs/designs/`) or canonical OpenSpec specs (`openspec/specs/`,
    annotating capabilities touched by active changes as `in-flight`).

## Artifact-First UX Protocol

To maintain conversation health and prevent context degradation, all EGM skills
adhere to the following UX protocol:

Write proposals, drafts, and review reports to artifacts or workspace files
using the [host's available surfaces](../harnesses.md), keeping scratch
artifacts (`concepts_brief.md`, `design_draft.md`, `*_report.md`,
`goldfish_review_report.md`, `{YYYY-MM-DD}_DRIFT_REPORT.md`) outside
`openspec/`. Link to the artifact from chat. The selected workflow determines
when to pause for feedback.

## References

*   Dave Rensin, [Elephants, Goldfish, and the New Golden Age of Software Engineering](https://medium.com/@drensin/elephants-goldfish-and-the-new-golden-age-of-software-engineering-c33641a48874) (Medium, 2026).
*   [OpenSpec Change-Mode Integration Design](openspec.md).

## Alternatives Considered

*   **Monolithic In-Thread Review vs. Multi-Subagent Pipeline**:
    *   *Alternative*: Run review prompts sequentially within the same chat
        session.
    *   *Rejection*: Severe context degradation and confirmation bias; the model
        validates its own mistakes.
*   **Direct-to-Code vs. Spec-Driven Development**:
    *   *Alternative*: Prompting agents to generate code directly from feature
        requests.
    *   *Rejection*: Results in higher comment density per kLOC, duplicated
        utility implementations, and zero checked-in architectural memory.
*   **MCP Server vs. Markdown Skills**:
    *   *Alternative*: Ship or require a Model Context Protocol (MCP) server
        (stdio or HTTP) to expose EGM skills, personas, or review tools.
    *   *Rejection*: Local stdio servers add per-session processes and platform
        failure modes. Remote HTTP servers add hosting and auth boundaries for
        local file workflows. Emulating subagents inside an MCP server moves
        model credentials and orchestration outside the host permission model,
        so harnesses still need native adapters.
*   **Mandatory Third-Party CLIs & Default Format Replacement vs. Markdown-First**:
    *   *Alternative*: Replace EGM's Markdown design format as the default or
        require users to install third-party CLIs to run EGM skills.
    *   *Rejection*: Mandatory third-party CLIs block adoption and add external
        maintenance to Markdown-first workflows. Optional format integrations
        (such as OpenSpec Change mode in [`openspec.md`](openspec.md))
        use pluggable Format Modules, keep `classic` Markdown first with zero
        CLI dependency, and never force third-party CLI installs.
