# Phased Spec Splitting & Isolated Per-Phase Verification

Status: Proposed. Scope alignment for [#693](https://github.com/google/elephant-goldfish-model/issues/693).

## Problem Statement & Motivation

Long or complex design specifications executed in a single session suffer from context degradation ("context rot"), leading to missed requirements, skipped edge cases, or unintended edits. When contributors manually split work across separate sessions, there is currently no standard EGM pattern for partitioning a spec into self-contained phase documents or verifying implementation alignment against each phase before advancing.

## Proposed Scope (Goals vs. Non-Goals)

### In-Scope Goals
- Define a lightweight phase-splitting convention so long approved specs can be partitioned into sequential, self-contained phase documents (each carrying its own scope, target files, and acceptance checks).
- Define an autonomous fresh-context verification step after completing a phase: spawn a read-only Goldfish subagent (`egm-codebase-details` / `egm-drift-report` lens) to compare the actual modified files against that phase's Markdown spec before moving to the next session.
- Keep each phase self-contained so the next clean context window only needs the phase `.md` file and its declared dependencies.

### Out-of-Scope Non-Goals
- Prescribing rigid command names, mandatory directory layouts, or replacing existing skills ([`egm-draft`](../../skills/egm-draft/SKILL.md), [`egm-review`](../../skills/egm-review/SKILL.md), [`egm-drift-report`](../../skills/egm-drift-report/SKILL.md)).
- Automating multi-window session spawning or orchestrating external host windows automatically.
- Bypassing human checkpoints when transitioning between design approval and implementation.

## Proposed Architecture

### 1. Self-Contained Phase Partitioning
- An approved design document can optionally be accompanied by sequential phase files (each containing: **Phase Goal**, **In-Scope Files**, **Explicit Exclusions**, **Implementation Steps**, and **Phase Verification Checks**).
- Each phase file avoids implicit references to prior conversation history, enabling execution in a fresh context window.

### 2. Fresh-Context Per-Phase Verification
- Upon finishing a phase's code changes, the implementing session invokes a read-only Goldfish verifier in a fresh context (`egm-codebase-details` or `egm-drift-report` prompt) passing only:
  1. The phase `.md` file path.
  2. The list of changed files / diff for that phase.
- The verifier checks whether every requirement in the phase `.md` file is implemented and reports any missing requirements or out-of-scope edits before the developer opens the next phase window.

## Verification Plan
- `pytest tests/unit/test_link_integrity.py` — verify all links in this design doc and `docs/designs/README.md`.
- `pytest tests/unit` — all offline unit tests pass.
- Stage 2 (once `pr-ready`): add optional phase-verification guidance to `egm-drift-report` / `egm-draft` references plus deterministic scenario and contract tests.
