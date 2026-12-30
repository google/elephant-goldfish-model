# EGM Design Drafting: Specification Authoring & Semantic Boundaries

*   **Authors:** Jim Quinn ([@quinnjim](https://github.com/quinnjim)), Elise Ewing ([@eewing314](https://github.com/eewing314))
*   **Status:** Current
*   **Date:** 2026-12-18

--------------------------------------------------------------------------------

## Overview

The **EGM Design Drafting Skill** (`/egm-draft`) converts the ideation
artifact (`concepts_brief.md` from `/egm-brainstorm` or discussion notes) into
a formal specification laid out according to the active Format Module resolved
via [`resources/formats/resolver.md`](../../resources/formats/resolver.md). It
drafts iteratively—stage-by-stage or section-by-section as defined in the active
Format Module—gathering user approval at each gate before finalization.

Crucially, it establishes **semantic boundaries** (single-file line ranges or
multi-file artifact scopes, per the active Format Module) to enable downstream
multi-agent reviews (`/egm-review`) and automated drift auditing
(`/egm-drift-report`).

## The Problem

Directly asking AI models to author a comprehensive technical design in a single
prompt produces severe quality issues:

1.  **Monolithic Hallucination & Wall-of-Text Output**: Models output massive,
    unstructured markdown blobs directly into the chat pane, making review
    difficult and truncating technical depth.
2.  **Premature Code Dumping**: Instead of focusing on architectural invariants,
    data flows, and file-level rationales, models generate raw, unmaintainable
    helper code.
3.  **Lack of Semantic Structure for Downstream Tooling**: Without strict
    standardized section or artifact boundaries (distinguishing high-level
    requirements and architecture from concrete implementation tasks), automated
    reviewers cannot partition audit responsibilities.

## Design Principles

*   **Stage-by-Stage Iterative Drafting & Per-Stage Re-Reads**: `egm-draft`
    delegates all format-specific stage rules symmetrically to the active Format
    Module resolved via `resources/formats/resolver.md` and re-reads the active
    Format Module's `## Stage Artifacts` and `## Write Boundary` on each
    drafting turn to counteract context compaction across multi-turn
    conversations, requesting user feedback at every gate.
*   **Artifact-First Delivery**: Stage artifacts are written strictly within the
    active Format Module's prompt-enforced `## Write Boundary`, and scratch
    files stay in the resolved scratch directory outside any format-managed
    specification directories. Printing large drafts directly to the chat stream
    is strictly prohibited.
*   **Semantic Split by Design**: Specifications separate high-level intent and
    architecture (`FeatureRange` / `FeatureScope`) from concrete execution steps
    (`DetailedRange` / `DetailedScope`) for targeted downstream Goldfish review.
*   **Exhaustive File & Rationale Enumeration**: When the active Format Module
    and profile include a detailed execution stage, it enumerates files to
    create, modify, or delete with architectural rationales and verification
    steps, without generating raw source code.
*   **Format-Governed Provenance Watermarking**: Provenance watermarks (such as
    `*Drafted with EGM*`) are applied only when specified by the active Format
    Module's `## Stage Artifacts`.

## System Architecture & Workflow

```mermaid
sequenceDiagram
    autonumber
    actor Human as Software Engineer
    participant Draft as egm-draft Skill
    participant Summary as Artifact: concepts_brief.md / notes
    participant DraftArtifact as Active Format Module Stage Artifact(s)
    participant Workspace as Output: Format-Managed Target
    participant Review as egm-review Skill

    Note over Human,Draft: Step 1: Format Resolution (resolver.md) & Predecessor Ingestion
    Human->>Draft: /egm-draft [target]
    Draft->>Summary: Resolve active Format Module & read predecessor context

    Note over Human,Draft: Steps 2-4: Feature Scope Stages (Per-Stage Format Module Re-Read)
    Draft->>DraftArtifact: Draft high-level specification stages per ## Stage Artifacts
    Draft->>Human: Request approval at each stage gate

    Note over Human,Draft: Step 5: Detailed Scope Stage (Skipped if omitted by active profile)
    Draft->>DraftArtifact: Draft file boundary, rationales, and tasks
    Draft->>Human: Request approval on execution plan

    Note over Human,Draft: Step 6: Reconciliation, Validation & Handoff
    Draft->>Summary: Re-read Format Module & reconcile against concepts_brief.md
    Draft->>Human: Report contradictions & architectural additions
    Draft->>Workspace: Finalize & run ## Validation Commands per active Format Module
    Draft->>Human: Provide link & recommend /egm-review
    Human->>Review: /egm-review <TARGET>
```

--------------------------------------------------------------------------------

## The Drafting Protocol (`/egm-draft`)

The `/egm-draft` workflow resolves the active Format Module via
[`resources/formats/resolver.md`](../../resources/formats/resolver.md) and
executes its `## Stage Artifacts`, `## Validation Commands`, and
`## Write Boundary` while preserving EGM's workflow invariants:

### Step 1: Format Resolution & Predecessor Context Ingestion

*   Reads `resources/formats/resolver.md` to select and read **only** the active
    Format Module (`ActiveFormatModule`), halting on rejected paths without
    falling through to a default format.
*   Runs the active Format Module's Step 1 setup, preflight, profile selection,
    and bundle setup/resume rules from `## Stage Artifacts` and
    `## Validation Commands`.
*   Parses `concepts_brief.md` (or `discussion_summary.md` / feature notes),
    verifies user consensus, and resolves any format-required headers (such as
    `Author`).

### Steps 2–5: Iterative Stage-by-Stage Drafting

*   **Per-Stage Re-Read**: Before drafting or revising any stage, `egm-draft`
    re-reads `ActiveFormatModule`'s `## Stage Artifacts` and
    `## Write Boundary` so earlier-turn compaction cannot drop format rules.
*   **Feature Scope Stages (Steps 2–4)**: Authors the active Format Module's
    high-level problem framing, architecture/requirements, and rejected
    alternatives (`Rejected by author: [technical rationale]`), gating once per
    stage.
*   **Detailed Scope Stage (Step 5)**: When included by the active Format Module
    and profile, drafts the file boundary, rationales, tasks, and verification
    plan with zero implementation code and gates for user approval (skipped
    cleanly when the active profile omits a detailed execution artifact).

### Step 6: Reconciliation, Finalization & Validation

*   Re-reads `ActiveFormatModule`'s Step 6 rules (`## Stage Artifacts`,
    `## Validation Commands`, `## Write Boundary`).
*   Reconciles the drafted specification against the predecessor context and
    asks the user to decide each contradiction (never self-grading against the
    Zoom Out standard).
*   Executes the active Format Module's finalization steps (target path,
    indexing, formatting, watermarking where applicable), runs any blocking
    validation commands from `## Validation Commands`, and directs the user to
    run `egm-review` on the finalized target using the host's command form.

