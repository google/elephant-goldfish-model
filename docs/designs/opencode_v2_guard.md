# OpenCode V2 support with a reviewer guard plugin

- **Author:** [@Israel-Kli](https://github.com/Israel-Kli)
- **Status:** Proposal. Maintainer scope approval and design review pending.
- **Date:** 2026-11-30
- **Tracking:** [#282](https://github.com/google/elephant-goldfish-model/issues/282)

## Problem statement

EGM workflows have one orchestrator session, which talks to the user and
writes files, and reviewers, called Goldfish, that each run in a new session
with no parent history and no write access. A review that runs in the
orchestrator's own context is not a Goldfish review. See
[architecture.md](architecture.md) and [harnesses](../harnesses.md).

The merged OpenCode adapter targets CLI 1.18.29 and the V1 interface
([#165](https://github.com/google/elephant-goldfish-model/pull/165)). OpenCode
2.x ("V2") has different configuration, permission, delegation, and plugin
interfaces, and #282 asks for a separate V2 contract with its own evidence.

V2 configuration alone does not produce a Goldfish review. Runs recorded in
#282 found four gaps:

- **Inherited instructions.** Global, project, and nested `AGENTS.md` files
  reach every reviewer, and V2 has no per-agent opt-out. When the injected copy
  was removed, reviewers opened `AGENTS.md` themselves and followed it in 21 of
  45 reviews
  ([run](https://github.com/google/elephant-goldfish-model/issues/282#issuecomment-6779090178)).
- **Paths.** Permission rules match the path as written. In the same run the
  orchestrator read a `.env` file through a symlink without a prompt.
- **Completion.** Nothing checks that a reviewer read its inputs. In a
  maintainer's 2.2.5 run two reviewers skipped a required file and the
  orchestrator went on to synthesis; that report asks to "enforce required-read
  completion"
  ([run](https://github.com/google/elephant-goldfish-model/issues/282#issuecomment-6593746763)).
  A later run accepted a reviewer that returned no text.
- **Timing.** From 2.3.0 a dispatch returns while the reviewer still runs, so
  the orchestrator can write a report before any review exists.

This design adds a V2 output to the existing installer and a server plugin,
the guard, that closes those gaps. The guard is a workaround for controls the
host lacks: each part can be removed when OpenCode offers the matching control.
The V1 adapter does not change.

## Scope

### Goals

- Generate a V2 `opencode.json` beside a complete, hash-recorded EGM bundle.
- Give each reviewer a new child session, the `read` and `glob` tools only,
  and no instructions other than its own prompt, the date, and the environment.
- Deny reviewer reads of `.env` and `.env.*` files (except `.env.example`),
  `AGENTS.md` files, and anything outside
  the project and the bundle, judged on the resolved path.
- Reject a review unless the reviewer read its persona and every required
  file in full and returned text.
- Hold the orchestrator's `write`, `edit`, and `patch` calls until every dispatched
  reviewer is complete.
- Start no reviewer when the guard is not loaded.
- Pin one OpenCode release, and run a scripted native probe against that pin.

### Non-goals

- Changes to the V1 adapter or its acceptance criteria in
  [#146](https://github.com/google/elephant-goldfish-model/issues/146).
- Forked skill content, a generic adapter framework, or changes to OpenCode.
- A support claim. The status stays experimental until the #282 acceptance
  criteria hold.
- Windows, which stays unverified.
- Installation through a `plugins` entry alone, bootstrap worker delegation,
  and global installation
  ([#364](https://github.com/google/elephant-goldfish-model/issues/364)).
- Defense against a hostile local user or process. The guard protects against
  model mistakes and instructions planted in project files. Hard links, a file
  that changes between a check and a read, and plugins that run after the
  guard are not addressed.
- Review quality. The completion check requires text, not good text.

## Existing components and ownership

Workflow behavior stays in `skills/`, `agents/`, and `resources/`. The V1
installer, `adapters/opencode/install.py`, already copies those trees and
writes `installation.json` with a hash of every file. This design reuses that
copy and hash code, and adds a second configuration writer selected by
`--interface v2`, the plugin `adapters/opencode/plugin/index.ts`, the guide
`docs/opencode_v2.md`, and the probe
`tests/integration/opencode_v2_native_probe.py`.

The adapter contributor maintains those files. Maintainers approve scope and
decide when evidence justifies a status change.

## Proposed architecture

### Installer output

`install.py --interface v2 <directory>` writes the bundle, the plugin,
`opencode.json`, and `installation.json`. It changes no global or project
configuration and makes no model request. The user sets the `OPENCODE_CONFIG`
environment variable to the generated `opencode.json`.

The installer checks the destination before it writes anything, as the V1
output does and as [#471](https://github.com/google/elephant-goldfish-model/pull/471)
specified. It refuses:

- a path that exists, including a dangling symlink, so no earlier candidate is
  overwritten;
- a resolved path inside the source tree;
- a resolved path with template or glob characters, because the path enters
  permission rules and prompts;
- a resolved path containing `.env.`, because the `.env.*` read rule would
  then deny every bundle read.

Unit tests cover each refusal.

`opencode.json` defines one agent, `egm`, which is the orchestrator. V2
permission rules are ordered and the last match wins. The first `egm` rule
asks before every action. Later rules allow `read`, `glob`, `grep`, and
`question`; ask again for a `.env` read and for a directory outside the
project; deny the `skill` tool except for `egm-*` skills; and keep `subagent`
on ask.

OpenCode's `grep` does not apply `read` rules, so `egm` can see the contents
of a `.env` file through `grep` without a prompt. The guard does not handle
this; it is an accepted limit, listed under Risks. Reviewers have no `grep`
tool.

The eight reviewer agents are not in the configuration. The installer
generates each definition (description, prompt, and permission rules) from the
persona files in `agents/`, as it does for V1, and writes it into the options
of the plugin entry. The guard registers them when it loads, and a unit test
checks the generated options.

### Guard plugin

The guard is one TypeScript file with no dependencies, loaded by absolute
path. It uses four groups of the OpenCode plugin API (`@opencode/plugin`).

| Interface | What the guard does |
| --- | --- |
| `agent.transform` | Registers the reviewer agents. Without the plugin a dispatch fails with `Unknown agent`. |
| `session` hooks on each model request | For reviewers: keeps the reviewer prompt, date, and environment; drops every other instruction source and every message OpenCode injected; removes every tool but `read` and `glob`. For `egm`: checks each reviewer result that OpenCode delivers. |
| `tool` hooks before and after a call | Validates each dispatch, records a dispatch that failed, and rejects `write`, `edit`, and `patch` from `egm` while a review is open. |
| `permission` hook | Allows a validated dispatch and denies every other one. Denies reviewer reads outside the allowed roots. Changes an allowed `egm` read to ask when the path resolves through a symlink to a `.env` file or outside the project. |

### Dispatch and completion flow

1. `egm` calls the `subagent` tool with a reviewer name and a prompt. The
   canonical skill decides which files that reviewer must read: the target, the
   standards, and any supplied report. `egm` lists them at the end of the prompt
   under `EGM required reads:`, one absolute path per line. The persona, the
   reviewer's own file in `agents/`, is always required; the guard knows its
   path from the installer, so `egm` need not list it. The list is empty when
   the input is in the prompt itself, as in a brainstorm.
2. Before the call runs, the guard rejects a prompt without that block, and a
   listed file that is missing, empty, a `.env` file, an `AGENTS.md` file, or
   outside the project and the bundle. It removes the `sessionID` and
   `background` arguments, so every review is a new child session.
3. The configuration rule for `subagent` is ask. The permission hook turns it
   into allow for a dispatch that passed step 2 and into deny for any other.
   The configuration cannot say deny itself: from 2.4.2 OpenCode hides a denied
   tool from the model.
4. The reviewer runs with the filtered request described above.
5. OpenCode 2.3.0 and later return from the dispatch at once and deliver the
   reviewer's last reply to `egm` afterwards, as a `<background-result>` user
   message. The guard checks the review when that message is about to be sent
   to the model. This is the only completion path: the guard has no check for
   hosts before 2.3.0, where the dispatch returns when the reviewer ends.
6. The check reads the reviewer's session. OpenCode returns a long file in
   pages, and each `read` call that succeeded reports the line range it
   returned. The review passes when the union of those ranges, over all of the
   reviewer's reads of a file, covers line 1 to the last line of the persona
   and of each required file, as the file is at check time, and the last reply
   has text. Otherwise the guard
   replaces the result with `EGM: incomplete review`, the reviewer, and the
   reason.
7. Each dispatch holds `write`, `edit`, and `patch` in its orchestrator session. If the
   same reviewer starts twice, each result releases only its own hold. An
   incomplete result keeps its hold until a retry of that reviewer takes it
   over. Other dispatches still running must finish independently. A session
   that dispatched no reviewer, such as a draft, is never held.

### When a report can be written

`egm` can write a report when every dispatch in its session has a complete
review. A hold is rejected, not asked, so `opencode run --auto` cannot answer
it. The cases where a required review is missing:

| Case | What the guard does | Report |
| --- | --- | --- |
| The guard rejects the dispatch in step 2 | No reviewer starts and no hold is created. `egm` gets the reason and can dispatch again. | Not held by the guard. The canonical skill tells `egm` to stop; see "A missing `subagent` tool" under Risks. |
| The dispatch passes step 2 and the tool call fails | The dispatch becomes incomplete at the next model request. | Held. |
| The reviewer ends in a state other than completed, such as an error or a user interrupt | The result is replaced with `EGM: incomplete review` and the end state. | Held. |
| The reviewer completes without its reads or without text | Step 6. | Held. |
| The reviewer never reports back | The dispatch stays running. | Held for the rest of the session. |
| OpenCode restarts while a review is open | The holds are lost. A late result is still checked and replaced when incomplete. | Not held. |

A held session has two ways forward: a later dispatch of the same reviewer
completes, or `egm` stops and tells the user which reviewer is missing. The
canonical review skill retries a failed reviewer once and then records it
under `Failed Reviewers` in the report. Under the guard that report cannot be
written in the same session. This is a deliberate difference from the
canonical flow while the status is experimental, and the guide states it.

### Human approval gates

The canonical skills own every pause. The ask rules mean OpenCode prompts the
user before `egm` writes, runs a shell command, or reads a `.env` file.
`opencode run --auto` answers every such prompt itself, so it is for test
fixtures only.

## Verification and release gates

### Offline and scripted checks

- `tests/unit/test_opencode_adapter.py` checks the generated configuration,
  the plugin options, and the bundle identity.
- The native probe drives a real OpenCode binary with a local mock provider
  and no model. It refuses a binary whose version is not the pin. Six
  scenarios make 45 checks: a complete review with reviewer attempts on
  `.env`, symlinks, outside files, `AGENTS.md`, `write`, `shell`, and `skill`;
  an incomplete read; an empty reply; a dispatch without required reads; a run
  without the plugin; and a project configuration that widens reviewer rules.

Candidate
[`6c130ae`](https://github.com/Israel-Kli/elephant-goldfish-model/tree/6c130ae)
passes 45 of 45 checks on OpenCode 2.2.6, 2.4.1, 2.4.2, and 2.4.3 (Linux
arm64, 2026-11-30, only the pin changed between runs). The earlier candidate
`559c01f` passed 42 of 42 on 2.2.6, 39 of 42 on 2.4.1, and 12 of 42 on 2.4.2
and 2.4.3; contributors reproduced those results on macOS arm64 and Linux
x86_64 in #282. Candidate
[`2332605`](https://github.com/Israel-Kli/elephant-goldfish-model/tree/2332605)
passes 45 of 45 on 2.4.4 (Linux arm64, 2026-12-03).

Not covered by the probe: a write through `shell`, a restart while a review is
open, a reviewer that never reports back, and a case-insensitive file system
for the current candidate.

### Required reads against the canonical stage

The guard enforces the list `egm` declares; it does not know which files the
stage requires. A checked-in table, `tests/integration/opencode_v2_required_reads.json`,
records for each canonical stage and reviewer the persona and the document
standard the skill assigns, for example `feature-spec-standard` for
`egm-design` in the critic review and no standard for `egm-comprehension`. A
unit test fails when the table and the stage tables in `skills/` differ.

For every live run offered as evidence, a script reads the exported
orchestrator session, takes the `EGM required reads:` block of each dispatch,
and compares it with the table row plus the run's target and supplied reports.
A missing or extra path fails the run. The evidence report lists each
dispatch with its declared reads and the result of the comparison. The probe
runs the same comparison on its scripted dispatches.

### Live evidence so far

- 2.2.6, candidate `559c01f`: one brainstorm with seven reviewers and an
  interactive approval pause
  ([report](https://github.com/google/elephant-goldfish-model/issues/282#issuecomment-7011493397)).
- 2.4.3, candidate `6c130ae` and its parent `d5a0da0`: two brainstorms and one
  feature-spec review of this document, through GitHub Copilot models. Every
  dispatched reviewer reported back before the orchestrator wrote. Approval was
  given in the first message, so these runs do not test the approval pause.
- 2.4.4, candidate `2332605`, Linux arm64, 2026-12-03: three brainstorms with
  seven reviewers each (Claude Sonnet 5.5, Gemini 3.8 Flash, DeepSeek V4.1
  Flash) and one single `egm-design` review with two required files (Gemini
  3.8 Flash). In each run every reviewer read its required files in full and
  reported back before the only write. The runs used `--auto`, and no model
  attempted an early write, so they test neither the approval pause nor the
  write hold.

### Gates before any status change

The #282 acceptance criteria stay open and belong to the implementation
stage. Evidence is recorded in three separate parts, as #471 proposed, and a
pass in one does not stand in for another:

- **Installation.** The EGM source commit, the OpenCode version and platform,
  the destination checks, and the installed file hashes compared with
  `installation.json`.
- **Isolation.** The probe result on the pin, and from live runs the exported
  reviewer sessions: instruction sources, tool inventory, each denied read,
  and the required-read comparison above.
- **Workflow.** Complete interactive brainstorm, draft, and review runs on the
  pin with real human approval pauses, with the model, reviewer starts and
  completions, child traces, and produced artifacts; and a macOS run of the
  final candidate.

Raw traces that may hold private data stay with the person who ran them; the
issue gets a summary. The implementation PR reports these under the PR
template's Verification section.

## Alternatives considered

| Alternative | Decision and rationale |
| --- | --- |
| Rely on V1 configuration converted by OpenCode 2.x | Rejected. It closes none of the four gaps, and #282 asks for a V2 contract. |
| V2 configuration only, with the gaps documented as limits | Rejected as the proposal, kept as the fallback. Rules cannot remove inherited instructions, follow symlinks, or tell whether a review happened, and the 2.2.5 run report asks for required-read enforcement. |
| Ask OpenCode for a per-agent instruction opt-out, resolved-path rules, and a way to await children | Out of scope: #282 excludes changes to OpenCode. Each would let a part of the guard be removed later. |
| A smaller guard: persona read and a non-empty reply only | Rejected. The gap recorded in the 2.2.5 run was a skipped required file other than the persona. |
| A fixed required-read list per reviewer in `installation.json` | Rejected for now. The target and supplied reports differ per task, so only the persona and standards could be fixed. |
| `OPENCODE_DISABLE_PROJECT_CONFIG=1` instead of filtering instructions | Rejected as the only control. It is process-wide, and the global and nested `AGENTS.md` files still load. The guide recommends it in addition for untrusted repositories. |
| Deny `subagent` and grant each dispatch as a session rule | Rejected. This was candidate `559c01f`. From 2.4.2 no reviewer could start. |
| Keep reviewer agents in the configuration | Rejected. With `subagent` set to ask, a reviewer starts without the guard under `--auto`, and without the guard nothing can check that it is loaded. |
| Check the review only when the dispatch returns | Rejected. From 2.3.0 every review looked incomplete. |
| Tell the orchestrator to stop, with no write hold | Rejected as the only control. On 2.4.1 two models wrote a brief after every dispatch returned an incomplete-review notice ([runs](https://github.com/google/elephant-goldfish-model/issues/282#issuecomment-7262747765)). |
| Deny all writes and unlock them after the reviews | Rejected. Draft and resolve workflows write without any reviewer, and a denied tool is hidden from the model. |
| Publish the plugin to npm | Rejected. It adds a dependency and a release channel; the bundled file keeps one hash record. |

## Risks and mitigations

- **Host drift.** OpenCode 2.3.0 and 2.4.2 each broke the earlier candidate.
  The pin is one constant in the installer. To move it, change the constant,
  run the probe on the new release, and record the result. The guard does not
  check the host version when it loads; the guide tells the user to.
- **Experimental host formats.** The guard reads the instruction-source
  metadata, the line range in `read` output, and the `<background-result>`
  message. The probe's marker, coverage, and completion checks fail when one
  of them changes.
- **Write hold limits.** One reviewer that stays incomplete holds report
  writes for the session until it completes on a later dispatch. The state is
  in memory, so a restart clears it. `shell` is not held, because `egm` must
  ask before every shell command. A reviewer that fails twice ends the
  session without a report; see "When a report can be written".
- **The orchestrator chooses the required reads.** The guard checks the list
  it is given. Evidence runs compare that list with the canonical stage; see
  "Required reads against the canonical stage". Outside those runs a wrong
  list is not detected.
- **Orchestrator `grep`.** `grep` ignores `read` rules, so `egm` can read
  `.env` contents through it without a prompt. The V1 orchestrator has the
  same limit. Reviewers cannot: the guard removes every reviewer tool but
  `read` and `glob`.
- **A missing `subagent` tool.** If a later release hides the tool again, only
  the prompt tells the model to stop: on 2.4.2 one of eight models wrote a
  brief without reviewers (same runs as above). The guard cannot refuse that
  write, because it cannot tell a report from a draft, which needs no review.
- **Plugin integrity and rights.** The guard runs in the OpenCode server with
  the user's rights and makes no network calls. `installation.json` records
  its hash, and nothing verifies that hash at load, as with the V1 bundle.
- **Other instruction carriers.** The guard blocks `AGENTS.md`. Other project
  files can carry instructions to a reviewer that reads them.
- **Scale.** The check reads each reviewer session once per result and keeps
  the verdict; cost grows with the number of dispatched reviewers, and
  EGM has eight.

## Rollout and rollback

1. This design PR, `Refs #282`.
2. One implementation PR after the maintainers' `pr-ready` label: the V2
   installer output, the guard, the guide, unit tests, and the probe, built as
   focused commits from the candidate branch.
3. Live evidence for the #282 criteria, recorded in the issue.

The V2 output is selected by a flag and written to its own directory. To
uninstall it, unset the `OPENCODE_CONFIG` variable and remove that directory;
the installer wrote nothing else. If the V2 output proves unsafe or drifts
from OpenCode, revert the implementation PR, which removes only the V2 writer,
the guard, the guide, and their tests, and leaves the V1 adapter as it is
today. Rollback never loosens the user's global OpenCode permissions and never
asks the user to downgrade OpenCode.

## Open decisions and review status

- **Relation to [#471](https://github.com/google/elephant-goldfish-model/pull/471).**
  That draft proposed a configuration-only V2 adapter for the same issue and
  is closed; a maintainer's comparison of both is in
  [#282](https://github.com/google/elephant-goldfish-model/issues/282#issuecomment-7366932941).
  This design takes over its install-destination checks, rollback steps, and
  separate evidence parts. Of the items #282 lists for reconciliation,
  this design handles permission widening by project configuration,
  instruction exclusion, resolved-path checks, new sessions, required-read
  completion, and empty-review rejection. Project configuration still
  outranks `OPENCODE_CONFIG`; the guide covers that with
  `OPENCODE_DISABLE_PROJECT_CONFIG=1`.
- **Pin.** 2.4.4, the latest release on 2026-12-03, and the only supported
  host. Candidate `2332605` passes 45 of 45 probe checks on it (Linux arm64),
  with the live runs listed above. A maintainer's comparison (linked above)
  proposed 2.4.3: on macOS arm64 the scripted checks passed on 2.4.4 and one
  live reviewer stalled after its reads. That stall is not reproduced on
  Linux and not explained; a macOS live run on 2.4.4 is a gate before the
  pin is final, and 2.4.3 is the fallback. The check after a call that 2.2.6
  needs is dropped, as the maintainer review asked, so the guard has one
  completion path and the probe no longer runs on 2.2.6.
- **Level of detail.** Reviewers also asked to move the hook table, the
  version history, and the probe results out of this document. They stay for
  now because #282 asks for a documented interface contract and evidence per
  candidate.
- **Platforms.** Linux and macOS, with Windows unverified.
- **Write hold.** Reject, so `--auto` cannot bypass it.
- **Probe in CI.** Deferred to a later PR. The platform binary is about
  250 MB unpacked.

## Research references

- [#282](https://github.com/google/elephant-goldfish-model/issues/282): scope,
  acceptance criteria, and contributor evidence for each candidate.
- [#146](https://github.com/google/elephant-goldfish-model/issues/146): V1
  tracking and the first V2 probe report.
- [additional-harnesses.md](additional-harnesses.md): the V1 adapter design.
- [OpenCode releases](https://github.com/anomalyco/opencode/releases): 2.3.0
  for background subagents, 2.4.2 for hidden denied tools.
