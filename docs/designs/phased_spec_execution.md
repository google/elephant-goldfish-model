# Phased Spec Splitting & Isolated Per-Phase Verification

Status: Proposed (Stage 1 draft; pending `design-ready` alignment on [#693](https://github.com/google/elephant-goldfish-model/issues/693)).

## Problem Statement & Motivation

Long or complex design specifications executed in a single session suffer from context degradation ("context rot"), leading to missed requirements, skipped edge cases, or unintended edits. Existing standards require partitioning implementation plans into phases, and [`egm-lite`](../../skills/egm-lite/SKILL.md) already supports isolated diff review against a Git baseline, but EGM does not yet document a lightweight convention for handing off one phase at a time to a clean session with explicit dependencies, artifact-safe storage, and blocking verification before starting the next phase.

## Proposed Scope (Goals vs. Non-Goals)

### In-Scope Goals
- Define an optional, lightweight phase-handoff convention derived from an approved design's `## Detailed Implementation Plan` (never a second committed copy under `docs/designs/`).
- Include explicit **Declared Dependencies** in each phase handoff so a clean session only needs the phase file and its declared inputs.
- Reuse [`egm-lite`](../../skills/egm-lite/SKILL.md) Section 3 Step 1 (Git-baseline capture) and Section 4 (fresh-context Goldfish diff review) as the single concrete verifier contract rather than introducing a duplicate verifier persona.
- Specify clear boundaries between read-only static diff inspection, executable test checks, unsupported-harness stop behavior, and human phase checkpoints.

### Out-of-Scope Non-Goals
- Replacing or modifying [`egm-draft`](../../skills/egm-draft/SKILL.md) (pre-implementation authoring only) or [`egm-drift-report`](../../skills/egm-drift-report/SKILL.md) (post-hoc whole-doc/single-file drift auditing).
- Adding a new `skills/egm-drift-report/references/` directory or duplicating approved-design conformance tracked separately in [#436](https://github.com/google/elephant-goldfish-model/issues/436).
- Automating multi-window session spawning or orchestrating external host windows automatically.
- Bypassing human approval checkpoints between design approval and implementation, or between phases.

## Alternatives Considered

1. **Inline phases inside the approved design doc only (`implementation-readiness-standard.md`).**
   - [`implementation-readiness-standard.md`](../../resources/document_standards/implementation-readiness-standard.md) (`## Phasing & Checkpoints` and `Target Scope & File Boundary`) already requires incremental phases with explicit file allowlists.
   - *Rejected by author as standalone solution:* When a long approved design is passed in full into every phase session, later phases still consume context budget and can blur phase boundaries. Keeping the approved design as the single canonical source while emitting ephemeral per-phase handoff views solves context scoping without discarding the standard.
2. **Reusing `egm-codebase-details` or `egm-drift-report` as the per-phase verifier.**
   - `agents/codebase_details.md` audits documentation accuracy against existing source code (and its Claude adapter is restricted to read-only file tools without shell access). [`egm-drift-report`](../../skills/egm-drift-report/SKILL.md) is a root-session skill (`disable-model-invocation: true`) that writes `{YYYY-MM-DD}_DRIFT_REPORT.md` rather than a read-only Goldfish diff reviewer.
   - *Rejected by author:* Neither matches an isolated per-phase code-diff verifier contract. Reusing [`egm-lite`](../../skills/egm-lite/SKILL.md) Section 4 provides a verified, existing fresh-context Goldfish diff review contract.
3. **Committed phase files under `docs/designs/`.**
   - *Rejected by author:* [`resources/formats/classic.md`](../../resources/formats/classic.md) causes `egm-drift-report` to audit every `*.md` file under `docs/designs/`, so unstarted phase files would be flagged as missing implementation, and committed phase files create a second copy of the spec that can diverge from the reviewed design.
4. **Building a new standalone conformance workflow duplicating `#436` / PR `#478`.**
   - Approved-design conformance is already tracked in [#436](https://github.com/google/elephant-goldfish-model/issues/436) (referenced under [Scope Limits](README.md#scope-limits)).
   - *Rejected by author:* This proposal narrows strictly to transient phase-handoff conventions built on top of `egm-lite` Section 3 Step 1 and Section 4 so it does not overlap with `#436` or single-file `egm-drift-report`.

## Proposed Architecture

### 1. Ephemeral Phase Handoff Files & Storage
- The approved design document's `## Detailed Implementation Plan` remains the **single canonical source of truth** reviewed by `egm-review`.
- When splitting execution across sessions, the operator (or active session) writes ephemeral phase handoff files into the configured **EGM artifact directory** (outside `docs/designs/` and never committed), preventing `egm-drift-report` from auditing unstarted phases and preventing divergent specs.
- If implementation reveals a required spec change, update the approved design document first and regenerate the affected phase handoff file before continuing.
- Each phase handoff file contains six required sections:
  1. **Phase Goal** — single deliverable leaving the repo buildable and testable.
  2. **Declared Dependencies** — exact file paths, symbols, prior phase outputs, or design sections required by this phase (empty list if none).
  3. **In-Scope Files** — explicit repository-relative write allowlist.
  4. **Explicit Exclusions** — adjacent files, behaviors, or future-phase work prohibited in this phase.
  5. **Implementation Steps** — concrete changes derived verbatim from the approved design.
  6. **Phase Verification Checks** — exact build/test commands for the implementing session or human to run, plus expected outputs.

### 2. Git-Baseline Capture & Single Verifier Contract (`egm-lite` Section 3 & 4)
- **Baseline capture (before any edit):** Follow [`egm-lite`](../../skills/egm-lite/SKILL.md) Section 3 Step 1. Record the starting Git commit and any pre-existing working-tree changes in the phase handoff/checklist before making the first edit. Do not rely on the context-degraded implementing session to self-report its changed file list.
- **Diff collection (after edits):** Follow `egm-lite` Section 4A Step 1. Collect all tracked changes via `git diff <starting-commit>` and all untracked files via `git ls-files --others --exclude-standard`, excluding unrelated pre-existing dirty files recorded at baseline.
- **Fresh-context verifier contract:** Spawn a clean-context read-only Goldfish reviewer using `egm-lite` Section 4 (`invoke_subagent`, `Agent`, or `spawn_agent`, role `"Goldfish Reviewer"`), enforcing the binary contract (`[✅ LGTM]` only on zero findings; findings-only otherwise). Pass:
  1. The ephemeral phase handoff file path (including **Declared Dependencies**).
  2. The baseline-derived change inventory plus full diff and untracked file contents.
  3. The resolved absolute path to the rubric/instructions file (`skills/egm-lite/SKILL.md`) when `<plugin-root>` is known on hosts without named personas, per [`execution_instructions.md`](../../resources/execution_instructions.md) and [`harnesses.md`](../harnesses.md).
- **Findings & blocking rule:** Verification output is written to the **EGM artifact directory** (never committed). Any unresolved finding **blocks** starting the next phase until fixed and re-verified or explicitly waived by the human operator.
- **Meaning of "phase verification runs automatically at phase end":** Inside an active phase boundary, the implementing session prepares the baseline diff and invokes the fresh-context Goldfish verifier without requiring manual prompt crafting. Human checkpoints between phases remain mandatory; advancing to the next session/phase always requires explicit human sign-off.

### 3. Stage 2 Target File List (Once `pr-ready`)
Implementation is strictly scoped to documentation and `egm-lite` handoff guidance (no changes to `egm-draft` or `egm-drift-report`):
- `skills/egm-lite/SKILL.md` — add a concise optional note explaining how a phase handoff file supplies scope and declared dependencies to Section 3 Step 1 and Section 4.
- `docs/getting_started.md` — add a short user-facing recipe for splitting long approved designs into ephemeral artifact-directory phase files and running `egm-lite` per phase.
- `tests/unit/test_phase_handoff_contract.py` (new) — offline contract tests asserting the required headings, baseline-diff command wording, and unsupported-harness stop rule remain present.

## Risks & Mitigations

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| **Static diff inspection vs. test execution** | A read-only Goldfish reviewer cannot run builds or test suites. | Separate responsibilities: the implementing session or human runs `Phase Verification Checks` and records raw outputs; the Goldfish verifier inspects the baseline diff and supplied test evidence only. |
| **Unsupported harness (no fresh subagent tool)** | Same-context review loses Goldfish isolation and introduces confirmation bias. | Follow [`execution_instructions.md`](../../resources/execution_instructions.md): halt immediately with no same-context fallback, tell the user a same-context review is not a Goldfish review, and share the human-only `https://egm.dev/install` link (do not fetch it). |
| **Host-instruction leakage** | Project instruction files (`AGENTS.md`, `GEMINI.md`) may still load into fresh subagents on some hosts. | Document this as a known harness isolation limit in [`harnesses.md`](../harnesses.md); do not claim complete prompt isolation beyond what the host guarantees. |
| **Divergence between phase files and approved design** | Implementers could follow stale requirements across sessions. | Store phase files only in the ephemeral `EGM artifact directory` (outside `docs/designs/`), never commit them, and require updating the approved design before regenerating phase files. |
| **Unintended or untracked edits omitted from review** | Self-reported file lists hide scope creep or leftover files. | Require baseline recording before edits and collect changes with `git diff <starting-commit>` plus `git ls-files --others --exclude-standard`. |

## Verification Plan

### Offline Automated Checks (Deterministic)
- `pytest tests/unit/test_link_integrity.py` — verifies all relative and cross-doc links in this specification and `docs/designs/README.md`.
- `pytest tests/unit` — verifies existing offline unit tests remain green.
- **Stage 2 offline unit-test invariants** (in `tests/unit/test_phase_handoff_contract.py`): assert that the documented phase handoff template includes **Declared Dependencies**, references `git diff <starting-commit>` and `git ls-files --others --exclude-standard`, keeps phase files out of `docs/designs/`, and preserves the unsupported-harness stop rule. (Note: `tests/unit/test_scenario_coverage.py` only validates YAML structure and file paths, not behavioral execution.)

### Manual / Live Harness Checks
- Execute a two-phase fixture on a subagent-capable host using `egm-lite` Section 3 Step 1 and Section 4 to confirm baseline diff capture catches both tracked edits and untracked files and blocks advancement on an intentional omission.
- Verify on a host without a subagent tool that the workflow halts cleanly with the `https://egm.dev/install` stop notice instead of falling back to same-context review.
