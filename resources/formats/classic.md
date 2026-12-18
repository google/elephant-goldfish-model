<!-- Copyright 2026 Google LLC. SPDX-License-Identifier: Apache-2.0 -->

# Format Module: `classic`

## Identity

- `name`: `classic`
- `mode`: `single-file`
- `cli_required`: `false`

## Detection Markers

- Explicit `.md` target under `docs/designs/**` or outside `openspec/` (and
  inside `/egm-drift-report`, also `docs/designs` or any non-`openspec/` file or
  directory such as `src/` or `docs/rfcs/`).
- Repository containing repo-root `docs/designs/` without `openspec/`.
- First option in the greenfield/hybrid selector (`resources/formats/resolver.md`).

## Stage Artifacts

- **Brainstorm (`/egm-brainstorm`)**:
  - **Working brief (Steps 1–3 & Step 4 Options 2–3)**: Scratch
    `concepts_brief.md` inside the resolved scratch directory.
  - **RFC artifact & location (Step 4 Option 0 — Publish RFC)**:
    `docs/designs/<feature_name>.md`. Write `concepts_brief.md` to
    `docs/designs/<feature_name>.md`, register it in `docs/designs/SITEMAP.md`
    if present (else `docs/designs/README.md` if present), and instruct the user
    to run `egm-draft` on `docs/designs/<feature_name>.md` using the host's
    command form (for example `/egm:egm-draft docs/designs/<feature_name>.md` in
    Claude Code and agy CLI, or the skill picker in Codex).
  - **Step 4 Option 1 (Proceed to `egm-draft`)**: Confirm `concepts_brief.md` is
    saved in the resolved scratch directory and instruct the user to start
    `egm-draft` with the host's command form, noting that `egm-draft` ingests
    `concepts_brief.md` as Priority 1 intake.
- **Draft (`/egm-draft`)**:
  - **Step 1 (Author Header)**: Use `Author` from the ingested brief if present;
    otherwise resolve `git config user.name`, then `GIT_AUTHOR_NAME`; if neither
    is set, prompt the user in chat and record it in the document header.
  - **Iterative Drafting Stages (Steps 2–5)**: Draft iteratively into scratch
    `design_draft.md` in the resolved scratch directory following
    [`skills/egm-draft/references/design_doc.md`](../../skills/egm-draft/references/design_doc.md)
    (gating once per stage):
    - *Step 2 (`Overview & Goals`)*: Frame the business problem and user pain
      points ("The Problem", "Overview", "Goals", and "Non-Goals") in plain
      English Markdown emphasizing the *why* over the *how*.
    - *Step 3 (`Technical Plan`)*: Describe the proposed architecture, new
      components, modified files, API changes, and Mermaid/ASCII data-flow
      diagrams in clear prose.
    - *Step 4 (`Alternatives Considered`)*: Read rejected alternatives from
      `Alternatives Weighed` in the ingested context (do not rely on memory; if
      absent, ask the user which alternatives were rejected and why). Record
      author rejections as `Rejected by author: [technical rationale]` (never
      `Rejected by maintainer` unless linking an upstream issue, discussion, or
      PR URL).
    - *Step 5 (`Detailed Implementation`)*: Draft one unified
      `## Detailed Implementation Plan` enumerating every file to create,
      modify, or delete with concrete rationale, relative links
      (`./sub/README.md`, `../sibling/README.md`), and verification steps (**no
      implementation code**; pseudocode, APIs, or schemas are allowed).
  - **Step 6 (Finalization & Handoff)**:
    1. *Target Directory*: If the user specified a target directory or file, use
       it. Otherwise probe for existing design directories (`docs/designs/`,
       `<project>/docs/designs/`, or a non-scratch `Context File` directory—**excluding**
       `scratch/`, conversation artifact directories, and temporary directories
       so a scratch brief never overrides `docs/designs/`), bind
       `[DiscoveredPath]` (defaulting to `docs/designs/`), and present one
       single-select gate:
       - Option 0: `Save to detected directory: [DiscoveredPath]` -> set
         `<DESIGN_DIR>` to `[DiscoveredPath]`.
       - Option 1: `Specify custom target directory` -> set `<DESIGN_DIR>` to
         the supplied path (if empty write-in, prompt in chat and yield).
    2. *Update Design Index*: Register the new design (`Link, Date, Author,
       Components, Description`) in `<DESIGN_DIR>/SITEMAP.md` if present;
       otherwise register in `<DESIGN_DIR>/README.md` if present.
    3. *Write & Format*: Write `design_draft.md` to `<DESIGN_DIR>/<FEATURE>.md`
       following
       [`skills/egm-draft/references/design_doc.md`](../../skills/egm-draft/references/design_doc.md)
       (including the `*Drafted with EGM*` footer), with clean standard Markdown
       formatting, valid table syntax, and balanced code fences.
    4. *Handoff*: Provide a clickable link to `<DESIGN_PATH>` and recommend
       running `egm-review` on `<DESIGN_PATH>` using the host's command form
       (for example `/egm:egm-review <DESIGN_PATH>` in Claude Code and agy CLI,
       or the skill picker in Codex).
