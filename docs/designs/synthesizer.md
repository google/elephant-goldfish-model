# EGM Synthesizer Persona (Swarm Orchestration & Output Aggregation)

*   **Author:** Brian Suchy ([@briansuchy](https://github.com/briansuchy))
*   **Status:** Current
*   **Date:** 2026-07-31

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
    document frequently identify the same underlying issue from slightly
    different perspectives (e.g., structural vs. design). Unfiltered output
    overwhelms the human engineer with duplicate findings.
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
    participant Artifact as Artifact File (caller-named, default: goldfish_review_report.md)

    Elephant->>Synth: invoke_subagent (TargetFile, Reviewers, Standards)
    Note over Synth: Inspect Mode: REVIEW vs BRAINSTORM
    Synth->>Swarm: invoke_subagent (Concurrent Subagents, optional A/B)
    Note over Swarm: Independent Audits in Zero-Context Windows
    Swarm-->>Synth: Return raw findings & critiques
    Note over Synth: Deduplicate, Triage (Blocker/Major/Nit), Normalize Links
    Synth->>Artifact: write_to_file (report file named by the caller)
    Synth-->>Elephant: send_message (Completion summary & artifact link)
```

## Operating Modes

The synthesizer operates in two distinct modes depending on the invocation
context:

### 1. `Mode: REVIEW` (Document Audit)

*   **Redundant Subagent Spawning (A/B Sampling)**: May launch two independent
    instances of each requested reviewer (e.g., `Hostile Design Critic A` and
    `Hostile Design Critic B`) to maximize finding recall and eliminate
    non-deterministic evaluation gaps.
*   **Reviewer Dispatch & Status Tracking**: Dispatches the requested
    `Reviewers` list (optionally as A/B instances) and records each reviewer's
    status (`completed` or `not run`).
*   **Severity Triage**: Categorizes all aggregated findings into three tiers:
    *   🔴 **Blocker**: Architectural flaws, unaddressed SPOFs, missing file
        targets, or unresolvable dependencies.
    *   🟡 **Major**: Incomplete error handling, unstated scaling assumptions, or
        missing verification plans.
    *   🟢 **Nit**: Minor clarity issues, terminology inconsistencies, or
        formatting discrepancies.
*   **Link Normalization**: Constructs clean markdown links for all referenced
    lines: `[path:Lstart-end](path#Lstart-Lend)`.
*   **Artifact Emission**: Writes the consolidated report to
    the report file the caller names, `goldfish_review_report.md` if none.
    `egm-review` writes `comprehension_report.md` itself, since the
    Comprehension Test does not use the synthesizer.

--------------------------------------------------------------------------------

### 2. `Mode: BRAINSTORM` (Concept Ideation)

*   **7-Lens Swarm**: Spawns parallel brainstormers across seven perspectives:
    `Contrarian / YAGNI` (`zoom_out`), `Cost, Quota & Token Economics`
    (`design_critic`), `UX & Developer Ergonomics` (`comprehension`),
    `Migration & Backward Compatibility` (`implementation_readiness`),
    `Observability & SRE Debuggability` (`codebase_details`),
    `Long-Term Tech Debt & Maintenance` (`structural`), and
    `Inventive Catalyst` (`inventive_catalyst`).
*   **Role Title Enforcement**: Subagent role titles end in `-Brainstormer`
    (e.g., `Skeptical Architect Brainstormer`, `UX & Ergonomics Brainstormer`,
    `Inventive Catalyst Brainstormer`).
*   **Concept Synthesis**: Aggregates divergent ideas, highlights hidden risks,
    identifies existing infrastructure reuse opportunities, and compiles a
    unified `concepts_brief.md` artifact.

--------------------------------------------------------------------------------

## Inter-Agent Communication Contract

1.  **Input Parameters**:
    *   `Mode`: `REVIEW` for document audits or `BRAINSTORM` for concept
        ideation.
    *   `TargetFile`: Absolute path to target document.
    *   `LineRange`: Target line bounds (or `full file`).
    *   `Reviewers`: Array of reviewer persona shortnames.
    *   `Standards`: Key-value mapping of reviewers to standard markdown files.
    *   `GoldfishContext`: Supplementary reading list for reviewer baseline.
    *   Report filename (`Mode: REVIEW` only): the file the synthesizer writes;
        `goldfish_review_report.md` if none. `Mode: BRAINSTORM` always writes
        `concepts_brief.md`.
2.  **Output Contract**:
    *   The synthesizer must never output the full report text in chat or via
        `send_message`.
    *   It writes the report to disk using file-writing tools.
    *   It returns a single message via `send_message` containing:
        *   Total count of findings by severity.
        *   Clean link to the generated artifact.

## Implementation Files

| File Path | Type | Purpose & Reason for Existence |
| :-------- | :--- | :----------------------------- |
| `agents/synthesizer.md` | Persona Prompt | System prompt and operational logic for the `synthesizer` orchestration persona. |
| `.claude-plugin/agents/synthesizer.md` | Claude Code Adapter | Registers the synthesizer with Claude Code, loads the persona, and sets its tool permissions. |

## References

*   Dave Rensin, [Elephants, Goldfish, and the New Golden Age of Software Engineering](https://medium.com/@drensin/elephants-goldfish-and-the-new-golden-age-of-software-engineering-c33641a48874) (Medium, 2026).
