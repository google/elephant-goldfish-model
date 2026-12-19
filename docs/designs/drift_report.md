# EGM Drift Detection Protocol (Living Specifications & Code Synchronization)

*   **Author:** Jim Quinn ([@quinnjim](https://github.com/quinnjim))
*   **Status:** Current
*   **Date:** 2026-06-07

--------------------------------------------------------------------------------

## Overview

The **EGM Drift Detection Skill** (`/egm-drift-report`) audits checked-in design
documents under `docs/designs/` and package `README.md` hierarchies against
source code to identify and report architectural divergence.

It is intended to be incorporated as a ritual by teams practicing EGM to keep
their design documents in sync with their feature implementations.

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
    participant DesignDir as docs/designs/ Directory
    participant Codebase as Live Codebase
    participant Artifact as Artifact: {YYYY-MM-DD}_DRIFT_REPORT.md

    Human->>DriftSkill: /egm-drift-report [path/to/designs]
    DriftSkill->>DesignDir: List all design specifications
    loop For Each Design Document (Sequential)
        DriftSkill->>DesignDir: Read doc & extract symbols, files, APIs
        DriftSkill->>Codebase: Locate source files & inspect current state
        DriftSkill->>DriftSkill: Compare design vs reality (Detect divergence)
        DriftSkill->>Artifact: Append findings under ## <DOC_NAME>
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

1.  **Intake & Discovery**: Identifies target design folder (`docs/designs/`)
    or package tree (`README.md`).
2.  **Sequential Processing**: Audits documents one-by-one to prevent tool
    buffer overflows and context degradation.
3.  **Source Grounding**: Resolves referenced classes, endpoints, and files via
    code search and file viewing tools. If a document references unlinked symbols,
    the report prompts the engineer to add explicit links for cheaper future scans.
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
6.  **Artifact Output**: Formats all results into `{YYYY-MM-DD}_DRIFT_REPORT.md`
    using strict markdown headings, highest priority first:

    ```markdown
    ## <DESIGN_DOC_NAME>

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
    *   *Design correction*: Update the design document to reflect the code.
    *   *Accept deviation*: Keep both as they are and record why the code
        differs, in the design document or the issue that tracks it.

## Implementation Files

The drift detection skill is implemented across the following files:

| File Path | Type | Purpose & Reason for Existence |
| :-------- | :--- | :----------------------------- |
| `skills/egm-drift-report/SKILL.md` | Skill Definition | Implements `/egm-drift-report` sequential document scanner, divergence heuristics analyzer, and report generator. |
| `skills/egm-drift-report/TEST.md` | Test Plan | Points to `pytest tests/unit` and `TESTING.md` (frontmatter and link checks), and lists the protocol steps to verify interactively. `tests/unit/test_drift_report_scenarios.py` checks the input-check and no-drift scenarios against sample replies. |
| `skills/egm-drift-report/test_scenarios.yaml` | Evaluation Scenario | `detect_all_drift` with a broad `required_pattern` assertion, and `classify_and_prioritize_findings` with assertions scoped to each finding (classification, citations, priority, proposed action, human approval); `missing_target_directory_asks_for_it` (Step 1 asks for a directory) and `matching_code_reports_only_no_drift_detected` (a matching design gets only "No drift detected"); `tests/unit/test_scenario_coverage.py` validates structure, and `tools/managed_agents_eval/runner.py` evaluates the assertions. |

## References

*   Dave Rensin, [Elephants, Goldfish, and the New Golden Age of Software Engineering](https://medium.com/@drensin/elephants-goldfish-and-the-new-golden-age-of-software-engineering-c33641a48874) (Medium, 2026).