- **Scratch Reports** (`concepts_brief.md`, `design_draft.md`, `*_report.md`,
  `goldfish_review_report.md`, `{YYYY-MM-DD}_DRIFT_REPORT.md`, and saved raw URL
  pages): Follow [`docs/harnesses.md`](../../docs/harnesses.md#artifact-directory)
  (`## Artifact Directory`).

## Review Scope Mapping

- `stage7_structural`: `enabled`
- `RelativeRoot`: repository root
- **Semantic Split Discovery (Single-File Line Split)**:
  1. Read the target `.md` file and scan for `## Detailed Implementation Plan`
     (or synonyms `## Implementation Plan`, `## Work Breakdown`,
     `## Implementation Steps`).
  2. Partition into:
     - **Standard Layout at line `L`**: Assign
       `FeatureRange` (`ActiveScopeFiles = [<target> (lines 1..(L-1))]`) and
       `DetailedRange` (`ActiveScopeFiles = [<target> (lines L..End)]`), post
       `"Discovered semantic boundary at line L. FeatureRange: 1..(L-1), DetailedRange: L..End."`
       in chat, and proceed directly without a confirmation gate.
     - **Ambiguous / Multiple Candidate Headers**: Present one single-select
       gate proposing the most likely split line as Option 0 and custom line
       ranges (write-in) as Option 1.
     - **No Implementation Plan Found**: Notify the user in chat, assign
       `FeatureRange = 1..End` and `DetailedRange = N/A`, and offer to execute
       Stages 5–8 (`Feature spec only`, skipping Implementation Readiness
       cleanly).
- **Review Pass Scope & Standards**:
  - **Initial Strategic Review** (`egm-zoom-out`, `egm-inventive-catalyst`):
    full single file (`1..EOF`)
    ([`resources/document_standards/zoom-out-standard.md`](../document_standards/zoom-out-standard.md)).
  - **Comprehension Test** (`egm-comprehension`, zero codebase context):
    full single file (`1..EOF`).
  - **Critic Review** (`egm-design`, `egm-structural`, `egm-style`):
    `FeatureRange`
    ([`resources/document_standards/feature-spec-standard.md`](../document_standards/feature-spec-standard.md)).
  - **Intermediate Zoom Out** (`egm-zoom-out`):
    full single file (`1..EOF`)
    ([`resources/document_standards/zoom-out-standard.md`](../document_standards/zoom-out-standard.md)).
  - **Implementation Readiness Test** (`egm-implementation-readiness`,
    `egm-codebase-details`, `egm-style`): `DetailedRange` with `FeatureRange`
    mounted in `ReadOnlyContextFiles` (only the `FeatureRange` line span is
    read-only while `DetailedRange` on the same file remains in active scope)
    ([`resources/document_standards/implementation-readiness-standard.md`](../document_standards/implementation-readiness-standard.md)).

## Validation Commands

- `cli_required`: `false`.
- **Preflight**: Confirm the target `.md` file is readable.
- **Critic Review**: Structural validation runs via `egm-structural`.
- **Post-Resolution (`/egm-resolve` Step 5)**: If edits were applied, verify
  `TargetFile` remains structurally coherent and valid Markdown.

## Write Boundary

Prompt-enforced write boundary limited to the target single `.md` file (scoped
to the active `LineRange` during `/egm-resolve`, plus design-index registration
in `docs/designs/SITEMAP.md` or `docs/designs/README.md` during
`/egm-brainstorm` Step 4 Option 0, and `<DESIGN_DIR>/SITEMAP.md` or
`<DESIGN_DIR>/README.md` during `/egm-draft` Step 6 — never an unrelated
repo-root `README.md`). Scratch artifacts follow
[`docs/harnesses.md`](../../docs/harnesses.md#artifact-directory)
(`## Artifact Directory`).

## Drift Scope

CLI-free sequential audit in the active session:

- Resolve targets using host file and search tools (never auditing under
  `openspec/` unless the user selected `Audit both` in a hybrid repository):
  - Default / `docs/designs/`: recursively list `docs/designs/**/*.md` (skipping
    `README.md` and `SITEMAP.md`).
  - Explicit custom design directory (for example, `docs/rfcs/`): recursively
    list `*.md` documents under that directory (skipping index files `README.md`
    and `SITEMAP.md` when other design docs exist, or auditing `README.md`
    contracts when targeting source directories such as `src/`).
  - Explicit single `.md` file: audit that single document.
- Check both forward coverage (documented objects, fields, or files missing from
  code) and reverse coverage (substantive code logic absent from the design doc
  or README).
- Format report headings with full repo-relative paths (`## <REPO_RELATIVE_SPEC_PATH>`)
  and write `{YYYY-MM-DD}_DRIFT_REPORT.md` to the resolved scratch directory.
