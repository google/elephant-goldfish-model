# Native In-Place OpenSpec Integration via Checked-In Format Modules

**Author**: Elise Ewing (`@eewing314`)
**Date**: 2026-12-18
**Status**: Proposed Design — Full Specification (Expands merged Stage 1 RFC [PR #450](https://github.com/google/elephant-goldfish-model/pull/450) in place; Tracking [Issue #383](https://github.com/google/elephant-goldfish-model/issues/383))

---

## Overview

This document specifies native, in-place [`@fission-ai/openspec`](https://github.com/Fission-AI/OpenSpec) Change-mode support inside **Elephant-Goldfish Model (EGM)** through checked-in **Format Modules** (`resources/formats/`). Today, EGM couples every lifecycle skill and reviewer persona to a single-file Markdown design document under `docs/designs/<feature>.md`, partitioned at `## Detailed Implementation Plan` into a high-level feature specification (`FeatureRange`, audited by `egm-zoom-out`, `egm-inventive-catalyst`, `egm-design`, `egm-structural`, and `egm-style`) and an implementation plan (`DetailedRange`, audited in the Implementation Readiness pass by `egm-implementation-readiness`, `egm-codebase-details`, and `egm-style`), with `egm-comprehension` reviewing the full document. OpenSpec instead organizes each proposed change into a multi-file directory (`openspec/changes/<slug>/`) containing `proposal.md`, delta capability files (`specs/<capability>/spec.md`), `design.md`, and optional `tasks.md`, which `openspec archive` merges into canonical `openspec/specs/<capability>/spec.md`.

Rather than building an import/export translation bridge or adding parallel slash commands, this design introduces four changes across two delivery phases:

1.  **Checked-In Format Modules & Shared Resolver (`resources/formats/`)**: Extracts format detection and greenfield/hybrid selection into `resources/formats/resolver.md`, and isolates per-format artifact paths, authoring procedures, review-scope mapping, validation hooks, write boundaries, and drift rules symmetrically into `resources/formats/classic.md` and `resources/formats/openspec.md`. Existing slash-command names ([`egm-brainstorm`](../../skills/egm-brainstorm/SKILL.md), [`egm-draft`](../../skills/egm-draft/SKILL.md), [`egm-review`](../../skills/egm-review/SKILL.md), [`egm-review-loop`](../../skills/egm-review-loop/SKILL.md), [`egm-resolve`](../../skills/egm-resolve/SKILL.md), and [`egm-drift-report`](../../skills/egm-drift-report/SKILL.md)) stay unchanged (`6` modified skills out of `7` total, with [`egm-bootstrap`](../../skills/egm-bootstrap/SKILL.md) out of scope). Skills keep workflow invariants inline and delegate all format-specific rules symmetrically to the active built-in Format Module resolved from `<plugin-root>/resources/formats/resolver.md` (with blocking unreadable checks and per-stage re-reads during multi-turn `/egm-draft` sessions), keeping every `SKILL.md` body well below the `24,000`-byte limit enforced by [`test_skill_load_limits.py`](../../tests/unit/test_skill_load_limits.py). `classic` remains the default and first option on greenfield repositories because EGM does not bundle the `openspec` CLI.
2.  **OpenSpec Change Mode (`lite` + `full`) on Built-In `spec-driven`**: Supports upstream Change mode (`openspec/changes/<slug>/`) with **`lite`** (omits `tasks.md`, skips the Implementation Readiness pass) and **`full`** (includes `tasks.md`, runs Implementation Readiness review via `egm-implementation-readiness`, `egm-codebase-details`, and `egm-style`) profiles on OpenSpec's built-in `spec-driven` schema.
3.  **Official CLI Delegation with Zero Copied Standards**: Invokes `@fission-ai/openspec` (`>= 1.2.0, < 3.0.0`, verified on `1.2.0` and `2.0.0` and audited through `2.4.2`) exclusively from `PATH` inside the stateful root session (**Elephant**) for change scaffolding, live templates/instructions, task parsing, and schema validation. Stateless, read-only reviewer subagents (**Goldfish**) stay shell-less and format-neutral. EGM copies zero OpenSpec templates or standards into `resources/document_standards/`, skips [`egm-structural`](../../agents/structural.md) on OpenSpec bundles in favor of root-session CLI and parity checks, and retains [`egm-style`](../../agents/style.md) protected by a concise format-neutral syntax guard.
4.  **Multi-File Goldfish Fan-Out, Scoped Write Boundaries & CLI-Free Drift Auditing**: Generalizes all [`agents/`](../../agents/) prompts around `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)`, limits [`egm-resolve`](../../skills/egm-resolve/SKILL.md) edits to the active change bundle's Markdown artifacts (excluding `.openspec.yaml` and canonical `openspec/specs/`), and extends [`egm-drift-report`](../../skills/egm-drift-report/SKILL.md) without requiring the `openspec` CLI to audit `docs/designs/`, canonical `openspec/specs/`, or hybrid repositories.

### Key Terminology

| Term | Meaning in EGM |
| :--- | :--- |
| **Elephant / Goldfish** | Stateful root coding session (**Elephant**, holds shell/write tools) vs. stateless, read-only, shell-less reviewer subagents (**Goldfish** under [`agents/`](../../agents/)). |
| **Review Passes vs. Steps vs. Phases** | **Review Passes** (`egm-review` pipeline) = Initial Strategic Review (`egm-zoom-out`, `egm-inventive-catalyst`), Comprehension Test (`egm-comprehension`), Critic Review (`egm-design`, `egm-structural`, `egm-style`), Intermediate Zoom Out (`egm-zoom-out`), and Implementation Readiness Test (`egm-implementation-readiness`, `egm-codebase-details`, `egm-style`). **Step** = numbered procedure inside a skill. **Phase** (`1`–`2`) = delivery PR milestone. |
| **`FeatureRange` / `DetailedRange`** | In `classic` single-file designs, lines before vs. at/after `## Detailed Implementation Plan`. In OpenSpec Change mode, mapped to `FeatureScope` (`proposal.md`, `design.md`, `specs/*/spec.md`) and `DetailedScope` (`tasks.md`). |
| **`lite` vs. `full`** | OpenSpec Change-mode depth profiles on built-in `spec-driven`: `lite` writes `proposal.md`, `specs/`, and a decisions-only `design.md` (no `tasks.md`, skipping the Implementation Readiness pass); `full` adds `tasks.md` and runs the Implementation Readiness pass (`egm-implementation-readiness`, `egm-codebase-details`, `egm-style`). |
| **`PROPOSE FIX` / `CONTEST`** | `/egm-resolve` triage actions: apply an edit addressing a finding (`PROPOSE FIX`) or decline/waive a finding with rationale (`CONTEST`). |
| **Scratch reports** | Transient workflow outputs (`concepts_brief.md`, `design_draft.md`, `*_report.md`, `goldfish_review_report.md`, `{YYYY-MM-DD}_DRIFT_REPORT.md`) written to the harness artifact directory (`EGM artifact directory:` override) or working directory outside `openspec/`, never inside `openspec/`. |

---

## The Problem

Teams adopting OpenSpec already author structured multi-file change bundles (`proposal.md`, delta `specs/*/spec.md`, `design.md`, and optional `tasks.md`), yet EGM's current skills assume every feature lives in a single `docs/designs/<feature>.md` file. Today:

*   Teams must manually translate between EGM's single-file layout and OpenSpec bundles, creating two diverging sources of truth.
*   Running existing EGM review or drift skills directly on an `openspec/` tree breaks or emits false positives across multiple skills.
*   Duplicating OpenSpec branching inline across six `skills/*/SKILL.md` files scatters format logic and erodes headroom under the `24,000`-byte skill body cap enforced by [`test_skill_load_limits.py`](../../tests/unit/test_skill_load_limits.py).

### Concrete Example: What Breaks Today (`add-oauth-login`)

Consider an engineer working on an OpenSpec change at `openspec/changes/add-oauth-login/`:

```text
openspec/
├── specs/auth/spec.md                         # Canonical base spec (already merged)
└── changes/add-oauth-login/
    ├── .openspec.yaml                         # Schema metadata (schema: spec-driven)
    ├── proposal.md                            # Why, What Changes, Capabilities, Impact
    ├── design.md                              # Context, Goals/Non-Goals, Decisions, Risks
    ├── tasks.md                               # Optional (present in full, omitted in lite)
    └── specs/auth/spec.md                     # ## ADDED / ## MODIFIED Requirements delta
```

Running EGM against this bundle today fails in six ways:

1.  **Single-file split breaks**: `/egm-review` expects one file split at `## Detailed Implementation Plan`; targeting `specs/auth/spec.md` leaves `proposal.md`, `design.md`, `tasks.md`, and the canonical base spec `openspec/specs/auth/spec.md` omitted from the review.
2.  **`egm-structural` spams false blockers**: Checking `proposal.md` or `specs/auth/spec.md` against [`feature-spec-standard.md`](../../resources/document_standards/feature-spec-standard.md) flags missing EGM headings instead of validating OpenSpec's schema.
3.  **`egm-style` breaks OpenSpec parsers**: Tightening RFC-2119 keywords (`SHALL`, `MUST`), rewording `### Requirement:` titles, or flattening `#### Scenario:` (`WHEN`/`THEN`) bullets causes `openspec validate` or `openspec archive` to fail.
4.  **Implementation Readiness review fails on `lite` changes**: Omitting `tasks.md` breaks the Implementation Readiness pass (`egm-implementation-readiness`, `egm-codebase-details`, `egm-style`) instead of skipping it cleanly.
5.  **`/egm-resolve` lacks change-bundle scoping**: Without explicit write boundaries, resolution can edit canonical `openspec/specs/auth/spec.md` or `.openspec.yaml` directly instead of authoring `MODIFIED` deltas inside `openspec/changes/add-oauth-login/specs/`.
6.  **`/egm-drift-report` misses `openspec/specs/`**: It scans only `docs/designs/` and directory `README.md` contracts, ignoring canonical OpenSpec specifications.

---

## Goals

*   **G1 — Checked-In Format Module Seam**: Isolate format routing in `resources/formats/resolver.md`, keep `classic` as the greenfield default, move all per-format authoring, scoping, validation, write-boundary, and drift rules symmetrically into packaged built-in descriptors (`resources/formats/classic.md` and `resources/formats/openspec.md`) with blocking plugin-root reads and per-stage re-reads in `egm-draft`, keep all existing slash-command names unchanged, and keep every `skills/*/SKILL.md` body `<= 24,000` bytes.
*   **G2 — Native OpenSpec Change Mode (`lite` + `full`)**: Support in-place brainstorming, drafting, multi-file review, and resolution on `openspec/changes/<slug>/` using built-in `spec-driven`, with `lite` omitting `tasks.md` (skipping Implementation Readiness review) and `full` including `tasks.md` and the Implementation Readiness pass (`egm-implementation-readiness`, `egm-codebase-details`, `egm-style`).
*   **G3 — Official CLI Delegation Without Bundling**: Delegate schema validation, scaffolding, template retrieval, and task parsing to `@fission-ai/openspec` (`>= 1.2.0, < 3.0.0`) from `PATH` in the root Elephant session without bundling Node.js or `@fission-ai/openspec` in EGM releases.
*   **G4 — Safe Fallback & Zero Regression on Classic Repos**: Preserve `classic` as the first greenfield option and leave existing `docs/designs/` repositories untouched. On missing shell or CLI, provide explicit remediation (allowing acknowledged `classic` fallback for new features and optional semantic-only `/egm-review` on existing change bundles).
*   **G5 — Zero Copied OpenSpec Standards & Format-Neutral Personas**: Keep [`agents/`](../../agents/) free of OpenSpec-specific paths or dialect terms, store zero copied OpenSpec templates or standards in [`resources/document_standards/`](../../resources/document_standards/), skip [`egm-structural`](../../agents/structural.md) on OpenSpec bundles, and guard normative syntax inside [`egm-style`](../../agents/style.md).
*   **G6 — CLI-Free Drift Auditing & Cross-Platform Tests**: Extend [`egm-drift-report`](../../skills/egm-drift-report/SKILL.md) to audit `docs/designs/`, canonical `openspec/specs/`, or hybrid repositories with zero CLI dependency, backed by static unit tests (no Node/`openspec` required in `tests.yml`) and a dedicated cross-platform (`ubuntu-24.04` + `windows-2025`) live CLI fixture workflow.

---

## Non-Goals

*   **NG1 — Static Fallback Validator or Custom OpenSpec Schemas in v1**: EGM will not ship a Python re-implementation of `openspec validate`, copy an `openspec-standard.md` into `resources/document_standards/`, or support custom `openspec/schemas/` topologies (including repo-local `openspec/schemas/spec-driven/` shadowing). v1 runs strictly on OpenSpec's built-in `package`-sourced `spec-driven` schema.
*   **NG2 — External / Custom Format Modules or `.egm.yaml` in v1**: Only the two built-in descriptors packaged under `<plugin-root>/resources/formats/` (`classic.md` and `openspec.md`) load in v1; user repositories and external/host extension hooks cannot register arbitrary prompt descriptors or custom write boundaries. Both a trusted host/distribution extension hook and repository-level `.egm.yaml` pinning are deferred past v1 (`## Future Improvements`).
*   **NG3 — New Top-Level Skills or Reviewer Personas**: No `/egm-draft-openspec`, `/egm-review-openspec`, or `egm-openspec` persona will be added.
*   **NG4 — Living-Spec Mode / Direct Editing of `openspec/specs/` in v1**: Authoring, reviewing, or resolving canonical `openspec/specs/<capability>/` files directly in place (including nested multi-level `openspec/specs/` trees) is out of scope for v1; canonical specs are updated via Change mode + `openspec archive` and audited read-only by `/egm-drift-report`.
*   **NG5 — Flipping Greenfield Default Ordering to OpenSpec**: EGM will not bundle the `openspec` CLI with its plugin; `classic` remains the first option in the greenfield selector permanently.
*   **NG6 — Organization-Specific Decorators & Unrelated Skills**: Downstream metadata headers or requirement-ID decorators stay outside this public repository (downstream distributions can extend `resources/formats/` separately). [`egm-bootstrap`](../../skills/egm-bootstrap/SKILL.md) is out of scope.

---

## Critical User Journeys (CUJs)

### CUJ 1: Greenfield Feature in Change Mode (`lite`)

*   **Given**: A repository with neither `openspec/` nor `docs/designs/`, a shell-capable harness, and `@fission-ai/openspec` (`>= 1.2.0, < 3.0.0`) installed on `PATH`.
*   **When**: The user runs `/egm-brainstorm` for a new feature, selects `OpenSpec — Change bundle (lite)` at the greenfield gate (where `classic` appears first), completes ideation, then runs `/egm-draft` followed by `/egm-review`.
*   **Then**:
    1.  `/egm-brainstorm` keeps ideation in scratch `concepts_brief.md`. At Step 4 handoff, it verifies the built-in `spec-driven` schema, calls `openspec new change` directly (without running `openspec init`), and outputs one file: `openspec/changes/<slug>/proposal.md` with a temporary `## Alternatives & Risks` section preserving brainstorm trade-offs.
    2.  `/egm-draft` queries live `openspec instructions` for `specs` and `design`, writes delta `specs/<capability>/spec.md` and a decisions-only `design.md` (migrating alternatives and risks into `design.md`'s native `## Decisions` and `## Risks / Trade-offs` sections and removing the temporary section from `proposal.md`), skips `tasks.md`, and runs `openspec validate --type change` when delta files exist.
    3.  `/egm-review` runs Initial Strategic Review, Comprehension Test, Critic Review, and Intermediate Zoom Out across `[proposal.md, design.md, specs/*/spec.md]` (skipping `egm-structural`, running root-session CLI + parity checks, keeping `egm-style`), writes scratch reports outside `openspec/`, and skips the Implementation Readiness pass (`egm-implementation-readiness`, `egm-codebase-details`, `egm-style`) because `tasks.md` is absent.

### CUJ 2: Existing OpenSpec Repo in Change Mode (`full`) with Delta Review & Resolution

*   **Given**: A repository with canonical `openspec/specs/auth/spec.md` and an active `full` change bundle `openspec/changes/add-oauth-login/` (including `tasks.md`).
*   **When**: The user runs `/egm-review openspec/changes/add-oauth-login/specs/auth/spec.md` and then `/egm-resolve`.
*   **Then**:
    1.  `/egm-review` normalizes the nested file target to bundle root `openspec/changes/add-oauth-login/`, warns if a sibling active change (excluding `archive/`) also touches `auth`, and supplies `openspec/specs/auth/spec.md` in `ReadOnlyContextFiles` with instructions to read it selectively to catch dropped scenarios or contradictions.
    2.  Reviewers cite repo-relative paths without emitting findings against `ReadOnlyContextFiles`. Critic Review runs `egm-design` and `egm-style` alongside root-session `openspec validate --type change`, capability parity (`proposal.md` vs. `specs/`), and base-spec delta-header existence checks; the Implementation Readiness pass (`egm-implementation-readiness`, `egm-codebase-details`, `egm-style`) audits `tasks.md` alongside `openspec instructions apply`.
    3.  `/egm-resolve` treats CLI `ERROR`s as non-contestable blockers (while `WARNING`s remain contestable without deadlock), routes normative base-spec clarifications to `MODIFIED` deltas under `openspec/changes/add-oauth-login/specs/`, keeps edits inside the bundle's prompt-enforced write boundary (excluding `.openspec.yaml`), and re-validates before exiting.

### CUJ 3: Legacy `classic` Repository or Missing-Shell / Missing-CLI Environment

*   **Given**: Either (a) a repository containing `docs/designs/` and no `openspec/`, or (b) an OpenSpec or greenfield repository inside a shell-less harness (such as Copilot CLI's `egm:egm` agent) or without `openspec` `>= 1.2.0, < 3.0.0` on `PATH`.
*   **When**: The user runs `/egm-brainstorm`, `/egm-draft`, `/egm-review`, or `/egm-resolve`.
*   **Then**:
    1.  In case (a), EGM loads `resources/formats/classic.md` with unchanged single-file behavior.
    2.  In case (b), EGM distinguishes missing shell access from a missing/outdated `openspec` binary. When starting a **new** feature (even in an existing OpenSpec repo), EGM prints a clear warning and allows proceeding in `classic` (`docs/designs/<feature>.md`) after explicit user acknowledgment that the output will not be in OpenSpec format. When targeting an **existing** OpenSpec change bundle, `/egm-review` offers aborting vs. running semantic-only Goldfish review stamped with a `"CLI validation skipped"` banner, while `/egm-resolve` and resuming an existing change in `/egm-draft` halt with remediation steps.

### CUJ 4: Hybrid Repository Drift Audit

*   **Given**: A repository containing both `docs/designs/` and canonical `openspec/specs/` (plus an active unarchived change under `openspec/changes/` touching `auth`).
*   **When**: The user runs `/egm-drift-report` with no arguments (even inside a shell-less harness without `openspec` installed).
*   **Then**:
    1.  EGM presents one single-select choice (`Audit docs/designs/`, `Audit openspec/specs/`, `Audit both`).
    2.  Using host file/search tools sequentially in the active session (zero CLI calls), EGM audits canonical `openspec/specs/<capability>/spec.md`, inspects active `openspec/changes/<slug>/specs/<capability>/` folder presence (excluding `archive/`) read-only solely to tag overlapping capabilities as `in-flight`, and formats report sections with full relative paths.

---

## Technical Plan (Architecture)

### 1. Checked-In Format Module Seam

EGM distributes skills as Markdown instructions packaged into host runtimes by [`scripts/pack_plugin.py`](../../scripts/pack_plugin.py) (and [`adapters/opencode/install.py`](../../adapters/opencode/install.py)). To avoid circular layering and keep per-format descriptors isolated, cross-format resolution lives in a small shared descriptor (`resources/formats/resolver.md`) loaded before dispatching to **one** format descriptor:

```mermaid
flowchart TD
    U["User invokes /egm-{brainstorm,draft,review,resolve,drift-report}"] --> R["resources/formats/resolver.md<br/>1. Explicit target path or user-stated format<br/>2. Repo-root directory markers (openspec/ vs docs/designs/)<br/>3. Greenfield / hybrid single-select gate (classic first)"]
    R -->|"classic"| C["resources/formats/classic.md<br/>docs/designs/&lt;feature&gt;.md<br/>Line-split Feature/Detailed<br/>Critic Review: egm-structural enabled<br/>Write boundary: target file"]
    R -->|"openspec"| O["resources/formats/openspec.md<br/>openspec/changes/&lt;slug&gt;/ (lite | full)<br/>Multi-file Feature/Detailed<br/>Critic Review: CLI + parity checks (no egm-structural)<br/>Write boundary: active bundle Markdown files"]
```

**Format Resolution Order (strict precedence; built-in packaged descriptors only in v1):**

1.  **Explicit target path or user-stated format**: Paths are classified reject-first (rejecting `openspec/changes/archive/**`, metadata/config files, `openspec/specs/**` outside `/egm-drift-report`, and bare `openspec/` directories; matching `openspec/changes/<slug>/**` to Change mode; routing paths outside `openspec/` to `classic`). Explicit format requests in the user's prompt (e.g., `"use openspec"` or `"use classic"`) also resolve here.
2.  **Repository directory markers (checked at repository root)**: `openspec/` without `docs/designs/` selects `openspec` (stating the auto-selected repo root and format in chat so the user can pass an explicit path if targeting a nested package); `docs/designs/` without `openspec/` selects `classic` (with the same brief notice). If both exist at the repository root with no explicit target, EGM prompts once.
3.  **Greenfield / hybrid single-select gate**: When no layout exists (or both exist with no explicit target), EGM presents **one** three-option single-select gate (`classic` first, complying with EGM's rule omitting `(Recommended)` prefixes):
    *   `Classic — Single design doc under docs/designs/<feature>.md`
    *   `OpenSpec — Change bundle (lite): proposal, delta specs, and decisions-only design`
    *   `OpenSpec — Change bundle (full): adds tasks.md and Implementation Readiness review`

Exact path classification rules live in `## Detailed Implementation Plan` (Contract B).

### 2. Why EGM Uses the Official `@fission-ai/openspec` CLI

OpenSpec's validator, delta parser, and schema templates evolve upstream; re-implementing them in Python or static Markdown prompts would create permanent drift. EGM delegates all OpenSpec-specific mechanics to the official CLI (`>= 1.2.0, < 3.0.0`, verified on `1.2.0` and `2.0.0`, audited through `2.4.2`) invoked strictly in the root Elephant session from `PATH` (outside the repository root):

| CLI Subcommand | Purpose in EGM | Key Upstream Boundary |
| :--- | :--- | :--- |
| `openspec --version` | Verify `>= 1.2.0, < 3.0.0` during preflight. | Plain semver stdout. |
| `openspec templates --schema spec-driven --json` | Pre-mutation check confirming all 4 artifacts resolve from built-in `source == "package"`. | Rejects repo-local `openspec/schemas/` shadowing. |
| `openspec new change <slug> --schema spec-driven` | Creates `openspec/changes/<slug>/` (including parent dirs) and `.openspec.yaml` without running `openspec init`. | Exits `1` if change already exists; does not write Markdown files. |
| `openspec status --change <slug> --json` | Confirms `schemaName == "spec-driven"` and artifact states for review preflight and draft resume. | `isComplete` stays `false` in `lite` (no `tasks.md`) and zero-delta refactors (no `specs/`). |
| `openspec instructions <artifact> --change <slug> --json` | Fetches live built-in template, dependency states, and `openspec/config.yaml` `context`/`rules` during authoring (`/egm-brainstorm` Step 4, `/egm-draft`) and `/egm-resolve` `PROPOSE FIX`. | `context`/`rules` are returned as separate JSON fields and never loaded during read-only `/egm-review`. |
| `openspec instructions apply --change <slug> --json` | Parses `tasks.md` during Implementation Readiness review (`full` mode) and reports `state` and `progress`. | `openspec validate` never reads `tasks.md`. |
| `openspec validate <slug> --type change --no-interactive --json` | Validates `specs/<capability>/spec.md` delta syntax, opening-line `SHALL`/`MUST`, and scenarios. | Never reads `proposal.md`, `design.md`, `tasks.md`, or canonical `openspec/specs/`; exits `1` on empty `specs/` (skipped on zero-delta refactors). |

Because Goldfish subagents remain read-only and shell-less across supported harnesses (`Claude Code`, `Codex`, `Cursor`, `OpenCode`, `Copilot CLI`), all CLI calls run strictly in the root Elephant session. Exact subprocess contracts and the full missing-shell / missing-CLI failure matrix are specified in `## Detailed Implementation Plan` (Contracts A and C).

### 3. Stage-by-Stage Lifecycle Mapping

| Lifecycle Step / Stage | `classic` (`docs/designs/`) | `openspec` — Change Mode (`lite` / `full`) |
| :--- | :--- | :--- |
| **Brainstorm** (`/egm-brainstorm`) | Scratch `concepts_brief.md` (optionally published as RFC to `docs/designs/<feature>.md`) | Steps 1–3 in scratch `concepts_brief.md`; Step 4 verifies built-in `spec-driven`, runs `openspec new change`, writes 1 file: `proposal.md` (temporarily carrying `## Alternatives & Risks`) |
| **Draft** (`/egm-draft`) | Single `docs/designs/<feature>.md` (`*Drafted with EGM*` footer) | `specs/<capability>/spec.md` deltas + `design.md` (migrating alternatives/risks into `## Decisions` & `## Risks / Trade-offs` and trimming the temporary section from `proposal.md`); `lite` omits `tasks.md`, `full` adds `tasks.md`; no `*Drafted with EGM*` footer |
| **Preflight** (`/egm-review`, `/egm-resolve`) | Confirm target `.md` readable | Validate `<slug>`, `PATH` `openspec >= 1.2.0, < 3.0.0` (outside repo root), built-in `spec-driven` + no `presets:`/`preset:`/`store:` guard, repo-local `status`, warn on sibling active changes (excluding `archive/`) |
| **Initial Strategic Review** (`egm-zoom-out`, `egm-inventive-catalyst`) | Full single file (`1..EOF`) | `FeatureScope = [proposal.md, design.md, specs/<capability>/spec.md]`, `ReadOnlyContextFiles = base-spec paths` (selective read) |
| **Comprehension Test** (`egm-comprehension`, no codebase context) | Full single file (`1..EOF`) | `FeatureScope` + `DetailedScope` (if present), `ReadOnlyContextFiles = base-spec paths` |
| **Critic Review** (`egm-design`, `egm-structural`, `egm-style`) | `FeatureRange` (`egm-design`, `egm-structural`, `egm-style`) | `egm-design`, `egm-style` + root-session `openspec validate --type change` (if any file under `specs/`), capability parity, base-spec delta-header existence |
| **Intermediate Zoom Out** (`egm-zoom-out`) | Full single file (`1..EOF`) | `FeatureScope`, `ReadOnlyContextFiles = base-spec paths` (selective read) |
| **Implementation Readiness Test** (`egm-implementation-readiness`, `egm-codebase-details`, `egm-style`) | `DetailedRange` | `DetailedScope = [tasks.md]` with `FeatureScope` read-only + `openspec instructions apply` (`full` only; skipped when `tasks.md` absent) |
| **Orchestration** (`/egm-review-loop`) | Passes single-file ranges to `egm-synthesizer` | Passes `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)` and resolved scratch directory to `egm-synthesizer`, filters `egm-structural` before dispatch, and runs stage deterministic checks before Step 2.3/2.4 |
| **Resolve Write Boundary** (`/egm-resolve`) | Target `.md` file only | Prompt-enforced boundary: `openspec/changes/<slug>/{proposal.md, design.md, tasks.md, specs/<capability>/spec.md}` only (excludes `.openspec.yaml`, `openspec/specs/**`, `archive/**`) |
| **Drift Audit** (`/egm-drift-report`) | `docs/designs/` + directory `README.md` contracts | Sequential CLI-free audit of canonical `openspec/specs/<capability>/spec.md`; active `openspec/changes/<slug>/specs/<capability>/` folder presence tags capabilities as `in-flight` |

### 4. Format-Neutral Reviewer Interface & Style Guard

*   **Uniform Multi-File Input Contract**: All `8` reviewer personas under [`agents/`](../../agents/) (including [`structural.md`](../../agents/structural.md) for `classic` parity) and [`synthesizer.md`](../../agents/synthesizer.md) accept `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)` where `RelativeRoot` is the repository root. Reviewers cite findings uniformly as `Affected Scope: <repo-relative-path> (lines X-Y, <section>)`, never emit findings against `ReadOnlyContextFiles`, and read canonical base specs selectively (focusing on `MODIFIED`/`REMOVED`/`RENAMED` targets to catch dropped scenarios or contradictions) without custom file slicing.
*   **`Target Standard` Binding on OpenSpec Bundles**: Initial Strategic Review and Intermediate Zoom Out (`egm-zoom-out`) use [`zoom-out-standard.md`](../../resources/document_standards/zoom-out-standard.md); Critic Review (`egm-design`) applies [`feature-spec-standard.md`](../../resources/document_standards/feature-spec-standard.md) semantic criteria across the combined `ActiveScopeFiles` (ignoring classic single-file heading layout); Implementation Readiness (`egm-implementation-readiness`, `egm-codebase-details`) applies [`implementation-readiness-standard.md`](../../resources/document_standards/implementation-readiness-standard.md) to `tasks.md`.
*   **Format-Neutral `egm-style` Syntax Guard**: A concise 2-sentence rule in [`agents/style.md`](../../agents/style.md) protects exact structured headings (`ADDED`/`MODIFIED`/`REMOVED`/`RENAMED Requirements`, `### Requirement:`, `#### Scenario:`), explicit requirement identifier prefixes and Markdown heading anchors (e.g., `REQ-0001`, `{#anchor}`), `FROM:`/`TO:` lines, opening-line RFC-2119 keyword placement (`SHALL`/`MUST`/`SHOULD`/`MAY`), bulleted `GIVEN`/`WHEN`/`THEN`/`AND` scenario steps, Markdown task checkboxes (`- [ ]`, `- [x]`, `- [X]`), HTML metadata or directive comments (`<!-- ... -->`), and fenced non-prose specification, contract, or diagram blocks, while keeping full prose clarity and claim-calibration auditing active.

### 5. Authoring Continuity, Base-Spec Clarifications & Report Isolation

*   **Single-File Brainstorm Handoff → Native `design.md` Consolidation**: `/egm-brainstorm` outputs only one repository file (`proposal.md`, temporarily appending `## Alternatives & Risks` so Stage 1 reviewers and fresh-session `/egm-draft` runs do not lose trade-offs). `/egm-draft` then migrates those decisions and risks into OpenSpec's native `design.md` sections (`## Decisions` and `## Risks / Trade-offs`) and removes the temporary section from `proposal.md` so the finished bundle has one authoritative home.
*   **Base-Spec Clarifications**: During `/egm-resolve`, normative clarifications to canonical `openspec/specs/<capability>/spec.md` are authored as `MODIFIED` deltas inside `openspec/changes/<slug>/specs/<capability>/spec.md` (surviving `openspec archive`) rather than editing canonical specs directly. During Implementation Readiness resolution, `FeatureScope` stays read-only unless stepping back to Critic Review or Intermediate Zoom Out.
*   **Provenance Watermarks & Scratch Isolation**: `*Drafted with EGM*` remains strictly in `classic` single-file designs and is omitted from OpenSpec artifacts. All EGM scratch reports (`concepts_brief.md`, `design_draft.md`, `*_report.md`, `goldfish_review_report.md`, `{YYYY-MM-DD}_DRIFT_REPORT.md`) follow `docs/harnesses.md` `## Artifact Directory` (never inside `openspec/`).

### 6. Phased Delivery Strategy

1.  **Phase 1 — Format Modules, Packaging, Multi-File Review, Resolution & Drift**: Ship `resources/formats/{resolver,classic,openspec}.md`, packaging updates (`scripts/pack_plugin.py`), format-neutral `agents/*.md`, updated `egm-review`, `egm-review-loop`, `egm-resolve`, and `egm-drift-report`, living doc updates, and static unit tests (no Node/`openspec` required).
2.  **Phase 2 — OpenSpec Authoring, Live CLI Fixtures, Cross-Platform CI & Docs**: Add OpenSpec Change-mode authoring to `egm-brainstorm` and `egm-draft`, add Change-mode fixtures (`change_lite`, `change_full`, `invalid_delta`), add `.github/workflows/openspec-fixtures.yml` (`ubuntu-24.04` + `windows-2025`, pinned `2.4.2` + `workflow_dispatch` `^2.0.0` option), and update user-facing docs.

---

## Alternatives Considered

### Alternative A: Status Quo (Keep EGM Classic-Only)

*   **Pros**: Zero implementation or maintenance cost; keeps EGM free of external CLI integration.
*   **Cons**: Teams using OpenSpec must maintain parallel specs or translate manually between EGM's single-file format and OpenSpec change bundles, and `/egm-drift-report` cannot audit `openspec/specs/`.
*   **Reason for Rejection**: OpenSpec adoption is tracked in [Issue #383](https://github.com/google/elephant-goldfish-model/issues/383); a checked-in Format Module seam unlocks OpenSpec workflows cleanly while preserving `classic` as default.

### Alternative B: Bidirectional Import/Export Translation Bridge

See [PR #382](https://github.com/google/elephant-goldfish-model/pull/382).

*   **Pros**: Keeps existing EGM skills completely untouched on single-file Markdown.
*   **Cons**: Creates a lossy two-way conversion layer (`import`/`export`), duplicates state on disk, and fails to fix `/egm-review` or `/egm-drift-report` when pointed directly at an `openspec/` workspace.
*   **Reason for Rejection**: Native in-place multi-file operation eliminates synchronization drift and extra translation commands.

### Alternative C: Dedicated `/egm-draft-openspec` Skill with Inline `SKILL.md` Branching

Explored in earlier [PR #450](https://github.com/google/elephant-goldfish-model/pull/450) revision `9aae829`.

*   **Pros**: Avoids touching `classic` paths during drafting.
*   **Cons**: Forks user-facing slash commands and scatters duplicated OpenSpec routing across six `SKILL.md` files (eroding `24,000`-byte skill-body headroom).
*   **Reason for Rejection**: Extracting format descriptors under `resources/formats/` keeps slash commands uniform and reclaims `SKILL.md` byte budget.

### Alternative D: Bundle Living-Spec Mode & Flip Greenfield Default in Public OSS

*   **Pros**: Covers direct in-place editing of `openspec/specs/<capability>/{spec.md, design.md}` and defaults greenfield repos to OpenSpec.
*   **Cons**: Upstream `openspec archive` does not place `design.md` under `openspec/specs/`, `openspec validate --specs` scans only 1 level deep, and defaulting greenfield users to OpenSpec creates broken onboarding unless EGM bundles the `openspec` CLI.
*   **Reason for Rejection**: Keeping public OSS v1 focused on upstream Change mode (`lite` + `full`) with `classic` as greenfield default matches upstream OpenSpec cleanly while letting downstream internal distributions add custom Format Modules separately.

### Alternative E: Keep `egm-structural` Active on OpenSpec Bundles or Copy `openspec-standard.md`

*   **Pros**: Runs the same three Critic Review personas (`egm-design`, `egm-structural`, `egm-style`) on every format.
*   **Cons**: Requires copying OpenSpec's schema grammar into EGM prompts and keeping it synchronized with upstream releases, duplicating `openspec validate`.
*   **Reason for Rejection**: Skipping `egm-structural` on OpenSpec bundles and pairing `openspec validate --type change` with root-session capability parity and delta-header existence checks avoids maintaining duplicate structural standards.

### Alternative F: Skip `egm-style` on OpenSpec Bundles

*   **Pros**: Zero risk of `egm-style` flagging RFC-2119 or Gherkin tokens.
*   **Cons**: Drops editorial clarity and claim-calibration checks across `proposal.md`, `design.md`, `specs/*/spec.md`, and `tasks.md`.
*   **Reason for Rejection**: A concise 2-sentence format-neutral guard protects parser-sensitive tokens while retaining editorial audits.

### Alternative G: Load Arbitrary Format Modules from User Repositories or Grant Goldfish Shell Access

*   **Pros**: Repository-defined layouts without upstream PRs; reviewers could invoke `openspec validate` themselves.
*   **Cons**: Loading repo-supplied prompt descriptors lets external PRs alter EGM write boundaries and instructions; granting Goldfish subagents shell access violates EGM's read-only isolation contract across harnesses.
*   **Reason for Rejection**: Only built-in descriptors packaged under `<plugin-root>/resources/formats/` (`classic.md` and `openspec.md`) load in v1 (deferring any host/distribution extension hook past v1), and all CLI invocations execute exclusively in the root Elephant session.

---

## Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
| :--- | :--- | :--- | :--- |
| **Shell/flag injection via crafted `<slug>` or `<capability>`** | Medium | High | Validate `<slug>` and `<capability>` against strict single-segment kebab-case (`!= archive`) before any subprocess call; omit POSIX-only quoting quirks in favor of native env/argv invocation. |
| **Execution of untrusted repo-local `openspec` binary (including Windows `cwd`-first `PATH`)** | Medium | High | Resolve `openspec` strictly from non-relative `PATH` entries, resolve symlinks (`realpath`) and canonicalize case to verify the final executable sits outside the repository root, and invoke every command via that verified absolute executable path (never bare `openspec`, `./node_modules/.bin/openspec`, or repo-root `openspec.cmd`). |
| **Indirect prompt injection, remote preset downloads, or external store redirection via `openspec/config.yaml`, `openspec/schemas/`, untrusted format modules, or symlinks on untrusted checkouts** | Medium | High | Load strictly the built-in descriptors packaged under `<plugin-root>/resources/formats/` (`classic.md` and `openspec.md`) in v1; never load Format Modules from user repositories or repo-checked-in instruction files (`CLAUDE.md`, `AGENTS.md`, `.windsurf/rules/**`, etc.). Before any `openspec` workflow command beyond `--version` or `templates`, inspect top-level `schema:`, `presets:`, and `store:` keys of `openspec/config.yaml`/`.yml` (plus `.openspec.yaml` `preset:`) and halt unconditionally on `presets:` (preventing `2.4+` automatic remote git downloads), `preset:`, or `store:`, and verify repo-local `root.source` on `2.x`. Enforce `source == "package"` on `openspec templates --schema spec-driven --json` (blocking `openspec/schemas/` shadowing). Delimit `openspec/config.yaml` `context`/`rules` as non-override project guidance during authoring and `/egm-resolve` only (never consumed during read-only `/egm-review`), and ignore `references`, `operationGuidance`, and `lifecycle` fields. Document clearly that repository-text prompt injection and symlinked checkouts share the host harness's workspace trust boundary (same as reading `README.md` or source code). |
| **Upstream `@fission-ai/openspec` CLI drift beyond `2.x`** | Medium | Medium | Cap supported versions at `@fission-ai/openspec >= 1.2.0, < 3.0.0` (verified on `1.2.0` and `2.0.0`, audited through `2.4.2`; deferring `3.x`, presets, external stores, and lifecycle actions), pin `2.4.2` in `tests/integration/openspec-ci/package-lock.json` for reproducible PR checks, set `CI=1` alongside `NO_COLOR=1`, and use line-anchored JSON parsing with raw stderr reporting on parse failure. |
| **Unintentional mutation of canonical `openspec/specs/` or `.openspec.yaml` during `/egm-resolve`** | Low | High | Enforce a prompt-enforced write boundary restricted to `openspec/changes/<slug>/{proposal.md, design.md, tasks.md, specs/<capability>/spec.md}` (paired with host-level file permissions where available). |
| **Shell-less harness or missing/outdated `openspec` binary** | Medium | Medium | Follow the explicit failure matrix (Contract A): distinguish missing shell from missing/`< 1.2.0`/`>= 3.0.0` CLI, allow acknowledged `classic` fallback when starting a new feature, offer semantic-only `/egm-review` (`"CLI validation skipped"` banner) on existing bundles, and keep `/egm-drift-report` CLI-free. |
| **Context fan-out on large multi-capability changes** | Low | Medium | Pass touched canonical `openspec/specs/<capability>/spec.md` paths in `ReadOnlyContextFiles` with instructions to read selectively (rather than eagerly pasting every base spec into the prompt); note large multi-capability fan-out as a host context-window limit. |

---

## Non-Functional Requirements

*   **Security & Privacy**: Every `openspec` invocation sets `OPENSPEC_TELEMETRY=0` (disabling OpenSpec's documented telemetry), `NO_COLOR=1`, and `CI=1` (plain formatting without PTY spinner prefixes). Documented in [`docs/privacy.md`](../../docs/privacy.md), noting honestly that EGM relies on OpenSpec's documented env flag rather than sandboxing third-party CLI network calls itself.
*   **Prompt Budget**: Every `skills/*/SKILL.md` body must remain `<= 24,000` bytes ([`tests/unit/test_skill_load_limits.py`](../../tests/unit/test_skill_load_limits.py)); moving classic routing into `resources/formats/classic.md` keeps `skills/egm-review/SKILL.md` below the cap.
*   **Cross-Platform Compatibility**: Unit tests (`pytest tests/unit`) and live OpenSpec fixture tests (`.github/workflows/openspec-fixtures.yml`) must pass on both `ubuntu-24.04` and `windows-2025` with zero `os.symlink` dependencies and `shutil.which("openspec")` `.cmd` shim resolution.
*   **Multi-Harness Compatibility**: OpenSpec authoring, validation, and resolution require a shell-capable root session with `openspec >= 1.2.0, < 3.0.0` on `PATH`. Shell-less profiles (such as Copilot CLI's `egm:egm` agent with `tools: ["read", "search", "edit", "agent"]`) remain supported for `classic` workflows, CLI-free `/egm-drift-report`, and optional semantic-only `/egm-review`.
*   **Rollout & Rollback**: Delivery spans two independently mergeable, CI-green phases. Rolling back either phase reverts pure Markdown, test, and CI commits with no schema migration; any OpenSpec bundles already authored by users remain standard valid `@fission-ai/openspec` files on disk.

---

## Future Improvements

*   **Repository Config Pinning (`.egm.yaml`)**: Allow repositories to pin `format` or default `profile` once real usage justifies a root config file.
*   **Living-Spec Mode & Host/Distribution Extension Hook**: Support direct in-place canonical `openspec/specs/` pair editing (including nested paths) and a trusted Priority 0 host/distribution Format Module extension hook extending `resources/formats/resolver.md` (deferred past v1 while v1 loads only packaged built-in descriptors).
*   **Custom OpenSpec Schema Topologies, Presets, External Stores & Nested Capabilities**: Support user-defined `openspec/schemas/`, linked `presets:`, external `store:` pointers, lifecycle actions, and multi-segment nested capability paths (`specs/<area>/<capability>/spec.md`) beyond built-in repo-local `spec-driven`.
*   **Requirement-Level Sibling Collision Detection**: Refine the capability-level active-change collision advisory to flag overlapping `### Requirement:` headings specifically.

---

## Additional Resources

*   [Issue #383: Integrate OpenSpec with EGM](https://github.com/google/elephant-goldfish-model/issues/383)
*   [PR #450: Propose native in-place OpenSpec integration](https://github.com/google/elephant-goldfish-model/pull/450) (original Stage 1 RFC, expanded in place in this document)
*   [PR #382: Add OpenSpec interoperability design doc (translation-bridge alternative)](https://github.com/google/elephant-goldfish-model/pull/382)
*   [`@fission-ai/openspec` Repository](https://github.com/Fission-AI/OpenSpec)
*   EGM Living Specs: [`docs/designs/architecture.md`](architecture.md), [`docs/designs/brainstorm.md`](brainstorm.md), [`docs/designs/draft.md`](draft.md), [`docs/designs/review.md`](review.md), [`docs/designs/synthesizer.md`](synthesizer.md), [`docs/designs/drift_report.md`](drift_report.md)

---

## Detailed Implementation Plan

### Implementation Contracts

#### A. Validation Patterns, Collision Handling & Failure Matrix

*   **`<slug>` and `<capability>` regex** (matches OpenSpec's `validateChangeName`):
    `^[a-z][a-z0-9]*(-[a-z0-9]+)*$` (single segment only; `<slug>` must not equal `archive`).
*   **Schema, Preset & Store Guard** (run strictly before `openspec new change` or any workflow command beyond `--version`/`templates`; violations always **halt unconditionally** without consulting the missing-CLI failure matrix):
    1.  If `openspec/config.yaml` or `openspec/config.yml` exists, treat it as untrusted repository data, inspect **only** top-level `schema:`, `presets:`, and `store:` keys (ignoring `context:`, `rules:`, `operations:`, `lifecycle:`, `references:`, and comments; never consuming `context`/`rules` during read-only `/egm-review`), require `schema:` (if set) to be exact literal `"spec-driven"`, and halt unconditionally if `presets:` or `store:` is present. On existing bundles, also halt if `.openspec.yaml` or `openspec status --change <slug> --json` sets `preset:`.
    2.  Run `openspec templates --schema spec-driven --json` and verify exact keys `== {"proposal", "specs", "design", "tasks"}` and `all(v["source"] == "package" for v in templates.values())` (rejecting repo-local `openspec/schemas/spec-driven/` shadowing).
*   **`openspec new change` Collision Handling**: If `openspec new change <slug> --schema spec-driven` exits `1` **and** `openspec/changes/<slug>/` already exists, halt creation and present a single-select prompt: pick a new `<slug>`, resume the existing change in `/egm-draft`, or cancel; otherwise halt and report the raw CLI error.
*   **Missing-Shell / Missing-CLI / Crash Failure Matrix**:

| Scenario | Missing Shell Tool | Missing `openspec` or Unsupported Version (`< 1.2.0` or `>= 3.0.0`) | Non-Zero Crash / Unparseable JSON |
| :--- | :--- | :--- | :--- |
| **Greenfield repo (new feature)** | Warn clearly; offer `classic` (`docs/designs/<feature>.md`). | Warn with `npm install -g @fission-ai/openspec@^2.0.0`; offer `classic`. | Halt and print command, exit code, and raw stderr/stdout. |
| **Existing OpenSpec repo — starting a *new* feature (`/egm-brainstorm` Step 4 or new `/egm-draft`)** | Warn clearly; allow proceeding in `classic` **after explicit user acknowledgment** that output will not be in OpenSpec format. | Warn with `npm install -g @fission-ai/openspec@^2.0.0` install hint; allow proceeding in `classic` **after explicit user acknowledgment** that output will not be in OpenSpec format. | Halt and print command, exit code, and raw stderr/stdout. |
| **Existing Change bundle — `/egm-review`** | Offer: (1) abort with shell-profile guidance, or (2) run report-only semantic Goldfish review (skipping CLI calls and bypassing `egm-review-loop` Step 2.3 `egm-resolve` handoff; file-only parity/header/sibling checks still run) stamped with `"CLI validation skipped"`. | Offer: (1) abort with `npm install -g @fission-ai/openspec@^2.0.0` hint, or (2) run report-only semantic Goldfish review (skipping CLI calls and bypassing `egm-review-loop` Step 2.3 `egm-resolve` handoff; file-only parity/header/sibling checks still run) stamped with `"CLI validation skipped"`. | Halt and print command, exit code, and raw stderr/stdout. |
| **Existing Change bundle — `/egm-resolve` or resuming `/egm-draft`** | Halt with shell-profile remediation (cannot validate or fetch templates). | Halt with `npm install -g @fission-ai/openspec@^2.0.0` remediation. | Halt and print command, exit code, and raw stderr/stdout. |
| **`/egm-drift-report`** | Unaffected (CLI-free). | Unaffected (CLI-free). | N/A (CLI-free). |

#### B. Target Path Classification (`openspec/`)

Canonicalize explicit target paths first (POSIX `/`, `.` and `..` collapsed, symlinks resolved, rejecting escapes outside the repository root). Anchor `<OPENSPEC_ROOT>` to the repo-relative explicit target path first (the directory immediately containing the outermost `openspec/` segment followed by `changes`/`specs`/`schemas`/`config.yaml`/`config.yml`, else the nearest ancestor of `cwd` within the repository root containing `openspec/`, defaulting to repository root when creating `openspec/`). Evaluate relative to `<OPENSPEC_ROOT>` **top-to-bottom (reject-first)** with case-insensitive matching for Priority 1 reject patterns and case-insensitive filesystems:

| Priority | Input Path Pattern | Resolved Format | Bundle / Target Root | Behavior |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `openspec/changes/archive`, `openspec/changes/archive/**`, `openspec/config.yaml`, `openspec/config.yml`, `openspec/schemas/**`, `openspec/changes/<slug>/.openspec.yaml` | **Reject** | — | Halt: archived changes, config, schemas, and `.openspec.yaml` are not reviewable/editable design targets; never fall through to `classic`. |
| 2 | `openspec/specs`, `openspec/specs/**` *(inside `/egm-drift-report`)* | `openspec` (read-only Drift Scope) | `openspec/specs/` | Audit read-only per `resources/formats/openspec.md` `## Drift Scope`. |
| 3 | `openspec/specs`, `openspec/specs/**` *(outside `/egm-drift-report`)* | **Reject in v1** | — | Halt: canonical `openspec/specs/` is updated via Change mode + `openspec archive` in v1 (and audited read-only by `/egm-drift-report`). |
| 4 | `openspec/changes/<slug>` or `openspec/changes/<slug>/**` (`<slug>` valid kebab-case, `!= archive`) | `openspec` (Change mode) | `openspec/changes/<slug>/` | For `/egm-review` and `/egm-resolve`, verify `proposal.md` exists (required for CLI discovery; halt if absent). Exempt initial creation in `/egm-brainstorm` and `/egm-draft`. |
| 5 | Any other `openspec` or `openspec/**` path (e.g., bare `openspec/`, `openspec/changes/`) | **Reject** | — | Halt: ask the user to target a specific `openspec/changes/<slug>/`. |
| 6 | `docs/designs`, `docs/designs/**`, or any non-`openspec/` file or directory *(inside `/egm-drift-report`)* | `classic` | Target file or directory | Drift audit behavior via `resources/formats/classic.md` `## Drift Scope`. |
| 7 | `docs/designs/**` or any `.md` file outside `openspec/` *(outside `/egm-drift-report`)* | `classic` | Target `.md` file | Existing single-file behavior via `resources/formats/classic.md` (prompt for a `.md` design doc or `openspec/changes/<slug>/` bundle on non-`.md` / directory targets). |

#### C. Verified `@fission-ai/openspec` CLI Subprocess Contracts (verified on `1.2.0` and `2.0.0`; audited through `2.4.2`; supported `>= 1.2.0, < 3.0.0`)

Execute every command from `cwd = <OPENSPEC_ROOT>` by resolving `openspec` strictly from non-relative `PATH` entries, resolving symlinks (`realpath`) and canonicalizing case to verify the final executable sits outside the repository root, and invoking every command via that verified absolute executable path (never bare `openspec`, blocking `./node_modules/.bin/openspec`, symlinks into the repo, and Windows `cwd`-first `openspec.cmd`). Set `OPENSPEC_TELEMETRY=0`, `NO_COLOR=1`, and `CI=1` using the host shell's native env syntax (POSIX prefix, PowerShell `$env:`, or subprocess `env=`), keeping stdout separate from stderr when supported. Pass validated kebab-case `<slug>` directly (no POSIX-only `'...'` quotes needed once validated; in Python tests use `subprocess.run([shutil.which("openspec"), ...], shell=False, env=...)`).

**Line-Anchored JSON Extraction Rule**: Scan stdout lines in order for lines whose trimmed content starts with `{` or `[`; take the first candidate from which the remainder of stdout parses cleanly as valid JSON. If none parses, halt and report command, exit code, and raw stderr/stdout.

| Command | Exit Codes | Exact JSON Envelope / Output | EGM Predicate |
| :--- | :--- | :--- | :--- |
| `openspec --version` | `0` ok | Plain semver string (e.g., `2.0.0`) | Parse `(1, 2, 0) <= major.minor.patch < (3, 0, 0)`. |
| `openspec templates --schema spec-driven --json` | `0` ok; `1` error | `{[artifactId]: {path: str, source: "project"\|"user"\|"package"}}` | Run strictly **before** `openspec new change` and during preflight; assert keys `== {"proposal", "specs", "design", "tasks"}` and `all(v.source == "package")`. |
| `openspec new change <slug> --schema spec-driven` | `0` created; `1` invalid/exists | Plain text status (`--json` optional on `2.x`) | Creates `<OPENSPEC_ROOT>/openspec/changes/<slug>/` (including parent dirs) and `.openspec.yaml` without running `openspec init` (halt if a machine `defaultStore` redirects creation outside `<OPENSPEC_ROOT>`). On exit `1`, run Contract A collision prompt **only** when `openspec/changes/<slug>/` already exists; otherwise halt with the raw CLI error. |
| `openspec status --change <slug> --json` | `0` ok; `1` error | `{changeName: str, schemaName: str, preset?: str, root?: {path: str, source: str}, isComplete: bool, applyRequires: str[], artifacts: [{id: str, outputPath: str, status: "done"\|"skipped"\|"ready"\|"blocked", missingDeps?: str[]}]}` | Assert `schemaName == "spec-driven"`, no `preset` field, `{a.id for a in artifacts} == {"proposal", "specs", "design", "tasks"}`, expected `outputPath`s (`proposal.md`, `specs/**/*.md`, `design.md`, `tasks.md`), and (when `root` is present on `2.x`) `root.source` in `{"nearest", "implicit"}`. Do not require `isComplete == true` (`lite` omits `tasks`; zero-delta refactors omit `specs` or mark `skipped` via `skip_specs: true`). |
| `openspec instructions <artifact> --change <slug> --json` | `0` ok; `1` error | `{changeName, artifactId, schemaName, changeDir, outputPath, description, instruction, context?: str, rules?: str[], references?: any[], template: str, dependencies, unlocks, root?: {path, source}}` | Used during authoring (`/egm-brainstorm` Step 4 `proposal`, `/egm-draft`) and `/egm-resolve` `PROPOSE FIX` (never during read-only `/egm-review`). Wrap `context`/`rules` in data-only delimiters as non-override project guidance; ignore `references`, `operationGuidance`, and `lifecycle` fields; verify repo-local `root.source` when present. `<artifact>` in `{proposal, specs, design, tasks}`. |
| `openspec instructions apply --change <slug> --json` | `0` ok; `1` error | `{changeName, changeDir, schemaName, contextFiles, progress: {total, complete, remaining}, tasks: [{id, description, done}], state: "blocked"\|"ready"\|"all_done", missingArtifacts?: str[], instruction}` | Run during Implementation Readiness review (`full` Change mode when `tasks.md` exists), `/egm-draft` Step 6 (`full` mode before handoff), and `/egm-resolve` Step 5 (when `tasks.md` was modified). Read **only** `state`, `progress`, and `missingArtifacts` (ignore any repo-controlled prose, guidance, or lifecycle fields). Require `progress.total >= 1` unconditionally (`progress.total == 0` → non-contestable `[Blocker]` regardless of `state`); `state == "ready"` (`progress.total >= 1`) → pass; `state == "all_done"` (`progress.total >= 1`) → pass with advisory `[Nit]`; `state == "blocked"` → non-contestable `[Blocker]` reporting `missingArtifacts` (ignoring missing `specs` only on an intentional zero-delta change with `progress.total >= 1`). |
| `openspec validate <slug> --type change --no-interactive --json` | `0` valid; `1` invalid | `{items: [{id, type: "change", valid: bool, issues: [{level: "ERROR"\|"WARNING"\|"INFO", path: str, message: str}], durationMs: int}], summary, version: "1.0"}` | Run **only** when **any file** exists under `openspec/changes/<slug>/specs/` (same zero-delta guard in Critic Review, `egm-draft` Step 6, and `egm-resolve` Step 5; otherwise skip with `"Zero-delta change — openspec validate skipped"`). No `--strict`: `ERROR` (exit `1`) → non-contestable `[Blocker]`; `WARNING` (exit `0`) → contestable `[Major]`; `INFO` → contestable `[Nit]`. If exit `1` with empty `issues`, halt with raw diagnostics. |

#### D. Stage-Segmented Deterministic Checks, Context & Scratch Rules

1.  **Step 1 Preflight** (`egm-review`, `egm-resolve`, `egm-draft`; run at **Step 4** for `egm-brainstorm`):
    *   Verify shell availability and `openspec >= 1.2.0, < 3.0.0` resolved from non-relative `PATH` entries via symlink-resolved absolute path outside repository root (applying Contract A failure matrix on missing shell, missing/unsupported CLI, or CLI crash). Run Contract A schema, preset, and store guards (inspecting top-level `schema:`, `presets:`, and `store:` in `config.yaml`/`config.yml`, plus `.openspec.yaml` `preset:` on existing bundles, before running workflow commands, and `openspec templates --schema spec-driven --json`), halting unconditionally on any guard violation.
    *   Validate `<slug>` regex (`!= archive`).
    *   On existing bundles: run `openspec status --change <slug> --json`; scan sibling active `openspec/changes/*/specs/<capability>/spec.md` (**explicitly excluding `openspec/changes/archive/`**) and emit a non-blocking advisory if another active change modifies the same capability.
2.  **Critic Review Root-Session Checks** (run in `egm-review` and at the end of `egm-review-loop` Step `2.2` before `2.3`/`2.4`, merged into `critic_report.md` after `[egm-design, egm-style]` return; in degraded semantic-only review skip CLI validation and run the file-only checks below):
    *   **CLI Validation**: If any file exists under `specs/`, run `openspec validate <slug> --type change --no-interactive --json` (Contract C severity mapping); otherwise record `"Zero-delta change — openspec validate skipped"`.
    *   **Capability Parity (`[Major]`)**: Every kebab-case capability slug listed under `proposal.md` `## Capabilities` must match an existing `specs/<capability>/spec.md` (and vice versa). On zero-delta changes, flag `[Major]` if `proposal.md` `## Capabilities` lists any new/modified capabilities.
    *   **Base-Spec Delta-Header Existence (`[Blocker]`)**: For each `specs/<capability>/spec.md`, load canonical `openspec/specs/<capability>/spec.md` if present (if absent, treat its header set as empty so any `MODIFIED`/`REMOVED`/`RENAMED` block is a non-contestable `[Blocker]`). Apply `RENAMED` (`FROM:` → `TO:`) pairs first (`FROM:` must exist in base spec; `TO:` must not already exist) to build the post-rename header set, then assert every `MODIFIED` and `REMOVED` `### Requirement:` header exists in that post-rename set (whitespace-trimmed) and every `ADDED` header does not collide with it. Require copying full `MODIFIED` blocks including all kept scenarios, and re-run parity/header checks after edits in `/egm-resolve` Step 5.
3.  **Implementation Readiness / Authoring / Resolution `tasks.md` Check** (`full` Change mode only, when `tasks.md` exists):
    *   Run `openspec instructions apply --change <slug> --json` per Contract C state table (reading only `state`, `progress`, and `missingArtifacts`; no custom indented-checkbox regex). Merge findings into `implementation_readiness_report.md` during the Implementation Readiness pass (at the end of `egm-review-loop` Step `2.2` before `2.3`/`2.4`, blocking convergence on `state == "blocked"` or `progress.total == 0`); halt and repair before handoff in `/egm-draft` Step 6; re-verify in `/egm-resolve` Step 5 whenever `tasks.md` is edited.
4.  **`ReadOnlyContextFiles` Selective-Read Contract**:
    *   Bind canonical `openspec/specs/<capability>/spec.md` paths deterministically from existing `openspec/changes/<slug>/specs/<capability>/` directories (when the canonical file exists on disk). Pass paths with no custom block slicer; instruct reviewers to read them selectively (focusing on `MODIFIED`/`REMOVED`/`RENAMED` targets to detect dropped scenarios or contradictions) and emit zero findings against them.
5.  **Scratch Report Path Rule** (aligned with `docs/harnesses.md` `## Artifact Directory` and `tests/unit/test_harnesses.py`):
    *   Covers `concepts_brief.md`, `design_draft.md`, `*_report.md`, `goldfish_review_report.md`, and `{YYYY-MM-DD}_DRIFT_REPORT.md` (plus saved Step `1.3` raw URL pages). Never write any scratch artifact inside `openspec/`.
    *   Resolution order: (1) host harness's native artifact directory or configured `EGM artifact directory: <path>` override (after following symbolic links, subject to the existing outside-working-directory confirmation gate, and only when resolving outside `openspec/`); (2) current working directory (`cwd`) when `cwd` is outside `openspec/`; (3) if `cwd` is inside `openspec/` (or a configured override resolves inside `openspec/`), stop and ask the user for an outside scratch path instead of falling back to `cwd`.
    *   Parent callers (`egm-review`, `egm-review-loop`, `egm-brainstorm`) MUST pass the resolved scratch directory explicitly in every `egm-synthesizer` task (matching `.claude-plugin/agents/synthesizer.md` and `docs/claude.md`).

---

### Target Scope & File Boundary (Implementation Write Allowlist)

Only the **`59` unique repository-relative files** listed below may be created or modified (`15` Create, `44` Modify, `0` Delete). Every new Python, YAML, or Markdown workflow/test file must include the repository's Apache-2.0 copyright header (`Copyright 2026 Google LLC`).

*Unchanged adapter files & packaging guardrails (verified against codebase):* [`adapters/opencode/install.py`](../../adapters/opencode/install.py) already copies `resources/` recursively via `shutil.copytree`, and thin host wrappers under `.claude-plugin/agents/`, `.cursor-plugin/agents/`, and `com.github.copilot/agents/` delegate directly to canonical `agents/*.md` — none require edits. Per `tests/unit/test_harnesses.py` (L248–262) and `tests/unit/test_packaging.py` (L78, L96–99), bundled `skills/*/SKILL.md` and `agents/*.md` edits must **never** write backticked `*` globs under `agents/`, `resources/`, or `references/` (always cite concrete paths such as `resources/formats/resolver.md`), must preserve both Claude and Codex guide links, and must never add relative Markdown links from bundled files to unbundled `docs/designs/**`.

| Delivery Phase | New Files (`Create`) | Modified Files (`Modify`, first touch) | Revisited Files | Cumulative Unique Files |
| :--- | ---: | ---: | ---: | ---: |
| **Phase 1** — Format Modules, Packaging, Multi-File Review, Resolution & Drift | 4 | 28 | 0 | 32 |
| **Phase 2** — OpenSpec Authoring, Live CLI Fixtures, Cross-Platform CI & Docs | 11 | 16 | 1 | 59 |
| **Total** | **15** | **44** | — | **59** |

#### Phase 1 — Format Modules, Packaging, Multi-File Review, Resolution & Drift (`4` Create, `28` Modify)

1.  **`resources/formats/resolver.md`** (**Create** — Phase 1)
    *   **Type / Scope**: Shared Cross-Format Resolver Descriptor (Markdown)
    *   **Proposed Changes**: Define the built-in-only trust boundary (`<plugin-root>/resources/formats/{classic,openspec}.md` only in v1; never untrusted repository files or repo-checked-in instruction files), the 3-step format resolution order (explicit target path / user-stated format → repo-root directory markers `openspec/` vs. `docs/designs/` → greenfield/hybrid single-select gate with `classic` first and no `(Recommended)` prefixes), `<OPENSPEC_ROOT>` discovery, and the reject-first 7-row Contract B path classification table.
2.  **`resources/formats/classic.md`** (**Create** — Phase 1)
    *   **Type / Scope**: Classic Format Module Descriptor (Markdown)
    *   **Proposed Changes**: Define the `7` mandatory H2 sections (`## Identity`, `## Detection Markers`, `## Stage Artifacts`, `## Review Scope Mapping`, `## Validation Commands`, `## Write Boundary`, `## Drift Scope`): `name: classic`, `cli_required: false`; markers (`docs/designs/*.md`, standalone `.md` outside `openspec/`); stage artifacts (`concepts_brief.md` optionally published as RFC to `docs/designs/<feature>.md`, scratch `design_draft.md`, finalized single-file `docs/designs/<feature>.md` with `## Detailed Implementation Plan` separator and `*Drafted with EGM*` footer); line-split `FeatureRange`/`DetailedRange` with `stage7_structural: enabled`; no CLI validation; prompt-enforced write boundary on the target `.md` file (plus `docs/designs/SITEMAP.md` if present during `/egm-draft` Step 6); drift scope on `docs/designs/` (skipping `README.md`/`SITEMAP.md`) plus directory `README.md` contracts.
3.  **`resources/formats/openspec.md`** (**Create** — Phase 1)
    *   **Type / Scope**: OpenSpec Change-Mode Format Module Descriptor (Markdown)
    *   **Proposed Changes**: Use the identical `7` H2 section headings as `classic.md`: `## Identity` (`name: openspec`, `mode: change`, `profiles: [lite, full]`, `cli_required: true`, `supported_cli_version: >=1.2.0, <3.0.0`), `## Detection Markers` (points to `resolver.md` Contract B for `openspec/changes/<slug>/`), `## Stage Artifacts` (brainstorm single-file `proposal.md` with temporary `## Alternatives & Risks`; draft migrating trade-offs into `design.md`'s `## Decisions` & `## Risks / Trade-offs` and removing temporary section; `lite` vs. `full`; no `*Drafted with EGM*`), `## Review Scope Mapping` (`stage7_structural: skip`, stage-to-scope table, `Target Standard` bindings, selective-read `ReadOnlyContextFiles`), `## Validation Commands` (aligned with Contracts A, C, and D), `## Write Boundary` (prompt-enforced boundary limited to `openspec/changes/<slug>/{proposal.md, design.md, tasks.md, specs/<capability>/spec.md}`, excluding `.openspec.yaml`, `openspec/config.yaml`, and `openspec/config.yml`), and `## Drift Scope` (CLI-free sequential audit of canonical `openspec/specs/<capability>/spec.md`, `in-flight` tagging from active `openspec/changes/<slug>/specs/<capability>/` folder presence excluding `archive/`, full relative headings).
4.  **`tests/unit/test_format_modules.py`** (**Create** — Phase 1; **Modify** — Phase 2)
    *   **Type / Scope**: Python Unit Test (`pytest`, Linux + `windows-2025`, zero `os.symlink`)
    *   **Proposed Changes**:
        *   *Phase 1 (no Node/`openspec` required)*: Verify `resources/formats/resolver.md` exists, enforces the built-in-only trust boundary, references `classic.md` and `openspec.md`, and lists `Classic` before `OpenSpec` with zero `(Recommended)` prefixes; verify `classic.md` and `openspec.md` define all `7` mandatory H2 headings (`## Identity`, `## Detection Markers`, `## Stage Artifacts`, `## Review Scope Mapping`, `## Validation Commands`, `## Write Boundary`, `## Drift Scope`); verify all three descriptors appear in `scripts/pack_plugin.py` `REQUIRED_SHARED`; verify `agents/style.md` contains all structured-syntax guard tokens (`ADDED`, `MODIFIED`, `REMOVED`, `RENAMED`, `SHALL`, `SHALL NOT`, `MUST`, `MUST NOT`, `SHOULD`, `SHOULD NOT`, `MAY`, `Requirement:`, `Scenario:`, `GIVEN`, `WHEN`, `THEN`, `AND`, `FROM:`, `TO:`, `- [ ]`, `- [x]`, `- [X]`, `REQ-0001`, `{#`, `<!--`); verify `agents/*.md` contain zero literal `openspec/` or `proposal.md` coupling; verify `egm-review`, `egm-resolve`, and `egm-drift-report` (plus `egm-brainstorm` and `egm-draft` in Phase 2) delegate via `resources/formats/resolver.md`.
        *   *Phase 2 (live CLI fixture tests)*: Add `@pytest.mark.skipif(shutil.which("openspec") is None and os.environ.get("EGM_REQUIRE_OPENSPEC_CLI") != "1", reason="openspec CLI not installed on PATH")` tests using `subprocess.run([shutil.which("openspec"), ...], shell=False, env={..., "OPENSPEC_TELEMETRY": "0", "NO_COLOR": "1"})`. Assemble `change_lite`, `change_full` (copying `change_lite/openspec/` into `tmp_path`, renaming `sample-lite` → `sample-full`, and copying `tests/fixtures/openspec/change_full/tasks.md`), and `invalid_delta` (copying `change_lite/openspec/` into `tmp_path`, renaming `sample-lite` → `bad-delta`, and replacing `specs/demo/spec.md` with `tests/fixtures/openspec/invalid_delta/spec.md`). Assert `openspec validate <slug> --type change --no-interactive --json` passes (`exit 0`, `valid == True`) on `sample-lite` and `sample-full`, fails (`exit 1`, `valid == False`) on `bad-delta`, and `openspec instructions apply --change sample-full --json` reports `state == "ready"` and `progress.total >= 1`.
5.  **`resources/README.md`** (**Modify** — Phase 1) — Add individual file links for `formats/resolver.md`, `formats/classic.md`, and `formats/openspec.md` (matching the existing per-file link style in `resources/README.md` L7–L12).
6.  **`scripts/pack_plugin.py`** (**Modify** — Phase 1) — Add `"resources/formats/*.md"` to `SHARED` and `"resources/formats/resolver.md"`, `"resources/formats/classic.md"`, `"resources/formats/openspec.md"` to `REQUIRED_SHARED`.
7.  **`tests/unit/test_packaging.py`** (**Modify** — Phase 1) — Assert `resources/formats/resolver.md`, `resources/formats/classic.md`, and `resources/formats/openspec.md` are present in both `claude` and `openai` ZIP archives, seed synthetic `tests/fixtures/openspec/change_lite/openspec/config.yaml` and `tests/integration/openspec-ci/package.json` entries in `test_runtime_bundle_is_complete_and_reproducible` so exclusion assertions are non-vacuous in Phase 1, and cover the three descriptors in `test_incomplete_source_fails_before_output`.
8.  **`.windsurf/rules/egm.md`** (**Modify** — Phase 1) — Update `# EGM Routing and Isolation Contract (Experimental)` to reference `resources/formats/resolver.md` and note that `openspec` CLI commands run only in the parent Elephant session.
9.  **`agents/codebase_details.md`** (**Modify** — Phase 1) — Under `### IF Mode: REVIEW (Document Audit)` and `# Output Format`, generalize to `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)` (`RelativeRoot` = repo root), instruct selective read with zero findings on `ReadOnlyContextFiles`, and standardize `Affected Scope: <repo-relative-path> (lines X-Y, <section>)`.
10. **`agents/comprehension.md`** (**Modify** — Phase 1) — Same `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)` generalization under `### IF Mode: REVIEW (Document Audit)` and `# Output Format` (paraphrasing across all `ActiveScopeFiles`, zero codebase context, selective read of `ReadOnlyContextFiles`).
11. **`agents/design_critic.md`** (**Modify** — Phase 1) — Same generalization under `### IF Mode: REVIEW (Document Audit)` and `# Output Format`, noting that semantic criteria in `Target Standard` may be satisfied across the combined `ActiveScopeFiles`.
12. **`agents/implementation_readiness.md`** (**Modify** — Phase 1) — Same generalization under `### IF Mode: REVIEW (Document Audit)` and `# Output Format`.
13. **`agents/inventive_catalyst.md`** (**Modify** — Phase 1) — Under `## IF Mode: REVIEW (Document Audit - Step 5 Initial Strategic Review)` and `## Mode: REVIEW Output`, generalize to `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)` evaluating combined `ActiveScopeFiles` and citing `<repo-relative-path>`.
14. **`agents/structural.md`** (**Modify** — Phase 1) — Under `### IF Mode: REVIEW (Document Audit)` and `# Output Format`, adopt the uniform `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)` caller interface and `<repo-relative-path>` citation format so `classic` callers use the identical invocation signature across all 8 personas.
15. **`agents/style.md`** (**Modify** — Phase 1) — Under `### IF Mode: REVIEW (Document Audit)` and `# Output Format`, apply the `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)` contract (never auditing `ReadOnlyContextFiles`). Under `### Audit Vectors:`, append the 2-sentence format-neutral guard preserving exact structured headings (`ADDED`/`MODIFIED`/`REMOVED`/`RENAMED Requirements`, `### Requirement:`, `#### Scenario:`), explicit requirement identifier prefixes and heading anchors (`REQ-0001`, `{#anchor}`), `FROM:`/`TO:` rename lines, opening-line RFC-2119 keyword placement (`SHALL`, `SHALL NOT`, `MUST`, `MUST NOT`, `SHOULD`, `SHOULD NOT`, `MAY`), bulleted `GIVEN`/`WHEN`/`THEN`/`AND` scenario steps, Markdown task checkboxes (`- [ ]`, `- [x]`, `- [X]`), HTML metadata or directive comments (`<!-- ... -->`), and fenced non-prose specification, contract, or diagram blocks.
16. **`agents/synthesizer.md`** (**Modify** — Phase 1) — Under `## IF Mode: REVIEW (Document Audit)` and `# Output Format`, generalize caller parameters to `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)`, specify multi-file `**Target:**` header listing bundle root and each repo-relative active path, preserve `<repo-relative-path>` in deduplication keys, drop any leaked finding targeting `ReadOnlyContextFiles`, and leave `BRAINSTORM` mode unchanged (scratch `concepts_brief.md`).
17. **`agents/zoom_out.md`** (**Modify** — Phase 1) — Same `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)` generalization under `### IF Mode: REVIEW (Document Audit)` and `# Output Format`.
18. **`skills/egm-review/SKILL.md`** (**Modify** — Phase 1; **must stay `<= 24,000` bytes body**) — Delegate all format-specific procedures symmetrically via `../../resources/formats/resolver.md` (with `${CLAUDE_PLUGIN_ROOT}` and `~/.gemini/config/plugins/egm/` pathless hints and blocking unreadable safeguards) to `ActiveFormatModule` without hardcoding format names in `SKILL.md` (preserving Claude/Codex guide links, zero backticked `*` globs, and moving classic line-split routing out to `classic.md` so body stays well below `24,000` bytes). Update `## Execution Constraints & Delegation`, `## Inputs`, `### Step 1: Intake & Setup` (including Step `1.3` multi-file `Linked Files` scanning across `ActiveScopeFiles` with raw URL saves per Contract D.5), `### Step 2: Curated Pipeline Preset Selection`, `### Step 3: Semantic Split Discovery`, `### Stage Specifications (Stages 5-9)`, `### Subflow: Uninterrupted Full Flow` (including flat-swarm fallback), and `### Interactive Checkpoint Gates & Pause/Resume Protocol` (omitting `egm-resolve` remediation option in degraded semantic-only mode): pass `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)` and resolved scratch directory across both direct-dispatch and `egm-review-loop`/`egm-synthesizer` invocations, filter `egm-structural` when `stage7_structural: skip`, merge Contract D Critic Review and Implementation Readiness root-session checks into `critic_report.md` / `implementation_readiness_report.md`, and skip the Implementation Readiness pass cleanly when `DetailedScope` is empty (`lite`).
19. **`skills/egm-review/TEST.md`** (**Modify** — Phase 1) — Add test scenarios for Change mode (`lite` skipping Implementation Readiness review, `full` with `instructions apply`, zero-delta skipping `openspec validate`, `RENAMED`+`MODIFIED` parity, missing-CLI semantic-only review banner, `archive/**` and `openspec/specs/**` rejection, and `classic` parity).
20. **`skills/egm-review/test_scenarios.yaml`** (**Modify** — Phase 1) — Add scenarios (`scenario_id`, `eval_type`, `turns` matching [`test_scenario_coverage.py`](../../tests/unit/test_scenario_coverage.py)) covering `TEST.md` additions.
21. **`skills/egm-review-loop/SKILL.md`** (**Modify** — Phase 1) — Preserve existing `disable-model-invocation: true` frontmatter and manual-invocation support (`### Step 1: Intake & Configuration UX` and `### Step 3: Output Boundary & Final Checkpoint`). Update `## Inputs`, `### Step 1: Intake & Configuration UX`, and `### Step 2: The Sharpening Loop (Iterative Cycle)` (`2.1` multi-file refresh, `2.2` Synthesizer & Direct Dispatch passing `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)` and resolved scratch dir while filtering `egm-structural` before dispatch, running active descriptor Critic Review / Implementation Readiness deterministic checks at the end of `2.2`, `2.3` multi-file `egm-resolve` handoff bypassed in degraded semantic-only mode, and `2.4` preventing convergence while non-contestable CLI `ERROR` or `blocked` findings remain).
22. **`skills/egm-review-loop/TEST.md`** (**Modify** — Phase 1) — Add multi-file scope propagation and `stage7_structural: skip` tests.
23. **`skills/egm-review-loop/test_scenarios.yaml`** (**Modify** — Phase 1) — Add scenarios (`scenario_id`, `eval_type`, `turns`) matching `TEST.md`.
24. **`skills/egm-resolve/SKILL.md`** (**Modify** — Phase 1) — Under `## Inputs`, `### Step 1: Intake Validation & Gather Context`, `### Step 2: Evaluate & Categorize`, `### Step 3: Report Fixes`, `### Step 4: Interactive Resolution Gate`, and `### Step 5: Post-Resolution Synchronization & Exit`: delegate format-specific resolution, write boundaries, and validation checks symmetrically via `../../resources/formats/resolver.md` (with `${CLAUDE_PLUGIN_ROOT}` and `~/.gemini/config/plugins/egm/` pathless hints and blocking unreadable safeguards) to `ActiveFormatModule` without hardcoding format names or CLI subcommands in `SKILL.md`; generalize `TargetFile`/`LineRange` to `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)`; run Step 1 preflight per the active Format Module (halting on missing shell/CLI per Contract A); treat non-contestable validator blockers as mandatory `PROPOSE FIX` while keeping contestable warnings/nits contestable; update Step 3 `goldfish_review_report.md` header (`**Target:**` multi-file list), per-file `Location:` citations, and Contract D.5 scratch output path; follow the active Format Module's pre-edit rules, `## Write Boundary`, and Step 5 post-resolution validation checks, halting with raw diagnostics if unfixed blocking errors remain.
25. **`skills/egm-resolve/TEST.md`** (**Modify** — Phase 1) — Add Change-mode write-boundary, `.openspec.yaml` exclusion, non-contestable `ERROR` vs. contestable `WARNING`, zero-delta skip, and base-spec `MODIFIED` delta routing tests.
26. **`skills/egm-resolve/test_scenarios.yaml`** (**Modify** — Phase 1) — Add scenarios (`scenario_id`, `eval_type`, `turns`) matching `TEST.md`.
27. **`skills/egm-drift-report/SKILL.md`** (**Modify** — Phase 1) — Delegate format-specific drift routing symmetrically via `../../resources/formats/resolver.md` (with `${CLAUDE_PLUGIN_ROOT}` and `~/.gemini/config/plugins/egm/` pathless hints and blocking unreadable safeguards, zero CLI dependency) to the active Format Module's `## Drift Scope` without hardcoding format names in `SKILL.md`, and update Steps 2, 3, and 5: follow `resolver.md`'s hybrid gate (`Audit docs/designs/`, `Audit openspec/specs/`, `Audit both`) and greenfield prompt, audit sequentially in the active session, write `{YYYY-MM-DD}_DRIFT_REPORT.md` per Contract D.5, and use full relative path headings.
28. **`skills/egm-drift-report/TEST.md`** (**Modify** — Phase 1) — Add `classic`, canonical `openspec/specs/`, hybrid gate, `in-flight` folder-presence tagging, and `archive/**` rejection tests.
29. **`skills/egm-drift-report/test_scenarios.yaml`** (**Modify** — Phase 1) — Add CLI-free drift scenarios (`scenario_id`, `eval_type`, `turns`) matching `TEST.md`.
30. **`docs/designs/review.md`** (**Modify** — Phase 1) — Update ``## Review Pipeline Architecture (`/egm-review`)``, ``## Document Standards & Rubrics (`resources/document_standards/`)``, ``## The Interactive Resolution Engine (`egm-resolve`)``, and `## Implementation Files` for Format Module routing, multi-file scopes, degraded semantic-only review, and Change-mode write boundaries.
31. **`docs/designs/drift_report.md`** (**Modify** — Phase 1) — Update `## Overview`, `## System Architecture & Workflow`, `### Execution Protocol` (including Contract D.5 non-`openspec/` placement of `{YYYY-MM-DD}_DRIFT_REPORT.md` and `in-flight` tagging), and `## Implementation Files` (referencing updated `TEST.md` / `test_scenarios.yaml` coverage).
32. **`docs/designs/synthesizer.md`** (**Modify** — Phase 1) — Update `## System Architecture & Dataflow`, ``### 1. `Mode: REVIEW` (Document Audit)``, `## Inter-Agent Communication Contract` (reconciling `LineRange`, `GoldfishContext`, resolved scratch directory parameter, and repo-relative path forms), and `## Implementation Files` for `(ActiveScopeFiles, ReadOnlyContextFiles, RelativeRoot)` and multi-file `**Target:**` headers.

#### Phase 2 — OpenSpec Authoring, Live CLI Fixtures, Cross-Platform CI & Docs (`11` Create, `16` New Modify + `1` Revisited)

33. **`tests/fixtures/openspec/change_lite/openspec/config.yaml`** (**Create** — Phase 2) — Minimal `schema: spec-driven` config.
34. **`tests/fixtures/openspec/change_lite/openspec/changes/sample-lite/.openspec.yaml`** (**Create** — Phase 2) — Change metadata (`schema: spec-driven`).
35. **`tests/fixtures/openspec/change_lite/openspec/changes/sample-lite/proposal.md`** (**Create** — Phase 2) — Valid proposal (`## Why`, `## What Changes`, `## Capabilities`, `## Impact`).
36. **`tests/fixtures/openspec/change_lite/openspec/changes/sample-lite/design.md`** (**Create** — Phase 2) — Concise decisions-only `design.md` (`## Context`, `## Goals / Non-Goals`, `## Decisions`, `## Risks / Trade-offs`, no `tasks.md`).
37. **`tests/fixtures/openspec/change_lite/openspec/changes/sample-lite/specs/demo/spec.md`** (**Create** — Phase 2) — Valid `## ADDED Requirements` delta with opening-line `SHALL` and one `#### Scenario:`.
38. **`tests/fixtures/openspec/change_full/tasks.md`** (**Create** — Phase 2) — Valid column-0 `- [ ] 1.1` tasks overlay assembled onto a copy of `change_lite` in `tmp_path` (`changes/sample-full/tasks.md`).
39. **`tests/fixtures/openspec/invalid_delta/spec.md`** (**Create** — Phase 2) — Deliberately invalid delta overlay (missing `SHALL`/`MUST` and missing `#### Scenario:`) assembled onto a copy of `change_lite` in `tmp_path` (`changes/bad-delta/specs/demo/spec.md`).
40. **`.github/workflows/openspec-fixtures.yml`** (**Create** — Phase 2) — Path-filtered workflow (`pull_request` + `push: branches: [main]` on `resources/formats/**`, `skills/**`, `tests/fixtures/openspec/**`, `tests/integration/openspec-ci/**`, `tests/unit/test_format_modules.py`, `pyproject.toml`, and itself; plus `workflow_dispatch` with optional `openspec_version` input `pinned` [default] or `latest-v2` to test `^2.0.0` on demand within `< 3.0.0`). Uses `permissions: contents: read`, `concurrency:` matching `tests.yml`, `strategy: fail-fast: false` with `matrix: os: [ubuntu-24.04, windows-2025]`, `timeout-minutes: 10`, SHA-pinned `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1` (`persist-credentials: false`), `actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` (`python-version: '3.12'`), and `actions/setup-node@949feb2413d6458794dcd2491c4babbbce0c15c1` (`node-version: '22'`). Installs `pytest` via `python -m pip install --require-hashes --only-binary=:all: -r requirements/ci-test.txt`, installs pinned `openspec` via `npm ci --ignore-scripts` in `tests/integration/openspec-ci/` (or `@fission-ai/openspec@^2.0.0` on `workflow_dispatch` `latest-v2`), appends the OS-native absolute `node_modules/.bin` path to `GITHUB_PATH` in a dedicated preceding Python step, and runs `python -m pytest tests/unit/test_format_modules.py -v` with `EGM_REQUIRE_OPENSPEC_CLI=1`, `OPENSPEC_TELEMETRY=0`, `NO_COLOR=1`, `CI=1`. Keeps `.github/workflows/tests.yml` free of Node.js and `openspec`.
41. **`tests/integration/openspec-ci/.gitignore`** (**Create** — Phase 2) — Ignores `node_modules/` (mirrors `tests/integration/opencode-ci/.gitignore`).
42. **`tests/integration/openspec-ci/package.json`** (**Create** — Phase 2) — Dev-only CI manifest with `"private": true` and exact `"@fission-ai/openspec": "2.4.2"` (never copied by `scripts/pack_plugin.py`).
43. **`tests/integration/openspec-ci/package-lock.json`** (**Create** — Phase 2) — Integrity-pinned npm `lockfileVersion: 3` (`sha512`) generated via `npm install --package-lock-only --ignore-scripts`.
44. **`skills/egm-brainstorm/SKILL.md`** (**Modify** — Phase 2) — Align `## Execution Constraints` Item 1, `### Step 2` Item 4 (pass resolved scratch dir to `egm-synthesizer`), `concepts_brief.md` template comments, and `### Step 4: Finalize & Handoff` with Contract D.5 scratch paths (never writing inside `openspec/`). Keep Steps 1–3 and Step 4 Options 2–3 free of CLI calls. Under Step 4 Option 0/1 handoff, link `../../resources/execution_instructions.md` and `../../resources/formats/resolver.md` directly (with `${CLAUDE_PLUGIN_ROOT}` and `~/.gemini/config/plugins/egm/` pathless hints) and delegate all format-specific RFC/handoff rules symmetrically to the active Format Module's `## Stage Artifacts`, `## Validation Commands`, and `## Write Boundary` (with blocking unreadable checks; `classic` remains the greenfield default inside `resolver.md`, while `classic.md` and `openspec.md` plug in symmetrically without hardcoding format names in `SKILL.md`).
45. **`skills/egm-brainstorm/TEST.md`** (**Modify** — Phase 2) — Add Step 4 handoff tests for `classic`, OpenSpec Change mode (single-file `proposal.md` + temporary `## Alternatives & Risks`, pre-mutation schema abort leaving no orphan folder, collision prompt, and acknowledged missing-CLI fallback to `classic`).
46. **`skills/egm-brainstorm/test_scenarios.yaml`** (**Modify** — Phase 2) — Add scenarios (`scenario_id`, `eval_type`, `turns`) matching `TEST.md`.
47. **`skills/egm-draft/SKILL.md`** (**Modify** — Phase 2) — Update `## Execution Constraints` (linking `../../resources/execution_instructions.md` and `../../resources/formats/resolver.md` directly with `${CLAUDE_PLUGIN_ROOT}` and `~/.gemini/config/plugins/egm/` pathless hints, keeping EGM workflow invariants inline, and enforcing Contract D.5 scratch paths alongside active Format Module stage writes inside `## Write Boundary`), `## Inputs` (accept format-specific bundle targets alongside predecessor briefs), `### Section / Stage Approval Gate (Steps 2–5)` (gate per section/stage defined by the active Format Module), and Steps 1–6: delegate all format-specific detection, preflight, stage authoring, trade-off migration, indexing/footer rules, and Step 6 validation symmetrically through `resources/formats/resolver.md` to `ActiveFormatModule` (`resources/formats/classic.md` or `resources/formats/openspec.md`), with blocking unreadable checks and per-turn `ActiveFormatModule` re-reads across Steps 2–6 (staying well below the `24,000`-byte body cap).
48. **`skills/egm-draft/TEST.md`** (**Modify** — Phase 2) — Add tests for Change mode (`lite` vs. `full`, resume, zero-delta refactor, `proposal.md` → `design.md` trade-off migration, pre-mutation schema abort, acknowledged new-feature fallback to `classic`, and `classic` parity).
49. **`skills/egm-draft/test_scenarios.yaml`** (**Modify** — Phase 2) — Add scenarios (`scenario_id`, `eval_type`, `turns`) matching `TEST.md`.
50. **`docs/designs/brainstorm.md`** (**Modify** — Phase 2) — Update `## System Architecture & Workflow` sequence diagram, ``### 3. Step 3: Synthesis into `concepts_brief.md` `` (Contract D.5 scratch path), `### 4. Step 4: Iterative Refinement & Handoff`, and `## Implementation Files & Referenced Components`.
51. **`docs/designs/draft.md`** (**Modify** — Phase 2) — Update `## Overview`, `## Design Principles`, `## System Architecture & Workflow`, ``## The Drafting Protocol (`/egm-draft`)``, `## Semantic Boundary Discovery`, `## Provenance Watermarking` (`classic`-only), and `## Implementation Files`.
52. **`docs/designs/architecture.md`** (**Modify** — Phase 2) — Update `## Design Principles`, `## System Architecture & Component Model` (adding `resources/formats/`), `## End-to-End Lifecycle & Dataflow` (`Phase 1`–`Phase 5` artifact paths and write boundaries), and `## Artifact-First UX Protocol`.
53. **`docs/designs/README.md`** (**Modify** — Phase 2) — Update the `openspec.md` index entry once implemented.
54. **`docs/harnesses.md`** (**Modify** — Phase 2) — Update `## Manifests` and `## Delegation` (generalizing `resources/document_standards/` references to include `resources/formats/`), `## Artifact Directory` (adding `openspec/` alongside `docs/designs/` and Contract D.5's never-inside-`openspec/` rule while **preserving verbatim** all six tested confirmation phrases checked by `tests/unit/test_harnesses.py:265–284`), and `## Support Status & Contributing Other Harnesses` (documenting shell + `PATH` `openspec >= 1.2.0, < 3.0.0` requirement, shell-less profiles such as experimental `com.github.copilot/agents/egm.agent.md`, acknowledged `classic` fallback, semantic-only `/egm-review`, and CLI-free `/egm-drift-report`).
55. **`docs/privacy.md`** (**Modify** — Phase 2) — Under `## Processing and external services`, broaden local-command framing beyond Bootstrap to include optional `openspec` CLI invocations and document `OPENSPEC_TELEMETRY=0` (disabling OpenSpec's documented telemetry), `NO_COLOR=1`, and `CI=1` (plain output formatting without PTY spinner prefixes).
56. **`docs/getting_started.md`** (**Modify** — Phase 2) — Document optional OpenSpec Change mode (`lite`/`full`) alongside `classic` single-file designs under `## Main Workflow` and `## Drift Detection`.
57. **`docs/index.md`** (**Modify** — Phase 2) — Update `## Find the right document` (L10) to mention OpenSpec Change bundles alongside `docs/designs/`, and link `../resources/README.md` (or `../resources/formats/resolver.md`) under `## Documentation & Guides` (always concrete `.md` targets, never bare directories).
58. **`docs/faq.md`** (**Modify** — Phase 2) — Align existing workflow answers (L11–L21) with optional OpenSpec Change bundles (`lite` omitting `tasks.md`) and add concise Q&A covering OpenSpec CLI requirement, why `classic` stays default, and missing-CLI fallback behavior.
59. **`README.md`** (**Modify** — Phase 2) — Note optional OpenSpec Change-mode support alongside `classic` single-file design docs under `## How it works` / `## Learn more`.

*(Revisited in Phase 2: Item 4 `tests/unit/test_format_modules.py`.)*

*(Exact deduplicated totals: **15 `Create`** [items 1–4, 33–43] + **44 `Modify`** [items 5–32, 44–59] = **59 unique repository-relative files**, `0 Delete`.)*

---

### Verification Plan

Run at the end of **both** Phase 1 and Phase 2 from the repository root (matching [`.github/workflows/tests.yml`](../../.github/workflows/tests.yml)):

*   **Python Unit Tests (no Node.js or `openspec` binary required; `ubuntu-24.04` & `windows-2025`)**:
    ```bash
    python -m pytest tests/unit
    ```
    Covers `test_format_modules.py` (static assertions), `test_skill_load_limits.py` (every `skills/*/SKILL.md` body `<= 24,000` bytes), `test_packaging.py` (reproducible Claude + OpenAI ZIPs bundling `resources/formats/{resolver,classic,openspec}.md`), `test_harnesses.py`, `test_link_integrity.py`, `test_markdown_tables.py`, `test_scenario_coverage.py`, `test_style_and_boundaries.py`, and `test_frontmatter.py`.
*   **Live OpenSpec CLI Fixture Verification** (Phase 2 — automated on `ubuntu-24.04` & `windows-2025` in `.github/workflows/openspec-fixtures.yml`, or locally when `@fission-ai/openspec >= 1.2.0, < 3.0.0` is on `PATH`):
    ```bash
    openspec --version
    EGM_REQUIRE_OPENSPEC_CLI=1 OPENSPEC_TELEMETRY=0 NO_COLOR=1 CI=1 python -m pytest tests/unit/test_format_modules.py -v
    ```
    Confirm zero tests report `SKIPPED`, `sample-lite` and `sample-full` pass `openspec validate --type change`, `sample-full` passes `openspec instructions apply` (`state == "ready"`, `progress.total >= 1`), and `bad-delta` fails validation (`exit 1`, `valid == False`).
*   **Static Linting & Optional Workflow Check**:
    ```bash
    ruff check .
    # Optional locally if actionlint is installed (runs automatically in .github/workflows/tests.yml):
    command -v actionlint >/dev/null && actionlint -color
    ```
*   **Site & Docs Validation** (Phase 2, whenever `docs/` or `README.md` changes):
    ```bash
    TMP_DIR="${RUNNER_TEMP:-$(mktemp -d)}"
    npm --prefix site ci
    npm --prefix site test
    npm --prefix site run check
    ASTRO_TELEMETRY_DISABLED=1 PUBLIC_GA_MEASUREMENT_ID='' npm --prefix site run build
    cp site/dist/index.html "$TMP_DIR/egm-without-analytics.html"
    ASTRO_TELEMETRY_DISABLED=1 PUBLIC_GA_MEASUREMENT_ID=G-TEST npm --prefix site run build
    npm --prefix site run check:docs
    npm --prefix site run test:browser -- "$TMP_DIR/egm-without-analytics.html"
    ```
*   **Packaging Smoke Test** (Phase 1):
    ```bash
    TMP_DIR="${RUNNER_TEMP:-$(mktemp -d)}"
    python scripts/pack_plugin.py --target claude --output "$TMP_DIR/pack-test"
    python scripts/pack_plugin.py --target openai --output "$TMP_DIR/pack-test"
    ```
    Verify `resources/formats/{resolver,classic,openspec}.md` appear inside both generated ZIP archives and `tests/fixtures/openspec/` / `tests/integration/openspec-ci/` do not.
*   **Manual End-to-End Trial** (Phase 2 completion): Execute CUJ 1 (`change_lite`), CUJ 2 (`change_full`), CUJ 3 (`classic` + acknowledged fallback + semantic-only review banner), and CUJ 4 (hybrid drift) against sample repositories; confirm zero `egm-style` syntax regressions and zero writes outside the active bundle's prompt-enforced write boundary.

--------------------------------------------------------------------------------

<!-- Provenance: Indicates initial structural drafting via EGM. -->

*Drafted with EGM*
