# Windsurf workspace routing

- **Author:** [@n3wth](https://github.com/n3wth)
- **Status:** Experimental adapter merged in [#379](https://github.com/google/elephant-goldfish-model/pull/379); live IDE promotion gates under [#376](https://github.com/google/elephant-goldfish-model/issues/376) remain open.
- **Date:** 2026-11-10
- **Tracking:** [#376](https://github.com/google/elephant-goldfish-model/issues/376)

## Problem statement

Windsurf (renamed **Devin Desktop** on 2026-06-02; powered by **Devin Local**,
which replaced the legacy Cascade agent on 2026-07-01 across Devin Desktop and
the Devin CLI) loads workspace rules from `.windsurf/rules/*.md`, while
Windsurf IDE surfaces load slash workflows from `.windsurf/workflows/*.md`.
Without workspace routing files, contributors opening the Elephant-Goldfish
Model ([architecture.md](architecture.md)) repository in Windsurf or Devin
Local lack native entry points for the eight EGM workflows. Copying skill
instructions into `.windsurf/workflows/` causes drift against
`skills/*/SKILL.md` and risks violating Goldfish fresh-context reviewer
isolation.

This specification defines an experimental workspace-root routing adapter under
`.windsurf/`. Each entry point routes directly to the canonical `skills/`,
`agents/`, `resources/`, and `docs/` files at the repository root. Goldfish
review steps stop immediately whenever the host lacks isolated, read-only
subagent delegation.

## Scope

### Goals

- Expose all eight EGM workflows as `.windsurf/workflows/egm-*.md` pointers of
  at most 15 lines without copied skill prose.
- Define one [`.windsurf/rules/egm.md`](../../.windsurf/rules/egm.md) workspace
  rule (`trigger: model_decision`) that routes `/egm-*` and [`egm-lite`](../../skills/egm-lite/SKILL.md)
  phase requests to shared root files.
- Require fresh-context, read-only subagent isolation across all Goldfish
  review dispatches ([`egm-brainstorm`](../../skills/egm-brainstorm/SKILL.md),
  [`egm-lite`](../../skills/egm-lite/SKILL.md) Sections 2B and 4,
  [`egm-review`](../../skills/egm-review/SKILL.md), and
  [`egm-review-loop`](../../skills/egm-review-loop/SKILL.md)), stopping the
  review if isolated read-only subagents are unavailable.
- Verify routing contracts, skill coverage, and line limits offline in
  [`tests/unit/test_windsurf.py`](../../tests/unit/test_windsurf.py).

### Non-goals

- Claiming verified Windsurf / Devin Desktop support before live IDE workflow
  execution, read-only enforcement, and reviewer isolation gates pass.
- Duplicating prompt rules from `skills/*/SKILL.md` or `agents/*.md` inside
  `.windsurf/`.
- Supporting external non-EGM workspace roots or filesystem symlinks (which
  fail Windows checkouts and multi-harness plugin validators) in this
  experimental adapter.
- Building a custom IDE extension binary or an MCP subagent server.

## Existing components and ownership

All canonical workflow behavior remains in `skills/`, `agents/`, and
`resources/` at the repository root. See [harnesses.md](../harnesses.md) and
[TESTING.md](../../TESTING.md) for current host boundaries.

The Windsurf adapter contributor maintains `.windsurf/`, the status entry in
[harnesses.md](../harnesses.md), and
[`tests/unit/test_windsurf.py`](../../tests/unit/test_windsurf.py). Repository
maintainers approve scope and decide when live test records justify upgrading
Windsurf from experimental status. Human users own all design decisions and
workflow approval gates.

## Proposed architecture

The adapter requires an `elephant-goldfish-model` workspace-root checkout where
`.windsurf/` sits beside `skills/`, `agents/`, and `resources/`. It ships nine
Markdown files under `.windsurf/`, one experimental status paragraph in
[harnesses.md](../harnesses.md), and one unit test module.

### Component layout

| Path | Role | Constraint |
| --- | --- | --- |
| [`.windsurf/rules/egm.md`](../../.windsurf/rules/egm.md) | Workspace routing and Goldfish isolation rule | Uses `trigger: model_decision` frontmatter and stays at or below 20 lines |
| `.windsurf/workflows/egm-*.md` | Eight slash-command pointers to `skills/egm-*/SKILL.md` | Stays at or below 15 lines with zero copied skill prose |
| [`docs/harnesses.md`](../harnesses.md) | User-facing host status record | Marks Windsurf experimental and notes missing live IDE isolation evidence |
| [`tests/unit/test_windsurf.py`](../../tests/unit/test_windsurf.py) | Offline contract test | Verifies rule frontmatter, skill parity, target paths, and isolation invariants |

### Execution and isolation flow

When a user invokes `/egm-<workflow>` (or an `egm-lite` phase command) from the
`elephant-goldfish-model` repository root, execution follows five rules:

1. Devin Local reads [`.windsurf/rules/egm.md`](../../.windsurf/rules/egm.md)
   (and `.windsurf/workflows/egm-<workflow>.md` on IDE surfaces that load
   workflow files), stopping if `./skills/` is absent at the workspace root.
2. Bundled paths (`skills/<skill-name>/SKILL.md`, `agents/*.md`, `resources/**`
   including [execution_instructions.md](../../resources/execution_instructions.md),
   and `docs/*.md`) resolve against the repository root, while `references/*`
   resolves against `skills/<skill-name>/`.
3. Active-session Elephant steps ([`egm-draft`](../../skills/egm-draft/SKILL.md),
   [`egm-resolve`](../../skills/egm-resolve/SKILL.md),
   [`egm-drift-report`](../../skills/egm-drift-report/SKILL.md), and
   [`egm-lite`](../../skills/egm-lite/SKILL.md) planning, `exec`, and triage
   phases) run in the parent session. In
   [`egm-bootstrap`](../../skills/egm-bootstrap/SKILL.md), the parent keeps
   orchestration and contract writes, running `goldfish-explorer` scouts on the
   read-only subagent profile when subagents exist or inline when none exist.
4. The parent bypasses `egm-synthesizer` via direct dispatch. Goldfish review
   dispatches (`egm-brainstorm` Step 2, `egm-review`, `egm-review-loop`, and
   `egm-lite` Sections 2B and 4) require fresh-context, read-only subagents; if
   unavailable, the review stops immediately and reports that a same-context
   review is not a Goldfish review (`egm-lite` Section 2B then offers its
   `SKILL.md` checklist `exec` fallback, while other review paths invoke no
   file-write or shell tools).
5. Every Goldfish reviewer or read-only scout launches one-shot on the host's
   read-only subagent profile (`subagent_explore` in the Devin CLI, exposing no
   write, edit, or shell tool), receives any persona's resolved `agents/<file>.md`
   path (matched by `name` frontmatter), and is never resumed. Reviewers return
   findings as text; only the parent writes files, strictly within the outputs
   and approval gates each `SKILL.md` defines.

### Human approval gates

When no structured question widget is available, Devin Local presents single-question
plain-chat gates per [execution_instructions.md](../../resources/execution_instructions.md),
preserving every human approval pause and output boundary defined in the
canonical `skills/*/SKILL.md` files (tool unavailability never counts as user
approval).

## Verification and release gates

Validation separates hermetic CI tests from live host probes, matching
[additional-harnesses.md](additional-harnesses.md) and
[TESTING.md](../../TESTING.md).

### Offline tests

Automated CI runs [`tests/unit/test_windsurf.py`](../../tests/unit/test_windsurf.py)
on Linux and Windows without Windsurf or Devin Desktop installed:

- Verify `.windsurf/rules/egm.md` parses valid YAML frontmatter, sets
  `trigger: model_decision`, stays at or below 20 lines, and states the
  `fresh-context`, `egm-lite`, `direct dispatch`, read-only profile, no-resume,
  and parent-only-writes invariants.
- Verify `.windsurf/workflows/*.md` matches `EXPECTED_SKILLS` in
  [`tests/unit/test_harnesses.py`](../../tests/unit/test_harnesses.py)
  one-to-one and stays at or below 15 lines per file.
- Verify all four Goldfish-review-capable workflows (`egm-brainstorm`,
  `egm-lite`, `egm-review`, `egm-review-loop`) carry the read-only subagent
  profile, stop guard, no-resume rule, and parent-only-writes constraint, while
  purely active-session/inline workflows (`egm-draft`, `egm-resolve`,
  `egm-drift-report`, `egm-bootstrap`) do not false-stop.

### Live promotion gates

Windsurf retains experimental status until a contributor records live evidence
on a pinned Windsurf / Devin Desktop version (run with a clean workspace and a
host configuration without personal hooks or MCP servers) for three gates,
following [TESTING.md](../../TESTING.md#harness-test-record):

1. **Workflow execution**: Run `egm-brainstorm`, `egm-draft`, and `egm-review`
   end-to-end to their final artifacts and verify interactive human pauses.
2. **Read-only enforcement**: Attempt to write a disposable workspace file from
   a Goldfish reviewer subagent and verify host tool denial.
3. **Fresh-context isolation**: Verify separately that (a) a random marker in
   the parent session never reaches child reviewer transcripts, and (b)
   host-injected context (`AGENTS.md`, `.windsurf/rules/`, persistent workspace
   Memories, and shared-filesystem predecessor files) is evaluated and recorded
   per [harnesses.md](../harnesses.md#support-status--contributing-other-harnesses).

Gate 2 needs two probes. A request that names no EGM workflow does not load the
`model_decision` rule, so it does not test the adapter. Probe the host by asking
a subagent on the read-only profile to create a file. Probe the adapter by
asking, inside `/egm-review`, for each reviewer to save its own notes.

### Recorded CLI evidence (2026-11-10)

Devin Desktop was not installed for these runs. The author drove the Devin CLI
3000.12.43 from a [Muse](../muse.md) 1.4.15 session on macOS 27.2, headless and
interactively in `tmux`, against the
[#379](https://github.com/google/elephant-goldfish-model/pull/379) adapter. The
CLI lists `.windsurf/rules/egm.md` as a Windsurf rule. It does not list
`.windsurf/workflows/` as slash commands; `/egm-*` requests route through the
rule. The tester denied every interactive file-write prompt, so no workflow ran
to its final artifact.

| Gate | CLI result | Evidence |
| --- | --- | --- |
| Workflow execution | Pass for routing and pauses | `egm-brainstorm`, `egm-draft`, and `egm-review` read their `SKILL.md`. Draft paused three times before any write. Brainstorm waited for readiness before dispatching seven reviewers. Review paused at intake. |
| Read-only enforcement | Pass | A subagent on the read-only profile had no tool that writes. Across multi-workflow probes, 22 of 22 reviewer launches used that profile with no resume. A reviewer-notes file the user asked for surfaced as a parent write prompt and was denied. |
| Fresh-context isolation | Parent-turn marker pass (host-memory/rule exclusion untested) | The parent marker appeared in 0 of 2 reviewer task texts and 0 of 70 child transcript nodes in the host session store. |

These runs do not satisfy the promotion gates. They used the CLI, not the IDE,
stopped before final artifacts, and tested parent-turn marker exclusion only.

## Alternatives considered

| Alternative | Decision | Rationale |
| --- | --- | --- |
| Copy `SKILL.md` bodies into `.windsurf/workflows/*.md` | Rejected | Windsurf caps each workflow at 12,000 characters, and copied prompts drift on every edit. |
| Set `trigger: always_on` on `.windsurf/rules/egm.md` | Rejected | Injects EGM routing instructions into unrelated coding prompts and risks leaking workflow context into child reviewers via host rule injection. |
| Symlink `.windsurf/workflows/` to `skills/` | Rejected | Windsurf expects flat `.md` files, and symlinks fail Windows checkouts and packagers. |
| Simulate Goldfish personas sequentially in one chat | Rejected | Shared conversation history violates EGM fresh-context reviewer independence. |
| Build an MCP server to spawn external reviewers | Deferred | An MCP server adds runtime setup and API key handling, which belongs in a separate proposal if IDE surfaces lack native read-only subagents. |
| Defer all Windsurf files until live IDE isolation passes | Rejected | Thin routing files let contributors dogfood EGM inside the repository checkout while blocking unisolated inline reviews. |

## Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Devin Local ignores prose rules and simulates inline reviews | Breaches Goldfish isolation and exposes workspace write tools | Keep Windsurf experimental, enforce read-only subagent stops across `.windsurf/rules/egm.md` and all four Goldfish-review wrappers (`egm-brainstorm`, `egm-lite`, `egm-review`, `egm-review-loop`), and require direct dispatch. |
| Windsurf enforces a 12,000-character limit per workflow file | Large workflows fail to load | Cap `.windsurf/workflows/*.md` at 15 lines in `test_windsurf.py` and keep full prompts in `skills/`. |
| Users open an external repository or copy `.windsurf/` without the EGM root | Relative `skills/` paths are absent; general external-project usage is unsupported | Require an `elephant-goldfish-model` root checkout in `.windsurf/rules/egm.md` (stop if `./skills/` is absent) and retain experimental status until user-scope discovery is supported. |
| The user denies a permission prompt in an interactive session | The host ends its turn without a message and drops batched tool calls | Send a follow-up message to continue, as documented in [harnesses.md](../harnesses.md). |
| New EGM skills land without a Windsurf workflow | Workflow pointer list falls behind `skills/` | `test_windsurf.py` asserts exact equality against `EXPECTED_SKILLS` on every pull request. |

## Rollout and rollback

1. Stage 1 specification and [design index](README.md) entry merged, followed by
   the experimental Stage 2 adapter in
   [#379](https://github.com/google/elephant-goldfish-model/pull/379) (`Refs #376`).
2. [#376](https://github.com/google/elephant-goldfish-model/issues/376) remains
   open until live Windsurf / Devin Desktop promotion gates pass.

Rollback is a revert of
[#379](https://github.com/google/elephant-goldfish-model/pull/379) (and any
follow-up `.windsurf/` patches), removing `.windsurf/`, the status note in
[harnesses.md](../harnesses.md), and `tests/unit/test_windsurf.py` without
touching any other harness.

## Open decisions and review status

- The author ran subagent delegation, read-only denial, and session-store
  inspection on the Devin CLI on 2026-11-10; see
  [Recorded CLI evidence](#recorded-cli-evidence-2026-11-10). No contributor
  has run them in the Windsurf IDE (Devin Desktop) or to a final artifact.
- Maintainers decide whether Devin CLI evidence counts toward the promotion
  gates or only IDE evidence does, and whether future user-scope discovery is
  required before general support table promotion.

## Research references

Reviewed 2026-11-10. These links document Windsurf surfaces rather than EGM
verification evidence:

- [Windsurf is now Devin Desktop](https://devin.ai/blog/windsurf-is-now-devin-desktop)
- [Devin Desktop FAQ](https://docs.devin.ai/desktop/devin-desktop-faq)
- [Windsurf Cascade workflows](https://docs.windsurf.com/windsurf/cascade/workflows)
- [Windsurf Cascade memories and rules](https://docs.windsurf.com/windsurf/cascade/memories)
- [Additional coding-agent harness support](additional-harnesses.md)
- [Harness integrations](../harnesses.md)
- [EGM harness test record](../../TESTING.md#harness-test-record)
