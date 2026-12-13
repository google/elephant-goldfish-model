# EGM Design Drafting: Specification Authoring & Semantic Boundaries

*   **Authors:** Jim Quinn ([@quinnjim](https://github.com/quinnjim)), Elise Ewing ([@eewing314](https://github.com/eewing314))
*   **Status:** Current
*   **Date:** 2026-06-06
*   **Last Updated:** 2026-12-13

--------------------------------------------------------------------------------

## Overview

The **EGM Design Drafting Skill** (`/egm-draft`) converts the ideation
artifact (`concepts_brief.md` from `/egm-brainstorm` or discussion notes) into
either a `classic` living design document under `docs/designs/` or an optional
OpenSpec Change bundle under `openspec/changes/<slug>/` (`lite` or `full`). It
drafts iteratively—section-by-section in `classic` mode or stage-by-stage in
OpenSpec Change mode—gathering feedback at each gate before finalization.

Crucially, it establishes **semantic boundaries** (line ranges in `classic` or
file-level artifact scopes in OpenSpec) to enable downstream multi-agent reviews
(`/egm-review`) and automated drift auditing (`/egm-drift-report`).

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

*   **Section- or Stage-by-Stage Iterative Drafting**: `egm-draft` delegates all
    format-specific stage rules symmetrically to the active Format Module
    resolved via `resources/formats/resolver.md` (`classic.md`, `openspec.md`,
    or a host-registered module) and re-reads the active Format Module's
    `## Stage Artifacts` and `## Write Boundary` on each drafting turn to
    counteract context compaction across multi-turn conversations. `classic`
    drafts are authored incrementally (Overview & Goals -> Technical Plan ->
    Alternatives -> Detailed Implementation); OpenSpec Change bundles are
    authored per artifact stage (`proposal.md` -> `specs/<capability>/spec.md`
    -> `design.md` -> `tasks.md` in `full` mode), requesting user feedback
    between stages.
*   **Artifact-First Delivery**: Scratch drafts (`design_draft.md`) are written
    outside `openspec/` (artifact directory or working directory); OpenSpec
    stage artifacts are written directly inside `openspec/changes/<slug>/`
    within the prompt-enforced write boundary. Printing large drafts directly to
    the chat stream is strictly prohibited.
*   **Semantic Split by Design**: Specifications separate high-level intent and
    architecture (`FeatureRange` / `FeatureScope`) from concrete execution steps
    (`DetailedRange` / `DetailedScope`) for targeted downstream Goldfish review.
*   **Exhaustive File & Rationale Enumeration**: The implementation plan
    (`## Detailed Implementation Plan` in `classic` or column-0 `tasks.md` in
    OpenSpec `full`) enumerates files to create, modify, or delete with
    architectural rationales, without generating raw source code.
*   **Classic Provenance Watermarking**: Finalized `classic` documents append
    `*Drafted with EGM*`; OpenSpec Change artifacts omit it to stay conformant
    with upstream OpenSpec templates.

## System Architecture & Workflow

```mermaid
sequenceDiagram
    autonumber
    actor Human as Software Engineer
    participant Draft as egm-draft Skill
    participant Summary as Artifact: concepts_brief.md / notes
    participant DraftArtifact as Scratch design_draft.md (classic) or openspec/changes/<slug>/
    participant Workspace as Output: docs/designs/<FEATURE>.md or openspec/changes/<slug>/
    participant Review as egm-review Skill

    Note over Human,Draft: Step 1: Format Resolution (resolver.md) & Predecessor Ingestion
    Human->>Draft: /egm-draft [target]
    Draft->>Summary: Resolve classic vs. openspec (lite/full) & read predecessor context

    Note over Human,Draft: Steps 2-4: Feature Scope (Overview/Plan/Alternatives or proposal/specs/design)
    Draft->>DraftArtifact: Draft high-level sections or OpenSpec proposal/specs/design (migrating trade-offs)
    Draft->>Human: Request approval at each section/stage gate

    Note over Human,Draft: Step 5: Detailed Scope (Detailed Implementation Plan or tasks.md in full)
    Draft->>DraftArtifact: Draft file boundary & tasks (skipped in OpenSpec lite)
    Draft->>Human: Request approval on execution plan

    Note over Human,Draft: Step 6: Reconciliation, Validation & Handoff
    Draft->>Summary: Reconcile against concepts_brief.md
    Draft->>Human: Report contradictions & architectural additions
    Draft->>Workspace: Finalize classic doc (watermark + index) or run openspec validate / instructions apply
    Draft->>Human: Provide link & recommend /egm-review
    Human->>Review: /egm-review <DESIGN_PATH or openspec/changes/<slug>/>
```

--------------------------------------------------------------------------------

## The Drafting Protocol (`/egm-draft`)

The `/egm-draft` workflow resolves the active Format Module via
[`resources/formats/resolver.md`](../../resources/formats/resolver.md) and
converts the ideation artifact into either a `classic` design doc or an OpenSpec
Change bundle:

### Step 1: Format Resolution & Predecessor Context Ingestion

*   Loads `resources/formats/resolver.md`, then **only** `classic.md` or
    `openspec.md`.
*   In `openspec` mode: runs preflight (shell check, `openspec >= 1.2.0` on
    `PATH` outside repo root, literal `spec-driven` config check, and
    `openspec templates --schema spec-driven --json` confirming `package`
    source). Allows acknowledged fallback to `classic` for a new feature when
    shell/CLI is absent, and halts when resuming an existing change bundle.
    Creates new bundles via `openspec new change <slug> --schema spec-driven`
    (never `openspec init`) or resumes via
    `openspec status --change <slug> --json`.
*   Parses `concepts_brief.md` (or `discussion_summary.md` / feature notes),
    verifies user consensus, and resolves `Author` (in `classic` mode only).

### Step 2: Overview, Problem & Goals (or OpenSpec `proposal.md`)

Drafts the user-facing problem statement, business value, goals, and non-goals
in `design_draft.md` (`classic`), or drafts `openspec/changes/<slug>/proposal.md`
via `openspec instructions proposal --change <slug> --json` if not already
authored by `/egm-brainstorm`.

### Step 3: Technical Plan & Architecture (or OpenSpec `specs/<capability>/spec.md`)

Appends component diagrams (Mermaid), API signatures, and data flow narratives
in `classic` mode, or fetches `openspec instructions specs --change <slug> --json`
and drafts delta specs under `openspec/changes/<slug>/specs/<capability>/spec.md`
(supporting intentional zero-delta refactors when no capability requirements
change).

### Step 4: Alternatives Considered (or OpenSpec `design.md`)

In `classic` mode, documents rejected alternatives from `Alternatives Weighed`
with concrete trade-off justifications. In OpenSpec Change mode, fetches
`openspec instructions design --change <slug> --json`, drafts `design.md`,
migrates rejected alternatives and risks from `proposal.md`'s temporary
`## Alternatives & Risks` section (or `concepts_brief.md`) into `design.md`'s
native `## Decisions` and `## Risks / Trade-offs` sections, and removes the
temporary section from `proposal.md`.

### Step 5: Detailed Implementation Plan (or OpenSpec `tasks.md` in `full`)

Drafts the execution section without implementation code:

*   **`classic` mode**: Unified checklist of files to create, modify, or delete
    with architectural rationales and verification steps.
*   **`openspec` `lite` profile**: Omits `tasks.md` and advances to Step 6.
*   **`openspec` `full` profile**: Fetches
    `openspec instructions tasks --change <slug> --json` and drafts flat
    column-0 task checkboxes (`- [ ] 1.1 ...`) with explicit file paths,
    rationales, and verification steps.

### Step 6: Finalization, Formatting & Validation

*   Reconciles the draft/bundle against the predecessor context and asks the
    user to decide each contradiction (never self-grading against the Zoom Out
    standard).
*   **`classic` mode**: Appends `*Drafted with EGM*`, writes
    `docs/designs/<FEATURE>.md`, registers in `SITEMAP.md` or `README.md`, and
    directs the user to `/egm:egm-review <DESIGN_PATH>`.
*   **`openspec` mode**: Skips `SITEMAP.md`/`README.md` and `*Drafted with EGM*`;
    runs `openspec validate <slug> --type change --no-interactive --json` (when
    `>= 1` delta file exists) plus `openspec instructions apply --change <slug> --json`
    in `full` mode; halts and repairs if validation fails or `state == "blocked"`;
    and directs the user to `/egm:egm-review openspec/changes/<slug>/`.

--------------------------------------------------------------------------------

## Semantic Boundary Discovery

EGM specifications expose two semantic zones for downstream Goldfish review:

1.  **Feature Scope (`FeatureRange` / `FeatureScope`)**:
    *   *`classic`*: Lines 1 through `## Detailed Implementation Plan`.
    *   *`openspec`*: `proposal.md`, `design.md`, and `specs/*/spec.md` (with
        touched canonical `openspec/specs/<capability>/spec.md` mounted
        read-only).
    *   Audited by Initial Strategic Review, Comprehension, Critic Review, and
        Intermediate Zoom Out.
2.  **Detailed Scope (`DetailedRange` / `DetailedScope`)**:
    *   *`classic`*: From `## Detailed Implementation Plan` to EOF.
    *   *`openspec`*: `tasks.md` (`full` profile only; empty in `lite`, skipping
        Implementation Readiness cleanly).
    *   Audited by **Implementation Readiness Reviewer**
        (`egm-implementation-readiness`), **Codebase Details Auditor**
        (`egm-codebase-details`), and **Style Editor** (`egm-style`).

Terminal footer watermarks (`*Drafted with EGM*`) residing at EOF in `classic`
documents are treated as inert structural metadata and excluded from requirement
audits during review and drift analysis.

## Provenance Watermarking

In **`classic` mode only**, finalized `/egm-draft` specs include a footer
watermark:

```markdown
--------------------------------------------------------------------------------

*Drafted with EGM*
```

*   **Delimited EOF Placement**: Appended at the absolute end of the document,
    separated from trailing sections (`### Open Questions`) by a horizontal
    line.
*   **Classic-Only Scope**: Omitted from OpenSpec Change artifacts
    (`openspec/changes/<slug>/**`) to avoid polluting upstream OpenSpec schemas.
*   **Best-Effort & Forward-Looking**: Applies strictly to newly drafted or
    updated `classic` specifications moving forward; no retroactive migration
    sweeps or blocking presubmits are imposed on legacy documents.

--------------------------------------------------------------------------------

## Standards Alignment

Read the linked standard for its requirements.

| Authoring Step | Governing Standard |
| :------------- | :----------------- |
| Format Layout & CLI Contracts | [Format resolver](../../resources/formats/resolver.md), [Classic module](../../resources/formats/classic.md), [OpenSpec module](../../resources/formats/openspec.md) |
| Architecture Outline | [Zoom-out standard](../../resources/document_standards/zoom-out-standard.md) |
| Document Structure | [Feature specification standard](../../resources/document_standards/feature-spec-standard.md) |
| Detailed Plan | [Implementation readiness standard](../../resources/document_standards/implementation-readiness-standard.md) |

--------------------------------------------------------------------------------

## Implementation Files

The drafting capability is implemented across the following skill and reference files:

| File Path | Type | Purpose & Reason for Existence |
| :-------- | :--- | :----------------------------- |
| `skills/egm-draft/SKILL.md` | Skill Definition | Implements `/egm-draft` section-by-section (`classic`) and stage-by-stage (OpenSpec Change mode) authoring, trade-off migration, validation, and finalization. |
| `skills/egm-draft/TEST.md` | Unit Tests | Verification test scenarios validating `classic` and OpenSpec (`lite`/`full`/resume/zero-delta/fallback) drafting and finalization workflows. |
| `skills/egm-draft/test_scenarios.yaml` | Test Scenario Definitions | Offline test scenario definitions for `classic` and OpenSpec drafting; `test_scenario_coverage.py` validates structure. |
| `skills/egm-draft/references/design_doc.md` | Document Template | Canonical `classic` markdown design document template defining required sections and layout. |
| `resources/formats/resolver.md` | Format Resolver | Resolves `classic` vs. `openspec` Change mode and path classification rules. |
| `resources/formats/classic.md` | Format Module | Defines `classic` single-file drafting, `SITEMAP.md` registration, and `*Drafted with EGM*` watermarking. |
| `resources/formats/openspec.md` | Format Module | Defines OpenSpec Change-mode stage artifacts, CLI contracts, and write boundaries. |
| `resources/execution_instructions.md` | Execution Instructions | Core execution rules enforcing no-code guardrails, silent compliance, and one-question-at-a-time pacing. |

--------------------------------------------------------------------------------

## References

*   Dave Rensin, [Elephants, Goldfish, and the New Golden Age of Software Engineering](https://medium.com/@drensin/elephants-goldfish-and-the-new-golden-age-of-software-engineering-c33641a48874) (Medium, 2026).
*   GitHub, [GitHub Flavored Markdown Spec](https://github.github.com/gfm/).
*   [OpenSpec Change-Mode Integration Design](openspec.md).
