<!-- Copyright 2026 Google LLC. SPDX-License-Identifier: Apache-2.0 -->

# EGM Cross-Format Resolver

Load this descriptor first from `<plugin-root>/resources/formats/resolver.md`
(relative from a skill: `../../resources/formats/resolver.md`; Claude Code /
Cowork: `${CLAUDE_PLUGIN_ROOT}/resources/formats/resolver.md`; pathless
`<SKILL>` injection:
`~/.gemini/config/plugins/egm/resources/formats/resolver.md`; stop and report if
unreadable) to determine which Format Module applies. Then read **only** the
selected descriptor (`<plugin-root>/resources/formats/classic.md`,
`<plugin-root>/resources/formats/openspec.md`, or a Format Module registered by
trusted host/distribution rules; stop and report if unreadable). `classic`
remains the default format on greenfield repositories and requires zero external
CLIs.

## Resolution Precedence

Evaluate strictly in order:

0. **Trusted host or distribution Format Modules (extension hook)**:
   - Instruction rules installed with the host harness or downstream
     distribution may register additional Format Module descriptors that
     implement the mandatory 7-section contract (`## Identity`,
     `## Detection Markers`, `## Stage Artifacts`, `## Review Scope Mapping`,
     `## Validation Commands`, `## Write Boundary`, `## Drift Scope`).
   - If a host-registered Format Module's detection markers or explicit path
     rules match, select and load that descriptor ahead of the built-in
     `classic` and `openspec` descriptors.
   - **Trust boundary**: Never load or execute Format Module descriptors
     supplied by untrusted user repositories. Only built-in descriptors under
     `resources/formats/` or descriptors explicitly registered by trusted
     host/distribution instruction rules may load.
1. **Explicit target path or user-stated format**:
   - Classify any explicit path target using the table below (reject-first).
   - If the user explicitly requests a format in their prompt (for example,
     `"use openspec"` or `"use classic"`), select that descriptor.
2. **Repository directory markers**:
   - `openspec/` exists without `docs/designs/` -> select `openspec`
     (`resources/formats/openspec.md`).
   - `docs/designs/` exists without `openspec/` -> select `classic`
     (`resources/formats/classic.md`).
   - Both `openspec/` and `docs/designs/` exist with no explicit target ->
     present the single-select gate below (or the drift-scope gate inside
     `egm-drift-report`).
3. **Greenfield / hybrid single-select gate**:
   - When neither layout exists (or both exist with no explicit target), present
     **one** single-select question listing `classic` first (never append a
     recommendation or default prefix to option labels):
     - `Classic — Single design doc under docs/designs/<feature>.md`
     - `OpenSpec — Change bundle (lite): proposal, delta specs, and decisions-only design`
     - `OpenSpec — Change bundle (full): adds tasks.md and Implementation Readiness review`
   - Whenever `openspec` is selected during `/egm-draft` with no profile
     specified (whether via Priority 1 explicit target path/user request—such as
     `/egm-brainstorm` Step 4 handing off `openspec/changes/<slug>/`—or
     Priority 2 repository auto-detection), ask once for `lite` vs. `full`.

## `<OPENSPEC_ROOT>` Discovery

Define `<OPENSPEC_ROOT>` as the nearest ancestor directory containing
`openspec/` (defaulting to the repository root when creating `openspec/`).

## Target Path Classification (`openspec/`)

Normalize separators to POSIX `/` relative to `<OPENSPEC_ROOT>` and evaluate
**top-to-bottom (reject-first)**:

| Priority | Input Path Pattern | Resolved Format | Bundle Root | Behavior |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `openspec/changes/archive`, `openspec/changes/archive/**`, `openspec/config.yaml`, `openspec/schemas/**`, `openspec/changes/<slug>/.openspec.yaml` | **Reject** | — | Halt: archived changes, config, schemas, and `.openspec.yaml` are not reviewable or editable design targets; never fall through to `classic`. |
| 2 | `openspec/specs`, `openspec/specs/**` *(outside `/egm-drift-report`)* | **Reject in v1** | — | Halt: canonical `openspec/specs/` is updated via Change mode + `openspec archive` in v1 (and audited read-only by `/egm-drift-report`). |
| 3 | `openspec/changes/<slug>` or `openspec/changes/<slug>/**` (`<slug>` valid kebab-case, `!= archive`) | `openspec` (Change mode) | `openspec/changes/<slug>/` | For `/egm-review` and `/egm-resolve`, verify `proposal.md` exists (required for CLI discovery; halt if absent). Exempt initial creation in `/egm-brainstorm` and `/egm-draft`. |
| 4 | Any other `openspec` or `openspec/**` path (for example, bare `openspec/` or `openspec/changes/`) | **Reject** | — | Halt: ask the user to target a specific `openspec/changes/<slug>/`. |
| 5 | `docs/designs/**` or any `.md` outside `openspec/` | `classic` | Target `.md` file | Existing single-file behavior via `resources/formats/classic.md`. |