--------------------------------------------------------------------------------

## Semantic Boundary Discovery

EGM specifications expose two semantic zones mapped by the active Format
Module's `## Review Scope Mapping`:

1.  **Feature Scope (`FeatureRange` / `FeatureScope`)**: High-level intent,
    architecture, requirements, alternatives, and risks (plus any format-bound
    `ReadOnlyContextFiles`). Audited by Critic Review (Stages 5 and 8 audit
    `FeatureScope` in multi-file bundles or full single file `1..EOF` in classic
    mode; Stage 6 Comprehension audits `FeatureScope + DetailedScope` / full
    file).
2.  **Detailed Scope (`DetailedRange` / `DetailedScope`)**: Concrete file
    boundaries, tasks, and verification plan (empty when omitted by the active
    profile, skipping Implementation Readiness cleanly). Audited by
    **Implementation Readiness Reviewer** (`egm-implementation-readiness`),
    **Codebase Details Auditor** (`egm-codebase-details`), and **Style Editor**
    (`egm-style`).

Terminal footer watermarks (such as `*Drafted with EGM*`) emitted by formats
that enable them are treated as inert structural metadata and excluded from
requirement audits during review and drift analysis.

## Provenance Watermarking

Format Modules that enable provenance watermarking append a delimited footer:

```markdown
--------------------------------------------------------------------------------

*Drafted with EGM*
```

*   **Delimited EOF Placement**: Appended at the absolute end of the document,
    separated from trailing sections (`### Open Questions`) by a horizontal
    line.
*   **Format-Module Controlled**: Formats with strict external schemas omit this
    footer via their `## Stage Artifacts` contract.
*   **Best-Effort & Forward-Looking**: Applies strictly to newly drafted or
    updated specifications in formats that opt in; no retroactive migration
    sweeps or blocking presubmits are imposed on legacy documents.

--------------------------------------------------------------------------------

## Standards Alignment

Read the linked standard for its requirements.

| Authoring Step | Governing Standard |
| :------------- | :----------------- |
| Format Layout & Validation Contracts | [Format resolver](../../resources/formats/resolver.md) and active Format Module (`resources/formats/*.md`) |
| Architecture Outline | [Zoom-out standard](../../resources/document_standards/zoom-out-standard.md) |
| Document Structure | [Feature specification standard](../../resources/document_standards/feature-spec-standard.md) |
| Detailed Plan | [Implementation readiness standard](../../resources/document_standards/implementation-readiness-standard.md) |

--------------------------------------------------------------------------------

## Implementation Files

The drafting capability is implemented across the following skill and reference files:

| File Path | Type | Purpose & Reason for Existence |
| :-------- | :--- | :----------------------------- |
| `skills/egm-draft/SKILL.md` | Skill Definition | Implements `/egm-draft` symmetric Format Module dispatch, per-stage re-reads, approval gates, reconciliation, and finalization. |
| `skills/egm-draft/TEST.md` | Unit Tests | Verification test scenarios validating multi-format drafting, resume, fallback, and finalization workflows. |
| `skills/egm-draft/test_scenarios.yaml` | Test Scenario Definitions | Offline test scenario definitions for drafting (`test_scenario_coverage.py` checks schema/structure only without running a model; live model evals run opt-in via `tools/managed_agents_eval`). |
| `skills/egm-draft/references/design_doc.md` | Document Template | Single-file Markdown design document template referenced by single-file Format Modules. |
| `resources/formats/resolver.md` | Format Resolver | Selects the active Format Module and enforces reject-first path classification. |
| `resources/formats/*.md` | Format Modules | Per-format stage artifacts, validation commands, and write boundaries loaded dynamically by `resolver.md`. |
| `resources/execution_instructions.md` | Execution Instructions | Core execution rules enforcing plugin-root paths, no-code guardrails, silent compliance, and one-question-at-a-time pacing. |

--------------------------------------------------------------------------------

## References

*   Dave Rensin, [Elephants, Goldfish, and the New Golden Age of Software Engineering](https://medium.com/@drensin/elephants-goldfish-and-the-new-golden-age-of-software-engineering-c33641a48874) (Medium, 2026).
*   GitHub, [GitHub Flavored Markdown Spec](https://github.github.com/gfm/).
*   [OpenSpec Change-Mode Integration Design](openspec.md).
