# Automated issue triage

Status: Proposed. Deterministic topical-label pilot for newly opened issues,
with follow-up requirements for native issue-type writes (#328).
Author: @bevinkatti. Date: 2026-12-07.

## Problem statement

Web issue templates already assign native issue types via frontmatter, but
newly opened issues across all intake paths (web templates, CLI, API, and
maintainer blank issues) arrive without consistent topical labels. This pilot
applies deterministic topical labels using `GITHUB_TOKEN` alone while
preserving human edits, deferring native issue-type writes for untyped intake
until their permissions and credentials are verified.

## Goals

- Add every matching label from the fixed eight-label topical allowlist based
  on the issue title and sanitized body, across all newly opened issues
  including web-template submissions.
- Preserve existing labels and human edits, never removing labels and never
  re-adding a specific label removed by a human.
- Run only on issue creation with least-privilege `GITHUB_TOKEN` permissions
  and no extra secrets.
- Document the requirements needed to add native issue-type writes (`Bug`,
  `Feature`, `Task`) in a follow-up phase.

## Non-goals

- Do not read or write native GitHub issue types in the first pilot (deferred
  to the follow-up phase below).
- Do not call external LLM APIs (such as Gemini) in the first pilot; keep the
  Gemini branch as an evaluation comparison.
- Do not create missing repository labels, edit or reopen issues, retroactively
  classify the backlog, or run on PRs, edits, or reopenings.
- Do not modify maintainer gate labels (`design-ready`, `pr-ready`), other
  automation-managed labels, or existing issue templates.

## Scope

This specification covers `.github/workflows/issue-triage.yml` and its Stage 2
unit and fixture tests for the label-only pilot. It does not alter PR routing,
native issue types, or core EGM skills. The closed topical allowlist is `ci`,
`tests`, `deps`, `docs`, `site`, `harness`, `isolation`, and `release`. Labels
managed by other automation (`design-needed`, `triage: passed`), the legacy
`advisory: design-doc-suggested` label stripped by the PR scope advisory
workflow, and maintainer merge gates (`design-ready`, `pr-ready`) are never
candidates.

## Trigger, concurrency, and permissions

- **Event trigger**: Run on `issues` with `types: [opened]`, with
  `github.event.issue.pull_request == null` as a defensive guard.
- **Concurrency**: Group by
  `${{ github.workflow }}-${{ github.event.issue.number }}` with
  `cancel-in-progress: false` so manual reruns or closely spaced runs serialize
  and reread current state before writing.
- **Least privilege**: Set workflow-level `permissions: {}` and job-level
  `issues: write` on the `actions/github-script` job. The pilot uses
  `GITHUB_TOKEN` only and requires no repository secrets.

## Intake paths and classification

The web templates (`bug_report.md`, `feature_proposal.md`, `task.md`) declare
native `type:` frontmatter but no topical labels. Blank issues are hidden from
users without write access, while maintainers, CLI, and API callers can open
untyped issues. The pilot evaluates topical labels identically across all
intake paths and leaves native issue types untouched.

Sanitize the issue body once before matching by stripping HTML comments and
fenced code blocks; keep the title as supplied. Evaluate each allowlisted
label's regex independently against the title and sanitized body, selecting
every matching label present in the repository catalog. Multiple labels may
match one issue; if none match, leave the issue unlabeled.

| Target | Selection rule | Preservation guard |
| :--- | :--- | :--- |
| Topical labels (`ci`, `tests`, `deps`, `docs`, `site`, `harness`, `isolation`, `release`) on every newly opened issue | Independently evaluate each domain regex against the title and sanitized body; add every matching label present in the repository catalog. | Never remove labels. Apply `UNLABELED_EVENT` guards per candidate label: skip any label already present or previously removed by a non-`Bot` actor (or unavailable/deleted actor) without blocking other eligible labels. |

Because a human can edit labels while the workflow is queued, query current
labels and `UNLABELED_EVENT` timeline items immediately before writing. Apply
the removal guard strictly **per candidate label** rather than as a blanket
block: if a human removed label `X`, suppress re-adding `X` while still adding
other eligible matching labels. A human actor is any account whose GraphQL
actor type is not `Bot` (`__typename !== 'Bot'`, never inferred from display
names); if the actor is unavailable or deleted, preserve the removal.

## Workflow architecture and API use

Keep the triage logic inline in `.github/workflows/issue-triage.yml` under a
SHA-pinned `actions/github-script` step, following the checkout-free pattern in
`.github/workflows/pr-scope-advisory.yml` without `contents: read`.

Under `GITHUB_TOKEN`, read current issue fields (title, body, current labels),
`UNLABELED_EVENT` timeline items, and the repository label catalog. Filter
candidate labels individually to drop labels missing from the catalog, already
present on the issue, or previously removed by a human actor, then add all
remaining eligible labels in one batched REST `issues.addLabels` call. Do not
perform native issue-type reads or mutations in the pilot.

Expected skips (no topical rule matches, or filtering out already-present,
catalog-unavailable, and human-suppressed labels leaves no eligible candidates
to add) complete successfully. Unavailable, already-present, or
human-suppressed labels are skipped individually and must not prevent other
eligible candidate labels from being added.

Unrecovered authentication or permission failures, 5xx responses, rate limits,
incomplete pagination, and rejected writes are runtime errors: log the failure
and fail the workflow job.

## Requirements for native issue-type writes

Automating native GitHub issue types (`Bug`, `Feature`, `Task`) is deferred
past the label-only pilot and requires the following gates before
implementation:

- **Intake and classification**: Target untyped CLI, API, and maintainer blank
  issues only; skip already-typed issues (including web-template submissions).
  Reuse the sanitized body to match canonical template-heading combinations
  first (`Expected Behavior` + `Actual Behavior` for `Bug`;
  `Problem Statement & Motivation` + `Proposed Scope (Goals vs. Non-Goals)` for
  `Feature`; `Objective` + `Completion Criteria` for `Task`), ignoring generic
  headings like `## Scope` and abstaining on multi-template matches. Cover
  heading pairs with fixtures so template edits stay in sync. Run keyword
  fallback only when zero template combinations match, assigning a type only on
  a single unambiguous match; type ambiguity must never block topical labeling.
- **Decoupled GraphQL reads and mutations**: Keep the `GITHUB_TOKEN` base query
  free of `issueType` fields. Perform a separate, isolated read under the
  native-type credential to check if a type is set; if already typed, skip
  catalog reads, timeline reads, and mutations. For untyped issues, read
  `repository.issueTypes`, check `ISSUE_TYPE_REMOVED_EVENT` and
  `ISSUE_TYPE_CHANGED_EVENT` with the same human-actor guard, and mutate via
  `updateIssueIssueType` (`UpdateIssueIssueTypeInput` with `issueId` and
  `issueTypeId`). Keep native-type errors isolated from topical labeling with
  no reread of base issue fields.
- **Live permission gate**: `GITHUB_TOKEN` (`issues: write`) is unverified for
  organization-backed native issue types, and offline mocks cannot prove live
  support. Before rollout, run a live check in an organization-owned test
  repository (never on a production issue) covering type catalog reads,
  `ISSUE_TYPE_REMOVED_EVENT`, `ISSUE_TYPE_CHANGED_EVENT`, `UNLABELED_EVENT`,
  `updateIssueIssueType`, and `issues.addLabels`.
- **Scoped fallback credential**: Keep `GITHUB_TOKEN` for topical labels and as
  the default for native types. Introduce a narrowly scoped native-type
  credential **only after** the live check establishes that `GITHUB_TOKEN`
  lacks required permissions; never reuse `EGM_TRIAGE_BOT_TOKEN` from
  `.github/workflows/pr-triage-review.yml`. Workflow-declared `permissions`
  apply only to `GITHUB_TOKEN`; scope any fallback credential independently to
  the required repository access. Prefer a short-lived GitHub App installation
  token (`Bot` attribution) over a static `EGM_ISSUE_TRIAGE_BOT_TOKEN` (user
  attribution), with documented ownership and rotation policy. When a fallback
  credential is configured, retry a native-type operation with `GITHUB_TOKEN`
  only if that fallback credential returns HTTP 401 for an authentication or
  expiry error (never for rate limits); on a recovered retry, emit
  `core.warning`, latch `GITHUB_TOKEN` for the remainder of the run, and treat
  the operation as recovered.
- **Partial-failure isolation**: Attempt type and label stages independently
  and preserve successful writes. Expected skips (already typed, native types
  unavailable on user-owned repositories or an empty repository issue-type
  catalog, human override, ambiguous signals) succeed; unrecovered runtime
  errors in either stage fail the job at the end without undoing writes from
  the other stage.

## Alternatives considered

| Alternative | Evaluation |
| :--- | :--- |
| Deterministic topical-label rules (pilot) | Auditable, offline-testable, and runs with `GITHUB_TOKEN` alone. Sanitization, a closed allowlist, abstention on ambiguity, and fixtures bound regex errors. |
| Gemini classification (`feat/328-gemini-triage`, modeled on `pr-triage-review.yml`) | Kept as an evaluation comparison. One bounded, tool-free Gemini call separates reads from writes and validates against the allowlist, but adds an API credential, latency, token cost, variance, and unverified live quality/cost. Revisit only if evaluation shows a material accuracy gain over the pilot. |
| Include native issue types in the first pilot | Covers untyped CLI/API/blank issues sooner, but blocks rollout on unverified org-level permissions, potential secret management, and template coupling. Deferring yields a smaller, reviewable Stage 2 PR. |
| Structured YAML issue forms | Sets native types on web submissions, but alters reporter UX and still leaves CLI/API intake outside web forms. |
| Native `type:` frontmatter only | Already classifies web templates with zero automation, but leaves CLI/API issues untyped and applies no topical labels. |

## Risks and limits

- **Heuristic errors**: Regex rules can miss phrasing or match incidental text;
  body sanitization, the closed allowlist, leaving ambiguous issues unlabeled,
  and per-label fixtures bound the blast radius.
- **Concurrent human edits**: Concurrency, state rereads, and per-label
  `UNLABELED_EVENT` guards reduce races, though separate API calls are not
  transactional.
- **API limits**: Issue bursts consume Actions capacity and API quota; query
  only required fields/events and fail visibly on rate-limit or pagination
  errors rather than applying partial results.

## Verification and rollout

- **Planned offline checks (Stage 2 pilot)**: Run the workflow script against
  mock GraphQL/REST APIs in `tests/issue_triage.cjs` plus static assertions in
  `tests/unit/test_issue_triage.py`. Cover body sanitization, all eight topical
  domains, additive multi-label matching, leaving ambiguous issues unlabeled,
  existing-label preservation, individual skipping of missing/renamed catalog
  labels, single batched `issues.addLabels` writes, closed-allowlist
  enforcement, per-label `UNLABELED_EVENT` human guards (including unavailable
  or deleted actors), expected skips succeeding, and runtime errors failing the
  job.
- **Follow-up native-type gate (deferred)**: Live verification of native-type
  reads, mutations, and any fallback credential in an org-owned test repo is
  required only before implementing the native-type follow-up and does not
  block the pilot.
- **Rollout gate**: Merge Stage 1 (`#467`) after `#328` receives
  `design-ready`; update and review Stage 2 (`#334`) for the label-only pilot
  after `#467` merges and `#328` receives `pr-ready`.