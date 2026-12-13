# EGM Drift Detection Protocol (Living Specifications & Code Synchronization)

*   **Author:** Jim Quinn ([@quinnjim](https://github.com/quinnjim))
*   **Status:** Current
*   **Date:** 2026-06-07
*   **Last Updated:** 2026-12-13

--------------------------------------------------------------------------------

## Overview

The **EGM Drift Detection Skill** (`/egm-drift-report`) audits checked-in design
documents under `docs/designs/`, package `README.md` hierarchies, and canonical
OpenSpec specifications under `openspec/specs/<capability>/spec.md` against
source code to identify and report architectural divergence. The skill remains
strictly CLI-free in all formats (it never invokes the `openspec` CLI).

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
    participant SpecDir as docs/designs/ or openspec/specs/
    participant ActiveChanges as openspec/changes/<slug>/ (Read-Only Tagging)
    participant Codebase as Live Codebase
    participant Artifact as Artifact: {YYYY-MM-DD}_DRIFT_REPORT.md (Outside openspec/)

    Human->>DriftSkill: /egm-drift-report [path/to/designs-or-specs]
    DriftSkill->>SpecDir: Resolve Format Module (resolver.md) & list target specs
    opt OpenSpec Layout
        DriftSkill->>ActiveChanges: Check active change folder presence (exclude archive/)
    end
    loop For Each Spec / Design Document (Sequential)
        DriftSkill->>SpecDir: Read spec & extract requirements, symbols, APIs
        DriftSkill->>Codebase: Locate source files & inspect current state
        DriftSkill->>DriftSkill: Compare spec vs reality (tag overlapping capabilities in-flight)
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

1.  **Intake & Discovery**: Loads [`resources/formats/resolver.md`](../../resources/formats/resolver.md),
    [`resources/formats/classic.md`](../../resources/formats/classic.md), and
    [`resources/formats/openspec.md`](../../resources/formats/openspec.md) without
    running any external CLI.
    *   Zero-argument runs auto-select `docs/designs/` (skipping `README.md` and
        `SITEMAP.md`) or canonical `openspec/specs/<capability>/spec.md`, or
        present a single-select prompt (`Audit docs/designs/`,
        `Audit openspec/specs/`, `Audit both`) in hybrid repositories.
    *   Explicit paths support `docs/designs/`, package `README.md` trees,
        `openspec/specs/`, or a single active `openspec/changes/<slug>/`.
    *   `openspec/changes/archive/**` is always rejected.
2.  **Sequential Processing & `in-flight` Tagging**: Audits documents one-by-one
    in the active session to prevent tool buffer overflows and context
    degradation. For canonical OpenSpec specs, inspects directory presence under
    `openspec/changes/<slug>/specs/<capability>/` (explicitly excluding
    `openspec/changes/archive/`) read-only and annotates overlapping
    capabilities as `in-flight (openspec/changes/<slug>/)` without treating
    unmerged active changes as drifted canonical docs.
3.  **Source Grounding**: Resolves referenced classes, endpoints, requirements,
    and files via code search and file viewing tools. For `classic` design docs
    that reference unlinked symbols, the report prompts the engineer to add
    explicit links for cheaper future scans; this symbol-level reverse-coverage
    prompt is suppressed on behavioral OpenSpec specs (`openspec/specs/`),
    which intentionally omit implementation file paths.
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
    repository-relative headings, highest priority first, and **never** inside
    `openspec/` (resolving to the harness artifact directory or configured
    `EGM artifact directory` outside `openspec/`, else `cwd` outside
    `openspec/`, else `<OPENSPEC_ROOT>/` with outside-working-directory
    confirmation):

    ```markdown
    ## <REPO_RELATIVE_SPEC_PATH> [optional: (in-flight: openspec/changes/<slug>/)]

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
    *   *Design correction*: Update the design document or author an OpenSpec
        change to reflect the code.
    *   *Accept deviation*: Keep both as they are and record why the code
        differs, in the design document or the issue that tracks it.

## Implementation Files

The drift detection skill is implemented across the following files:

| File Path | Type | Purpose & Reason for Existence |
| :-------- | :--- | :----------------------------- |
| `resources/formats/resolver.md` | Format Resolver | Resolves `classic` vs. `openspec` layouts and rejects archived paths. |
| `resources/formats/classic.md` | Format Module | Defines `docs/designs/` and `README.md` drift scope. |
| `resources/formats/openspec.md` | Format Module | Defines CLI-free canonical `openspec/specs/` drift scope, `in-flight` tagging, and non-`openspec/` report placement. |
| `skills/egm-drift-report/SKILL.md` | Skill Definition | Implements `/egm-drift-report` sequential document scanner, hybrid gate, `in-flight` tagger, divergence heuristics analyzer, and report generator. |
| `skills/egm-drift-report/TEST.md` | Test Plan | Covers `classic` drift checks, canonical `openspec/specs/` auditing, hybrid single-select gate, `in-flight` folder-presence tagging, and `openspec/changes/archive/**` rejection. |
| `skills/egm-drift-report/test_scenarios.yaml` | Evaluation Scenario | Defines `detect_all_drift`, `classify_and_prioritize_findings`, and `openspec_cli_free_drift_with_inflight_tag`; `tests/unit/test_scenario_coverage.py` validates scenario structure. |

## References

*   Dave Rensin, [Elephants, Goldfish, and the New Golden Age of Software Engineering](https://medium.com/@drensin/elephants-goldfish-and-the-new-golden-age-of-software-engineering-c33641a48874) (Medium, 2026).
*   [OpenSpec Change-Mode Integration Design](openspec.md).
