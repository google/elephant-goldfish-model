# EGM Milestones: Optional Post-Review Decomposition

*   **Author:** Drisya Ponmari ([@random0017](https://github.com/random0017))
*   **Status:** Proposed
*   **Date:** 2026-12-21

--------------------------------------------------------------------------------

## Overview

**EGM Milestones** (`/egm-milestones`) is an **opt-in** post-review skill for
the Elephant-Goldfish Model (EGM), meant for features that span several changes.
It breaks an approved design doc (`docs/designs/<feature>.md`) into:

1.  **Ordered milestone directories:** The feature is split into milestones that
    follow its architectural phases. Each milestone has its own scope and lists
    the milestones it depends on (e.g., `milestone_0/`, `milestone_1/`, ...).
2.  **Per-change task specs:** Each milestone holds task specs (e.g.,
    `01_task.md`, `02_task.md`, ...), each scoped to one reviewable change.
3.  **A milestone index (`MILESTONES.md`):** One file per feature that lists
    each milestone with its goal and its tasks. It also holds the rules every
    task must follow.

`/egm-milestones` runs only when the user invokes it. It reads the repository's
agent instructions file (`AGENTS.md`), when one exists, for the project's coding
conventions and build and test rules, so task specs are written against them.
Each task spec can go through a Goldfish review before the engineer approves it.
By default the milestone folders and `MILESTONES.md` go in a per-feature
directory (`<designs>/<feature>/`) next to the design doc
(`<designs>/<feature>.md`). The engineer can choose a different location when
approving the milestone proposal.

## The Problem

EGM's default flow ([`/egm-brainstorm`](../../skills/egm-brainstorm/SKILL.md) ->
[`/egm-draft`](../../skills/egm-draft/SKILL.md) ->
[`/egm-review`](../../skills/egm-review/SKILL.md)) produces one design doc whose
`Detailed Implementation Plan` covers the whole feature. Feeding that entire doc
into coding agents across a multi-week feature causes two issues:

1.  **Scope Bleed:** Agents modify unrelated parts of the codebase or future
    steps in the same change.
2.  **Oversized Diffs:** Without per-change boundaries and pre-declared test
    commands, diffs grow large and slow to review.

## Non-Goals

*   **How the work is implemented.** The engineer decides how to implement the
    task specs, one task at a time or several together, in sequence or in
    parallel.
*   **Issue tracker integration.** The skill writes files only.
*   **Changing the default flow.** `/egm-draft`, `/egm-review`, and `/egm-lite`
    stay as they are.

## Workflow

```mermaid
flowchart LR
    Doc(["Approved<br/>docs/designs/<br/>&lt;feature&gt;.md"]) --> Plan["1. Propose<br/>Milestones"]
    Plan -->|"Eng Approves"| Scaffold["2. Create Folders<br/>& MILESTONES.md"]
    Scaffold --> Spec["3. Author Task Specs<br/>(+ Goldfish Review)"]
    Spec -->|"Eng Approves"| Ready(["Task spec<br/>saved"])
```

### Steps

1.  **Propose milestones.** The skill reads the approved design doc and the
    repository's `AGENTS.md`, then proposes a list of milestones. Each milestone
    has a goal and the milestones it depends on. The order follows the
    dependencies in the design doc: work that other milestones need comes first.
    The engineer can reorder, merge, or split milestones before approving.
2.  **Create folders and `MILESTONES.md`.** After approval, the skill creates
    one directory per milestone and writes `MILESTONES.md` next to them.
3.  **Author task specs.** The engineer asks for a task spec when they are ready
    to work on it. The skill drafts the spec using the design doc,
    `MILESTONES.md`, and the current code. The engineer can ask for a Goldfish
    review of the draft, run by the existing
    [`egm-implementation-readiness`](../../agents/implementation_readiness.md)
    reviewer. The skill saves the spec after the engineer approves it.

### What gets created

```text
<designs>/
  <feature>/
    MILESTONES.md
    milestone_0/
      01_task.md
      02_task.md
    milestone_1/
      01_task.md
```

### What a task spec contains

| Section | Content |
| :------ | :------ |
| Read first | The relevant design doc section. |
| In scope | What this change does. |
| Out of scope | What this change must not touch, including work that belongs to later milestones. |
| Target files | The files to create or modify. |
| Verification commands | The build and test commands that must pass before the change is sent for review. |

## Risks

*   **Stale task specs.** The design doc or the code can change after a task
    spec is written. The design doc stays the source of truth, and the engineer
    updates the task spec to match it.

## Implementation Files

The skill follows the layout of the existing skills:

| File Path | Type | Purpose |
| :-------- | :--- | :------ |
| `skills/egm-milestones/SKILL.md` | Skill Definition | Entry point for `/egm-milestones`. Runs only when the user invokes it (`disable-model-invocation: true`). Proposes milestones, creates the folders and `MILESTONES.md` after the engineer approves, and authors task specs on request. |
| `skills/egm-milestones/references/milestones_index_template.md` | Template | Template for `MILESTONES.md`: each milestone with its goal, its dependencies and its tasks, and the rules every task must follow. |
| `skills/egm-milestones/references/task_template.md` | Template | Template for a task spec: read first, in scope, out of scope, target files, and verification commands. |
| `skills/egm-milestones/agents/openai.yaml` | Host Metadata | Display name and styling for OpenAI/Codex, as in the other skills. |
| `skills/egm-milestones/assets/icon.svg` | Vector Artwork | Skill icon. |
| `skills/egm-milestones/TEST.md` | Test Plan | The commands that validate the skill and run its scenarios. |
| `skills/egm-milestones/test_scenarios.yaml` | Evaluation Scenarios | The scenarios listed under Verification Plan. |

The implementation PR also adds the skill to the places that list the existing
skills, such as `README.md`, the skill pages under `docs/site/`, the harness
adapters, and the unit tests that enumerate skills. That PR will give the exact
file list.

### Verification Plan

The skill is validated through its scenarios
(`skills/egm-milestones/test_scenarios.yaml`), its test plan
(`skills/egm-milestones/TEST.md`), and the unit tests (`pytest tests/unit`).

*   `milestone_proposal_waits_for_approval`: Provides an approved design doc;
    asserts the skill proposes milestones and creates no files before the
    engineer approves.
*   `scaffold_creates_folders_and_index`: Approves a proposal; asserts the
    milestone folders and `MILESTONES.md` are created with each milestone's goal
    and dependencies.
*   `task_spec_scoped_to_one_change`: Requests a task spec; asserts it lists in
    scope, out of scope, target files, and verification commands for a single
    change.
*   `task_spec_follows_agents_md`: Provides a repository with `AGENTS.md`;
    asserts the task spec's verification commands follow its build and test
    rules.
*   `task_spec_goldfish_review`: Requests a Goldfish review of a task spec
    draft; asserts the skill runs the review before saving the spec.

## References

*   [EGM Design Drafting](draft.md)
*   [EGM Goldfish Review Protocol & Resolution Engine](review.md)
*   [EGM-Lite](lite.md)
*   [Testing Guidelines](../../TESTING.md)
