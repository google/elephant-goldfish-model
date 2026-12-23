# Plain-language skill constraints

* **Author:** indra suthar
* **Status:** Proposed
* **Date:** 2026-12-16

## Overview

Refs [#687](https://github.com/google/elephant-goldfish-model/issues/687).
Express execution constraints as direct instructions with their reasons. Keep
each rule at its point of use or in the shared instructions, and replace repeated
warnings with references to that rule. Preserve the existing workflow decisions.

## The Problem

Drafting and brainstorming repeat artifact delivery and critique rules in their
preambles and workflow steps. The shared instructions repeat the drafting code
boundary inside the scratchpad rule. Uppercase urgency markers add emphasis
without explaining the cost or failure the rule prevents.

The issue describes an older release. At main `b60338c`, review and bootstrap
already use shared instructions, and `distributions/claude/` is no longer tracked.
Runtime archives are built from canonical sources by `scripts/pack_plugin.py`.

## Goals

- Remove uppercase urgency markers and prohibitive boilerplate from canonical
  skill instructions and the shared execution rules.
- State affected constraints once per execution path, in plain words with a
  concrete reason. Keep conditional inline fallbacks where shared rules cannot
  be read; a fallback is an alternative path, not a second mandatory read.
- Preserve approvals, worker limits, isolation, artifact names, section order,
  architectural choices owned by the author, and no-tool pauses.
- Verify that Claude and OpenAI archives contain the edited canonical text.

## Non-Goals

- Change reviewer personas, host permissions, workflow stages, or output schemas.
- Weaken prohibitions into recommendations or broaden their scope to short chat
  explanations, unrelated workflows, or ordinary implementation tasks.
- Claim that static checks establish improved model compliance or review quality.
- Reintroduce checked-in runtime copies or change packaging.

## Technical Plan

Keep shared design/review rules in
[execution instructions](../../resources/execution_instructions.md). Drafting
already reads this file: remove its duplicate artifact, style, critique, and
single-question rules, and name the applicable sections explicitly. Keep its
author-choice rule local. Its Section / Stage Approval Gate already owns delivery
order and approval, with Steps 2–5 referring to it. Replace the uppercase urgency
wording in the gate's caution callout and the Format Module re-read note, while
preserving their requirements. Format Module rules in `resources/formats/openspec.md`
are outside this skill-and-shared-instructions cleanup.

Brainstorming keeps its ideation preamble and Steps 1–3 standalone. Preserve
Step 4's read of the Plugin-Root Resource Paths section of
`resources/execution_instructions.md` and `resources/formats/resolver.md` for
Options 0 and 1. Combine its repeated critique rules into one rule, and put
clarification, readiness, and parallel-dispatch requirements in the workflow
steps where they apply.

Bootstrap defines the directory approval gate once in Step 2, retaining the
more-than-15 threshold, immediate pause, abort option, and prohibition on starting
workers before approval. Keep the separate worker and scout caps, since they
control different dispatches. Review retains its conditional inline fallback;
avoid extending its report-delivery prohibition beyond large artifacts.

Resolve owns the zero-tool turn boundary. Review-loop references that boundary
and still waits for explicit authorization before another round. Remove the
uppercase emphasis without changing either checkpoint.

## Behavior Preservation

| Trigger | Required result after rewriting |
| :--- | :--- |
| Bootstrap discovers a sixteenth subdirectory | Pause before full-tree execution or worker dispatch; wait for approval; abort if declined. |
| Drafting needs illustrative code | Use a Markdown block or a private scratch directory outside the source tree; no production edits. |
| Drafting detects a contradiction | Explain it and ask for resolution in chat; no file-writing/editing tools in that turn. |
| A draft section has been written | Show a short explanation and file link, then its approval gate in the same turn; wait before advancing. |
| Brainstorming is still clarifying | Ask open-ended questions in chat; no multiple-choice answers or reviewers before readiness approval. |
| Resolve has presented proposed edits | Yield with zero tools and wait for the human response. |
| Review-loop finishes resolution | Honor the resolve checkpoint and wait for confirmation before the next round. |

## Alternatives Considered

- Lowercase replacement alone leaves duplicated rules and unexplained commands.
  Consolidation also makes later changes less likely to disagree.
- Moving every workflow into shared rules would expand this change's dependency
  and fallback surface. Keep brainstorming's Steps 1–3 standalone and retain existing
  review/bootstrap fallbacks.
- Removing fallback instructions would leave hosts without readable bundled
  resources without their existing behavior. Retain those conditional paths.

## Detailed Implementation Plan

1. Rewrite shared constraints in `resources/execution_instructions.md`, preserving
   their skill scope, scratchpad fallback, and explicit consensus boundaries.
2. Edit `skills/egm-draft/SKILL.md` and `skills/egm-brainstorm/SKILL.md` to consolidate
   duplicate rules and explain their purpose at the points described above.
3. Edit `skills/egm-bootstrap/SKILL.md`, `skills/egm-resolve/SKILL.md`, and
   `skills/egm-review-loop/SKILL.md` to remove remaining pressure wording and
   duplicate gate definitions. Review already has no uppercase urgency words;
   keep its conditional fallback scoped as described above.
4. Retain the shared execution rules already included in drafting's
   `test_scenarios.yaml` inputs, and extend `tests/unit/test_scenario_coverage.py`
   to enforce that dependency.
5. Add `tests/unit/test_plain_skill_constraints.py` for pressure wording and the
   behavior-preservation boundaries above. These inspect prompt contracts, not
   actual model behavior.
6. Extend `tests/unit/test_packaging.py` to compare every packaged canonical
   skill and the shared instructions byte-for-byte with their sources.
7. Register this design in `docs/designs/README.md`.

## Verification and Rollout

Run the focused constraint, harness, scenario, load-limit, link, and packaging
checks, followed by the full offline unit suite and Ruff. Build both runtime
archives outside the checkout. Review the diff against the behavior table and
keep failures and checks not run visible in the submission evidence.

Live behavioral evaluation is separate from these offline checks: exercise the
existing scenario suites in a configured host before claiming behavioral parity.
No paid live run is implicit in this refactor. Human review and approval remain
pending. Prepare the implementation on top of the design branch locally; for a
fork contribution, submit implementation only after the design merges.
