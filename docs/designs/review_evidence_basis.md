# Preserve the evidence behind review findings

- **Author:** @indrasuthar07
- **Status:** Proposed (Stage 1)
- **Scope:** [#433](https://github.com/google/elephant-goldfish-model/issues/433)

## Problem and prior discussion

A finding currently has a severity and affected scope, but neither tells the
author whether the reviewer observed a defect or needs an answer. Aggregation
can turn an unverified external assumption into an apparently confirmed defect.

This proposal builds on the withdrawn [design #576](https://github.com/google/elephant-goldfish-model/pull/576).
Its author withdrew it to reduce overlapping work, not because maintainers
rejected the approach. The [maintainer acceptance case](https://github.com/google/elephant-goldfish-model/issues/433#issuecomment-7101520434)
requires an owner question to survive synthesis and reach Resolve as ESCALATE
without becoming an evidence-backed blocker. Live evaluation belongs with #494.

## Goals

- Require an evidence basis and citation or question for every REVIEW finding.
- Preserve those fields through synthesis, direct dispatch, final review
  consolidation, resolution reports, and interactive breakdowns.
- Keep unanswered owner questions separate from supported defects and route
  them to ESCALATE, including Nits.
- Handle older reports without inventing evidence or dropping findings.

## Non-goals

No new severity, reviewer, runtime, hook, machine-readable ledger, read
permission, or BRAINSTORM output requirement. This does not change convergence
or settle the open clean-round policy question shared with #462.

## Finding contract

Every reviewer emits exactly one **Evidence Basis** and **Evidence / Question**:

| Evidence Basis | Required support |
| --- | --- |
| Document | Lines or a quote from the reviewed document demonstrating the gap. |
| Referenced file | Path and symbol or lines from a permitted file actually read. |
| Owner question | A specific question the owner must answer; status `unverified`. |

A missing definition or decision introduced by the target is a Document gap;
cite the passage that needs it. A claim about an unread directory or external
behavior is an Owner question. A target line mentioning that behavior does not
prove it. Reviewers inspect only their existing permitted scope; comprehension
review still preserves its paraphrases and self-containment boundary.

## Handoffs and deduplication

The synthesizer preserves the original severity, basis, support, and unverified
status. Supported findings go in Prioritized Findings; questions go in Owner
Questions, ordered by severity. Completion counts distinguish the two groups.
Only merge findings when they make the same claim with the same basis; retain
all citations and reviewer attribution. Keep a related question separate from
a defect instead of assuming the defect's citation answers it. This deliberately
avoids the earlier design's preference for a verified basis during merging.

For missing or invalid bases, use Document or Referenced file only when the
provided citation supports the actual claim. Otherwise preserve the claim as an
unverified Owner question and ask what evidence establishes it. Do not invent
paths, quotes, or answers. This applies to direct dispatch too.

The review-loop's flat FindingsList and review's final traceability matrix carry
these fields intact. Final consolidation keeps questions separate even if they
cite a target passage, and accepts supporting-file citations for supported
findings. These small handoff edits extend #576's file boundary because those
paths can otherwise discard or misinterpret the new fields.

## Resolution

Resolve routes Owner question to ESCALATE by default, without an edit. Neither
severity nor batch acceptance supplies an answer. A checkable answer found in
permitted evidence can justify CONTEST or PROPOSE FIX; retain the original basis
and question and record the new citation and decision in the justification.
An owner's answer outside readable files follows the existing interactive
ESCALATE gate. The report separates findings by their original basis and shows
the question and status during interactive breakdown too.

Resolution category and evidence basis remain independent. An escalation is
not itself proof that a critique is true or false. No new status lifecycle or
ledger is introduced. Existing settlement and clean-round rules continue to
apply to both sections, so an unsettled Major question can prevent convergence
without being described as a confirmed defect.

## Implementation boundary

Modify all eight reviewer personas' REVIEW formats, the synthesizer report,
`egm-resolve`, and the consolidation instructions in `egm-review` and
`egm-review-loop`. Add scenarios to the existing evaluation suite and unit
checks for prompt contracts and scenario assertions. No additional runtime
dependencies or artifacts are required.

## Validation

Exercise Document, Referenced file, and Owner question examples, a missing-basis
legacy finding, and a question overlapping a supported defect. The central
scenario starts with a reviewer question, synthesizes it, then resolves the
result: both reports must preserve the question, severity and unverified status;
Resolve must select ESCALATE with no proposed edit. Negative scorer examples
must reject lost tags, a changed severity, a missing question, and promotion to
a supported defect. Offline scorer tests do not establish model behavior.

Run the unit suite, lint, Markdown/link and skill-size checks. Record live
Claude evaluation as not run unless actually executed; #494 can use the
scenario with its existing fixture/scorer work. Review and merge the design
before opening the implementation PR from a fork.

## Alternatives and remaining decision

Inferring basis only in Resolve loses reviewer provenance. A fourth severity
confuses impact with evidence. A structured ledger exceeds this issue's scope.
Merging related questions into defects risks claiming evidence for a different
assertion; keeping them separate may produce a little duplication but makes the
handoff auditable.

Maintainers still need to decide whether owner questions should be excluded
from clean-round accounting. This implementation preserves existing behavior
and does not preempt that decision.
