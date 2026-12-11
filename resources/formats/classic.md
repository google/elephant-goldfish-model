<!-- Copyright 2026 Google LLC. SPDX-License-Identifier: Apache-2.0 -->

# Format Module: `classic`

## Identity

- `name`: `classic`
- `mode`: `single-file`
- `cli_required`: `false`

## Detection Markers

- Explicit target under `docs/designs/**` or any standalone `.md` file outside
  `openspec/`.
- Repository containing `docs/designs/` without `openspec/`.
- First option in the greenfield/hybrid selector (`resources/formats/resolver.md`).

## Stage Artifacts

- **Brainstorm (`/egm-brainstorm`)**: Scratch `concepts_brief.md` (optionally
  published as an RFC to `docs/designs/<feature>.md`).
- **Draft (`/egm-draft`)**: Scratch `design_draft.md` during iterative section
  gates, finalized into a single design file `docs/designs/<feature>.md`
  partitioned by `## Detailed Implementation Plan`, registering in
  `docs/designs/SITEMAP.md` if present, and appending the `*Drafted with EGM*`
  footer.

## Review Scope Mapping

- `stage7_structural`: `enabled`
- `RelativeRoot`: repository root
- **Semantic Split Discovery (Single-File Line Split)**:
  1. Read the target `.md` file and scan for `## Detailed Implementation Plan`
     (or equivalent implementation-plan section heading).
  2. Partition into:
     - `FeatureRange` (`ActiveScopeFiles = [<target> (lines 1..SplitLine-1)]`):
       high-level specification, goals, architecture, alternatives, and risks.
     - `DetailedRange` (`ActiveScopeFiles = [<target> (lines SplitLine..EOF)]`):
       file write allowlist, detailed implementation tasks, and verification plan.
  3. If no implementation-plan split exists, `FeatureRange` spans `1..EOF` and
     `DetailedRange` is empty (skip Implementation Readiness review cleanly).
- **Review Pass Scope & Standards**:
  - **Initial Strategic Review** (`egm-zoom-out`, `egm-inventive-catalyst`):
    `FeatureRange` (`resources/document_standards/zoom-out-standard.md`).
  - **Comprehension Test** (`egm-comprehension`, zero codebase context):
    full single file (`1..EOF`).
  - **Critic Review** (`egm-design`, `egm-structural`, `egm-style`):
    `FeatureRange` (`resources/document_standards/feature-spec-standard.md`).
  - **Intermediate Zoom Out** (`egm-zoom-out`):
    `FeatureRange` (`resources/document_standards/zoom-out-standard.md`).
  - **Implementation Readiness Test** (`egm-implementation-readiness`,
    `egm-codebase-details`, `egm-style`): `DetailedRange` with `FeatureRange`
    mounted in `ReadOnlyContextFiles`
    (`resources/document_standards/implementation-readiness-standard.md`).

## Validation Commands

None (`cli_required: false`). Structural validation runs via `egm-structural`
during Critic Review.

## Write Boundary

Prompt-enforced write boundary limited to the target single `.md` file (plus
`docs/designs/SITEMAP.md` if present during `/egm-draft` Step 6). Scratch
artifacts follow `docs/harnesses.md` (`## Artifact Directory`).

## Drift Scope

Audits `docs/designs/*.md` (skipping `README.md` and `SITEMAP.md`) and
directory `README.md` contracts using host file/search tools sequentially in
the active session.
