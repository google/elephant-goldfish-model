# EGM Drift Detection Protocol (Living Specifications & Code Synchronization)

*   **Author:** Jim Quinn ([@quinnjim](https://github.com/quinnjim))
*   **Status:** Current
*   **Date:** 2026-12-18

--------------------------------------------------------------------------------

## Overview

The **EGM Drift Detection Skill** (`/egm-drift-report`) audits checked-in
specifications (resolved via [`resources/formats/resolver.md`](../../resources/formats/resolver.md)
and each active Format Module's `## Drift Scope`) and package `README.md`
hierarchies against source code to identify and report architectural divergence.
The skill remains strictly CLI-free in all formats (it never invokes external
format CLIs).

It is intended to be incorporated as a ritual by teams practicing EGM to keep
their design documents and canonical specifications in sync with their feature
implementations.

## The Problem

Documentation drift, particularly when paired with AI tooling, has these
problems:

1.  **Stale Context**: Without a system to keep them up to date, quick
    point-fixes or untracked refactors leave designs outdated. When a human or
    AI agent consults an outdated spec to design a new feature, they make flawed
    assumptions that lead to broken implementations.

2.  **Silent Architectural Rot**: Without automated verification, differences
    between the intended design and actual code (e.g., hardcoded bypasses
    instead of dynamic resolvers) accumulate unnoticed until production
    incidents occur.

3.  **Human Fatigue**: Manually cross-referencing multi-page design docs against
    dozens of implementation files is tedious and rarely performed consistently.

## System Architecture & Workflow

```mermaid
sequenceDiagram
    autonumber
    actor Human as Software Engineer / Gardener
    participant DriftSkill as egm-drift-report Skill
    participant SpecDir as Format-Managed Spec Root(s)
    participant ActiveChanges as Format-Defined In-Flight Scope (Read-Only)
    participant Codebase as Live Codebase
    participant Artifact as Artifact: {YYYY-MM-DD}_DRIFT_REPORT.md (Resolved Scratch Dir)

    Human->>DriftSkill: /egm-drift-report [path/to/designs-or-specs]
    DriftSkill->>SpecDir: Resolve Format Module(s) via resolver.md & list target specs
    opt Active Format Module Defines Read-Only Annotations
        DriftSkill->>ActiveChanges: Check active change scope per ## Drift Scope (exclude archived paths)
    end
    loop For Each Spec / Design Document (Sequential)
        DriftSkill->>SpecDir: Read spec & extract requirements, symbols, APIs
        DriftSkill->>Codebase: Locate source files & inspect current state
        DriftSkill->>DriftSkill: Compare spec vs reality (apply format-defined annotations)
        DriftSkill->>Artifact: Append findings under ## <repo-relative-path>
    end
    DriftSkill->>Human: Deliver consolidated drift report artifact
    Human->>Codebase: Reconcile drift (code change, design correction, or accepted deviation)
```

--------------------------------------------------------------------------------

### Drift Detection Heuristics

The drift skill audits code against four core divergence categories:

| Divergence Category | Description | Example Reportable Drift |
| :------------------ | :---------- | :----------------------- |
| **Missing Features** | Logic or components described in the design but completely absent in source code. | A scheduled cleanup task specified in the design doc was never implemented in the service binary. |
| **Incomplete Models** | Structs, schemas, dataclasses, or classes missing fields specified in the design. | A model schema in the design defines 5 fields, but the code implementation only has 3. |
| **Logic Shortcuts** | Hardcoded values, mock fallbacks, or bypasses where dynamic logic was designed. | A dynamic quota lookup was designed, but the code uses a hardcoded constant `DEFAULT_QUOTA = 100`. |
| **Architectural Divergence** | Code implemented using different design patterns, frameworks, or dependencies than planned. | The design specified using gRPC service endpoints, but the implementation uses custom HTTP handlers. |

--------------------------------------------------------------------------------

### Execution Protocol

1.  **Intake & Discovery**: Reads [`resources/formats/resolver.md`](../../resources/formats/resolver.md)
    and the applicable Format Module(s) without running any external CLI.
    *   Zero-argument runs auto-select whichever specification layout exists per
        each active Format Module's `## Drift Scope`, or present one
        single-select scope gate in hybrid repositories with multiple
        specification roots.
    *   Explicit paths are classified via `resolver.md` and each active Format
        Module's `## Drift Scope` (rejecting any excluded or archived paths
        defined there).
2.  **Sequential Processing & Format Annotations**: Audits specifications
    one-by-one in the active session to prevent tool buffer overflows and
    context degradation, applying any read-only status annotations (such as
    `in-flight` change tags) defined in the active Format Module's
    `## Drift Scope`.
3.  **Source Grounding**: Resolves referenced classes, endpoints, requirements,
    and files via code search and file viewing tools. For classic design
    documents whose source paths are not explicit, prompts the user to add
    missing source links so future drift checks are cheaper (skipping
    symbol-level reverse-coverage and missing-link prompts on read-only
    behavioral specs per the active Format Module's `## Drift Scope`).
4.  **Difference Filtering**: Reports **ONLY** actionable discrepancies. If the
    implementation matches the design completely, it outputs `"No drift detected."`
5.  **Evidence & Priority**: Each finding cites the design requirement and the
    code evidence, is classified as a missing implementation, an intentional
    deviation (with the commit, issue, code comment or later design that
    records it) or an unexplained deviation, and gets a `High`, `Medium` or
    `Low` priority with a one-sentence reason. Each finding proposes one
    action: `Code change` (implement the design), `Design correction` (update
    the doc to match the code), or `Accept deviation` (a maintainer records why
    the code differs). An intentional deviation never gets a code change.
6.  **Artifact Output**: Writes `{YYYY-MM-DD}_DRIFT_REPORT.md` using full
    repository-relative headings, highest priority first, in the resolved
    scratch directory outside any format-managed specification directories (per
    the active Format Module's Scratch Reports rules):

    ```markdown
    ## <REPO_RELATIVE_SPEC_PATH> [optional format annotation]

    *   **[<Priority>] <Classification>**: <divergence>
        *   Design: <doc path:line and the requirement>
        *   Code: <file:line, or the searches that found nothing>
        *   Record: <for an Intentional deviation, the commit, issue, code comment or later design that records the choice; omit otherwise>
        *   Priority: <one-sentence reason>
        *   Proposed action: <Code change | Design correction | Accept deviation>
    <Or "No drift detected">
    ```

    The skill does not edit code or design documents. A human approves each
    proposed action.

--------------------------------------------------------------------------------

### Operational Maintenance Cadence

To keep documentation living and trustworthy, we recommend (but do not enforce)
the following:

*   **Weekly Gardener Rotation**: Teams running EGM incorporate
    `/egm-drift-report` into their weekly build gardener or oncall checklist.
*   **Reconciliation**: For every finding, a maintainer chooses one of three
    actions. The report's proposed action is a starting point, not a decision.
    *   *Code change*: File an issue or prompt an agent to complete the missing
        implementation. Never the choice for an intentional deviation.
    *   *Design correction*: Update the specification (or author a change
        bundle, per the active Format Module) to reflect the code.
    *   *Accept deviation*: Keep both as they are and record why the code
        differs, in the design document or the issue that tracks it.

## Implementation Files

The drift detection skill is implemented across the following files:

| File Path | Type | Purpose & Reason for Existence |
| :-------- | :--- | :----------------------------- |
| `resources/formats/resolver.md` | Format Resolver | Selects the active Format Module(s) and rejects excluded or archived paths. |
| `resources/formats/*.md` | Format Modules | Per-format `## Drift Scope` and Scratch Reports contracts loaded dynamically by `resolver.md`. |
| `skills/egm-drift-report/SKILL.md` | Skill Definition | Implements `/egm-drift-report` sequential document scanner, hybrid gate, divergence heuristics analyzer, and report generator delegating format specifics to Format Modules. |
| `skills/egm-drift-report/TEST.md` | Manual Test Plan | Manual checklist covering single-format and hybrid drift checks, format-defined annotations, and excluded-path rejection, plus the protocol steps to verify interactively. `tests/unit/test_drift_report_scenarios.py` checks the missing-directory and no-drift scenarios against sample replies. |
| `skills/egm-drift-report/test_scenarios.yaml` | Evaluation Scenario | Defines drift evaluation scenarios (validated structurally by `tests/unit/test_scenario_coverage.py` without running a model; live model evals run opt-in via `tools/managed_agents_eval`). |

## References

*   Dave Rensin, [Elephants, Goldfish, and the New Golden Age of Software Engineering](https://medium.com/@drensin/elephants-goldfish-and-the-new-golden-age-of-software-engineering-c33641a48874) (Medium, 2026).
*   [OpenSpec Change-Mode Integration Design](openspec.md).
