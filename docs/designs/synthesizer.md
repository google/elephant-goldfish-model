# EGM Synthesizer Persona (Swarm Orchestration & Output Aggregation)

*   **Author:** Brian Suchy ([@briansuchy](https://github.com/briansuchy))
*   **Status:** Current
*   **Date:** 2026-12-18

--------------------------------------------------------------------------------

## Overview

The **EGM Synthesizer Persona** (`synthesizer`) is an intermediate
orchestration layer, responsible for starting multiple subagents and
deduplicating feedback across them. It is used to consolidate feedback across
the various subagents started by EGM skills and prevent context window bloat in
runtimes that support nested subagents (e.g., Claude Code).

## The Problem

Directly managing a multi-agent review swarm from the primary user conversation
has challenges:

1.  **Context Pollution & Token Bloat**: Spawning 6 to 12 parallel reviewers
    directly in the root session floods the primary context window with
    thousands of tokens of raw, verbose tool outputs and intermediate subagent
    chatter, degrading the model's reasoning capacity.
2.  **Redundant & Overlapping Critiques**: Multiple reviewers examining the same
    document or specification bundle frequently identify the same underlying
    issue from slightly different perspectives (e.g., structural vs. design).
    Unfiltered output overwhelms the human engineer with duplicate findings.
3.  **Inconsistent Link Formatting**: Stateless subagents often construct
    inconsistent or broken relative file links.
4.  **Chat Stream Interruption**: Dumping raw review traces into the user chat
    violates the Artifact-First UX principle.

## System Architecture & Dataflow

```mermaid
sequenceDiagram
    autonumber
    participant Elephant as Root Elephant Context
    participant Synth as Synthesizer Persona (Intermediate Orchestrator)
    participant Swarm as Goldfish Swarm (Parallel Subagents, optional A/B)
    participant Artifact as Artifact File (in caller-provided ScratchDir, default: goldfish_review_report.md)

    Elephant->>Synth: invoke_subagent (ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot, Reviewers, Standards, ScratchDir)
    Note over Synth: Inspect Mode: REVIEW vs BRAINSTORM
    Synth->>Swarm: invoke_subagent (Concurrent Subagents, optional A/B)
    Note over Swarm: Independent Audits in Zero-Context Windows
    Swarm-->>Synth: Return raw findings & critiques (<repo-relative-path>)
    Note over Synth: Drop ReadOnlyContextFiles leaks, Deduplicate by <repo-relative-path>, Triage (Blocker/Major/Nit)
    Synth->>Artifact: write_to_file (ScratchDir / caller-named report file)
    Synth-->>Elephant: send_message (Completion summary & artifact link)
```

## Operating Modes

The synthesizer operates in two distinct modes depending on the invocation
context:

### 1. `Mode: REVIEW` (Document Audit)

*   **Multi-File & Single-File Scope Propagation**: Passes uniform
    `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)` parameters to every
    spawned reviewer (supporting both single-file line ranges and multi-file
    specification bundles defined by the active Format Module) without
    hardcoding format-specific paths.
*   **Redundant Subagent Spawning (A/B Sampling)**: May launch two independent
    instances of each requested reviewer (e.g., `Hostile Design Critic A` and
    `Hostile Design Critic B`) to maximize finding recall and eliminate
    non-deterministic evaluation gaps.
*   **Read-Only Context Filtering & Per-File Deduplication**: Drops any leaked
    finding whose path and line range fall inside `ReadOnlyContextFiles` outside
    `ActiveScopeFiles` (preserving valid findings when both scopes share one
    file path with disjoint line ranges, such as single-file Implementation
    Readiness), and preserves `<repo-relative-path>` in deduplication keys so
    findings on identical headings in different files are never merged.
*   **Severity Triage**: Categorizes all aggregated findings into three tiers:
    *   🔴 **Blocker**: Architectural flaws, unaddressed SPOFs, missing file
        targets, or unresolvable dependencies.
    *   🟡 **Major**: Incomplete error handling, unstated scaling assumptions, or
        missing verification plans.
    *   🟢 **Nit**: Minor clarity issues, terminology inconsistencies, or
        formatting discrepancies.
*   **Multi-File Target Header, Summary & Citation Normalization**: Emits a
    `**Target:**` header (with a bulleted `**Active Scope Files:**` list for
    multi-file bundles), a severity-by-file `## Summary` table before
    `## Reviewer Status`, and normalized `<repo-relative-path> (lines X-Y, <section>)`
    citations.
*   **Artifact Emission**: Writes the consolidated report inside the
    caller-provided scratch directory (outside any format-managed specification
    directories, defaulting to the working directory only when omitted and safe)
    using the report filename the caller names (`goldfish_review_report.md` if
    none). `egm-review` writes `comprehension_report.md` itself, since the
    Comprehension Test does not use the synthesizer.

--------------------------------------------------------------------------------

### 2. `Mode: BRAINSTORM` (Concept Ideation)

*   **7-Lens Swarm**: Spawns parallel brainstormers across seven perspectives:
    `Skeptical Architect`, `Codebase Grounding Auditor`, `UX & Ergonomics`,
    `Naive Comprehension`, `Implementation Feasibility`, `Structural Design`, and
    `Inventive Catalyst (Contradiction Resolution)`.
*   **Concept Synthesis**: Aggregates divergent ideas, highlights hidden risks,
    identifies existing infrastructure reuse opportunities, and compiles a
    unified `concepts_brief.md` artifact in the caller-provided scratch directory.

--------------------------------------------------------------------------------

## Inter-Agent Communication Contract

1.  **Input Parameters**:
    *   `Mode`: `REVIEW` for document audits or `BRAINSTORM` for concept
        ideation.
    *   `ActiveScopeFiles`: One or more paths under review (optionally annotated
        with line ranges such as `<path> (lines 1-120)` for single-file
        formats). Single-file callers may pass legacy `TargetFile` +
        `LineRange`, which normalize to a one-element `ActiveScopeFiles` list.
    *   `ReadOnlyContextFiles`: Optional format-bound reference paths (such as
        `FeatureRange`/`FeatureScope` during Implementation Readiness or
        canonical base specifications) that reviewers may read selectively and
        must never emit findings against outside `ActiveScopeFiles`.
    *   `RelativeRoot`: Repository root used to resolve and emit
        `<repo-relative-path>` citations consistently across single-file and
        multi-file reviews.
    *   `Reviewers`: Array of reviewer persona shortnames (pre-filtered by the
        caller according to the active Format Module, e.g., omitting
        `structural` when `stage7_structural: skip`).
    *   `Standards`: Key-value mapping of reviewers to standard markdown files.
    *   `GoldfishContext`: Supplementary user-approved context files (separate
        from format-bound `ReadOnlyContextFiles`).
    *   `ScratchDir` & report filename: Parent callers (`egm-review`,
        `egm-review-loop`, `egm-brainstorm`) pass the resolved scratch directory
        explicitly (always outside excluded format-managed specification
        directories; `.claude-plugin/agents/synthesizer.md` accepts task
        `ScratchDir` or `EGM artifact directory: <path>` and validates the
        resolved folder before spawning subagents, refusing excluded
        format-managed specification directories rather than falling back). In
        `Mode: REVIEW`, the synthesizer writes `<ScratchDir>/<report filename>`
        (default `goldfish_review_report.md`). `Mode: BRAINSTORM` always writes
        `<ScratchDir>/concepts_brief.md`.
2.  **Output Contract**:
    *   The synthesizer must never output the full report text in chat or via
        `send_message`.
    *   Unless refusing a write into an excluded format-managed specification
        directory (in which case it spawns no subagents, writes nothing, and
        notifies the parent), it writes the report to disk inside `ScratchDir`
        using file-writing tools.
    *   It returns a single message via `send_message` containing:
        *   Total count of findings by severity.
        *   Per-reviewer execution status (`completed` or `not run`).
        *   Clean link to the generated artifact.

## Implementation Files

| File Path | Type | Purpose & Reason for Existence |
| :-------- | :--- | :----------------------------- |
| `agents/synthesizer.md` | Persona Prompt | Format-agnostic system prompt and operational logic for the `synthesizer` orchestration persona. |
| `.claude-plugin/agents/synthesizer.md` | Claude Code Adapter | Registers the synthesizer with Claude Code, loads the persona, and sets its tool permissions and artifact directory handling. |
| `resources/formats/resolver.md` | Format Resolver | Selects the active Format Module whose `## Stage Artifacts` and `## Review Scope Mapping` define the `ActiveScopeFiles`, `ReadOnlyContextFiles`, and scratch directory rules passed by callers. |

## References

*   Dave Rensin, [Elephants, Goldfish, and the New Golden Age of Software Engineering](https://medium.com/@drensin/elephants-goldfish-and-the-new-golden-age-of-software-engineering-c33641a48874) (Medium, 2026).
*   [OpenSpec Change-Mode Integration Design](openspec.md).
