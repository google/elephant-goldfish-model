# Harnesses

EGM is one set of skills and personas. This repository serves as the
plugin source for each supported harness. No harness gets a fork of the skill
text.

## Install

This section lists each host with install steps, its native commands, and its
known limits. The README quickstart, the [website install page](https://egm.dev/install)
(`docs/site/install.md`), and the homepage (`site/src/components/Home.astro`)
show the common commands. The [Claude Code](claude.md), [Codex](codex.md), and
Muse (`docs/muse.md`) guides also show host-specific commands. Change commands here
first, then update the affected copies. `tests/unit/test_install_docs.py` checks
that each copy matches the table below.

| Harness | Install |
| --- | --- |
| ChatGPT (web or desktop) | Open the [EGM plugin page](https://chatgpt.com/plugins/plugins_6aeb90f47ec88191a3c107e01d3eb357) and select **Install**. See [packaging](codex.md#test-a-local-package) for local testing. |
| Codex desktop | Open the [EGM plugin page](https://chatgpt.com/plugins/plugins_6aeb90f47ec88191a3c107e01d3eb357) and select **Install**. |
| Antigravity CLI | `agy plugin install https://github.com/google/elephant-goldfish-model` |
| Antigravity App | Run `/plugin` or see [installation instructions](#antigravity-app-and-antigravity-for-ides) |
| Antigravity for IDEs | Run `/plugin` or see [installation instructions](#antigravity-app-and-antigravity-for-ides) |
| Antigravity IDE (standalone) | Not supported; see [installation instructions](#antigravity-app-and-antigravity-for-ides) |
| Claude Code | `claude plugin marketplace add google/elephant-goldfish-model && claude plugin install egm@egm` |
| Claude Cowork | Install from claude.ai/plugins or the Cowork plugin panel via marketplace `google/elephant-goldfish-model` |
| Codex CLI | `codex plugin marketplace add google/elephant-goldfish-model && codex plugin add egm@egm` |
| ChatGPT workspace import | Admin > Plugins > Add > Import marketplace, repo URL `https://github.com/google/elephant-goldfish-model`, path `.agents/plugins`; cloud review limits still apply |
| omp | `omp plugin marketplace add google/elephant-goldfish-model && omp plugin install egm@egm` |
| Muse | `git clone https://github.com/google/elephant-goldfish-model.git && muse plugins install ./elephant-goldfish-model --scope user && muse plugins approve egm` |
| ZCode | Reported, not independently tested: Settings > Plugin Management > Discover > `+`, enter `google/elephant-goldfish-model` (#368 also mentions the full repository URL; which form ZCode requires is unconfirmed), then Get |

Install the whole plugin. Skill-only installers that copy `skills/` alone
break EGM, because the skills read `agents/`, `resources/formats/`, and
`resources/document_standards/` at run time.

### Antigravity App and Antigravity for IDEs

- **Antigravity App**: Run `/plugin`, ask the agent `Install https://github.com/google/elephant-goldfish-model`, or manually install into `~/.gemini/config/plugins/egm/` using the commands below.
- **Antigravity for IDEs (Extension for Visual Studio Code)**: Run `/plugin`, ask the agent `Install https://github.com/google/elephant-goldfish-model`, or manually install into `~/.gemini/config/plugins/egm/` using the commands below.
- **Antigravity IDE (Standalone)**: Not supported at this time. Although the plugin and skills load from `~/.gemini/config/plugins/egm/`, standalone Antigravity IDE (tested on macOS and Linux) does not expose the fresh-context subagent tool (`invoke_subagent`) required for Goldfish reviews (`/egm-brainstorm` and `/egm-review`).

The Antigravity App and Antigravity for IDEs share the global plugin directory
`~/.gemini/config/plugins/<name>/`. For a fresh manual installation without the
`agy` CLI, copy the full runtime bundle into `~/.gemini/config/plugins/egm/`
(copying into an existing plugin directory can leave obsolete files behind, so
remove `~/.gemini/config/plugins/egm` first when updating):

```sh
git clone https://github.com/google/elephant-goldfish-model.git
cd elephant-goldfish-model
mkdir -p ~/.gemini/config/plugins/egm
cp -R plugin.json README.md LICENSE skills agents resources docs assets ~/.gemini/config/plugins/egm/
```

Reload the window (or restart the Antigravity App), then confirm that `egm`
appears in the plugin list and that its skills (`egm-brainstorm`, `egm-draft`,
`egm-review`) are available. The command form for these skills in the
Antigravity App and Antigravity for IDEs has not been verified.

In Antigravity CLI (`agy`), plugin-bundled subagents in `agents/*.md` run with
default read-only tools because canonical EGM personas omit host-specific tool
declarations. Consequently, `egm-synthesizer` and
`egm-bootstrap-orchestrator` lack `invoke_subagent` and `write_file`. Skills
running on Antigravity should use direct parallel dispatch of reviewers from
the root agent instead of delegating to `egm-synthesizer`.
For `egm-bootstrap` on `agy`, use sequential execution so the root agent can
dispatch scouts and write the contracts itself.

## Manifests

Root `plugin.json` is the canonical source for plugin identity, version,
description, and publisher metadata. It follows the portable Agent Plugins
1.0.0 format; the `$schema` key is omitted because omp routes manifests that
declare it to a strict validator that rejects `disable-model-invocation`.
Update shared values there first, then update the compatibility
manifests; unit tests reject metadata drift. Keep platform-specific fields in
their existing manifests until installation tests justify removing them.

Marketplace files are discovery catalogs pointing to this package, not copies
of its skills. In particular, `.agents/plugins/` contains the Codex catalog,
while `agents/` contains reviewer personas. All hosts share the same `skills/`,
`agents/`, and `resources/` content (including `resources/document_standards/`
and `resources/formats/`).

| Harness | Manifest | Skills | Subagents |
| --- | --- | --- | --- |
| Antigravity | `plugin.json` | `skills/` (default) | `agents/` (default) |
| Claude Code | `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` | `skills/` (default) | Claude adapters and orchestrators listed in `plugin.json` `agents` |
| Claude Cowork | `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` | `skills/` (default) | Subagents run inside Cowork; hooks n/a |
| Codex | `.codex-plugin/plugin.json`, `.agents/plugins/marketplace.json` | `skills` path | Not shipped; general-purpose subagent reads the persona file |
| ChatGPT | `plugin.json`, `.codex-plugin/plugin.json`; `.agents/plugins/marketplace.json` for workspace import | `skills` path | Detect native tools in the current session; general-purpose agent reads the persona |
| omp | `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` (Claude-compatible fallback) | `skills/` (default) | Personas from `agents/`/`.claude-plugin/agents/` register as native `task` agents |
| Muse | `.claude-plugin/plugin.json` (Claude-compatible fallback) | `skills/` (default) | 10 adapters import as agents; tool projections unsupported |
| ZCode | `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` (Claude-compatible fallback, reported) | `skills/` (default) | Reported: 10 agents register as named subagent types; adapter source (`agents/` or `.claude-plugin/agents/`), tool and isolation enforcement unverified |

Persona prompts live in `agents/`, the directory Antigravity
scans for subagents. Each persona has `name` and `description` frontmatter, so
harnesses that load `agents/*.md` register them as named subagents
(`egm-design`, `egm-zoom-out`, and so on).

When you add a reviewer persona, add a Claude adapter under
`.claude-plugin/agents/` and list it in `.claude-plugin/plugin.json`.
The adapter reads the shared persona and sets Claude's read-only tools and
context isolation. This avoids imposing Claude tool names on other hosts.
In Claude Code, `/plugin` > Errors will report that the default `agents/` folder is ignored because the manifest sets `"agents"`; this warning is expected and harmless (see [Claude integration](claude.md#claude-code-warning-default-agents-folder-is-ignored)).

## Delegation

Skills say "spawn a subagent" and name a persona. Each harness maps that
phrase to its own tool:

| Harness | Subagent tool | Named personas | Nesting |
| --- | --- | --- | --- |
| Antigravity CLI (`agy`) | `invoke_subagent` | Yes | EGM plugin personas require direct dispatch |
| Claude Code | Agent (Task) tool | Yes | Up to 3 levels by default |
| Claude Cowork | Cowork subagents | Yes | Subagents run inside Cowork |
| Codex | Native spawn/wait tools; inspect the available schema | No | Detect at runtime; direct dispatch fallback |
| ChatGPT | Native spawn/wait tools when exposed by the current Work session | No | Detect at runtime; direct dispatch fallback |
| omp | `task` tool | Yes | Yes |
| Muse | Native subagents; inspect the available schema | Named spawn rejected in 1.4.14; general-purpose fallback verified | Detect at runtime; direct dispatch fallback |

Where a harness has no named persona, the skill spawns a general-purpose
subagent and tells it to read `agents/<file>.md` first. If a harness cannot
nest subagents, use direct dispatch instead of the synthesizer. Skills resolve
format modules from `resources/formats/` and run any optional `openspec` CLI
commands strictly in the parent Elephant session, keeping reviewer subagents
read-only and format-agnostic.

A Goldfish review needs a fresh context. If a harness has no subagent tool,
the review skills stop instead of running in the same context. Check actual
tool availability rather than inferring it from the product name. This applies
to standalone Antigravity IDE and to ChatGPT modes that do not expose native
fresh-context delegation.

Fresh conversation context does not mean that the host omits its instruction
files. Codex's `fork_context: false` and `fork_turns: "none"` isolate parent
turns; they do not establish that project or user instructions are excluded.
Keep stable workspace conventions in instruction files. State review
assumptions that the Goldfish must challenge as explicit review criteria.

## Reviewer Tools

The Goldfish reviewer personas tell the reviewer not to modify the
workspace. Some hosts also limit the reviewer's tools. On prompt-only hosts, no
tool limit from EGM applies, so a reviewer can use whatever tools the session
allows.

| Harness | Reviewer read-only |
| --- | --- |
| Antigravity | Prompt only: the shared personas in `agents/` set no `tools` list |
| Claude Code | Host-enforced: reviewer adapters allow only `Read`, `Grep`, and `Glob` (see [reviewer isolation](claude.md#reviewer-isolation)) |
| Claude Cowork | Unverified: Cowork uses the same adapters, but their tool limits are not verified there (see [Claude Cowork](claude.md#claude-cowork)) |
| Codex | Prompt only: a general-purpose subagent reads the persona |
| ChatGPT | Prompt only: a general-purpose agent reads the persona |
| omp | Unverified: the personas register as native `task` agents, but whether omp limits their tools the way the Claude adapters do is unverified ([#186](https://github.com/google/elephant-goldfish-model/issues/186)) |
| Muse | Prompt only: agent tool projections are unsupported (see the [Muse guide](https://github.com/google/elephant-goldfish-model/blob/main/docs/muse.md#fresh-context-reviewers)) |
| ZCode | Unverified: the report says the ten agents register as named subagent types, but whether ZCode limits their tools is unverified ([#368](https://github.com/google/elephant-goldfish-model/issues/368)) |

The table covers the built-in reviewer personas. On these hosts, reviewers that
`egm-lite` starts, `egm-review-loop` reviewers loaded from a custom path, and
any reviewer started as a general-purpose subagent instead of its registered
type run without the adapters and can use whatever tools the session allows.
On prompt-only and unverified hosts, do not assume a reviewer is read-only:
check `git status` after a review.

For the hosts above, no test records a reviewer write being denied.
Host-enforced means the adapters' tool lists leave out write and shell tools,
not that a run has shown a write refused. The experimental Cursor, GitHub
Copilot, and OpenCode adapters set their own reviewer permissions; see the
[Cursor](https://github.com/google/elephant-goldfish-model/blob/main/docs/cursor.md),
[Copilot](https://github.com/google/elephant-goldfish-model/blob/main/docs/copilot.md), and
[OpenCode](https://github.com/google/elephant-goldfish-model/blob/main/docs/opencode.md) guides.
The experimental Windsurf workflows launch reviewers on the host's read-only
subagent profile; see
[Support Status](#support-status--contributing-other-harnesses).

## Question Gates

Skills say "ask one question and wait for the answer". Where a harness has a
structured question tool, the skill uses it; otherwise it asks in plain chat.
Some harnesses run every tool call in one model response as a batch. On such
a harness, a question tool called with other tools, or with more than one
question (`len(questions) > 1`), may not pause for the user. Finish file reads
and writes in an earlier step, then call the question tool alone with one
question.

## Artifact Directory

Skills write briefs, drafts, and reports to the working directory, or to the
harness's artifact directory if it has one. In Claude Code, Claude Cowork,
Codex, and ChatGPT, you can name another folder. Add this line to your prompt,
or to an agent instructions file that your harness loads (`CLAUDE.md` or
`AGENTS.md`, in the project or at user level):

```text
EGM artifact directory: .dev/docs
```

A relative path is relative to the working directory. If a path set in an
instructions file resolves outside the working directory, after following
symbolic links, EGM asks you to confirm it before creating the folder or
writing there. If you decline or no one can confirm, as in a headless run, the
files go to the working directory. The answer isn't saved, so a new session
asks again. A path in your prompt needs no confirmation. Design docs and other
project files do not move. Claude Code reads a project `AGENTS.md` only when
the project has no `CLAUDE.md`.

Never place scratch briefs, drafts, or reports inside `openspec/`. If the
working directory or a configured override resolves inside `openspec/`, EGM
stops and asks you for an output directory outside `openspec/` rather than
falling back to the working directory.

Commit approved specifications in `docs/designs/` (or OpenSpec Change bundles
in `openspec/changes/<slug>/` and canonical specs in `openspec/specs/`) and
project rules in `AGENTS.md`. Teammates and agents then use the same committed
files. Add `.dev/docs` to `.gitignore` only to keep scratch drafts out of git
before approval.

## Support Status & Contributing Other Harnesses

The
[harness test record](https://github.com/google/elephant-goldfish-model/blob/main/TESTING.md#harness-test-record)
lists each recorded run. The full reports are in the PR descriptions. Each
row gives the install, brainstorm, draft, review, parent-turn isolation, and
instruction-file exclusion results in separate columns, and the record defines
values such as `Not tested` and `Unverified`. The summary below explains those
rows and does not replace them. It also covers harnesses whose evidence is in
an issue or a design doc instead of a row.

**Antigravity CLI**, **Claude Code**, and **Codex** pass automated installation
and end-to-end workflow fixtures. Reviewer isolation evidence is narrower:
parent-turn isolation and host-instruction exclusion are separate results.

**Optional OpenSpec Change mode (`resources/formats/openspec.md`)**: Authoring
(`/egm-brainstorm` Step 4, `/egm-draft`), full CLI-backed `/egm-review`, and
`/egm-resolve` on `openspec/changes/<slug>/` require a parent session with shell
tool access and `@fission-ai/openspec` (`>= 1.2.0, < 2.0.0`) on `PATH` outside
the repository root. On shell-less profiles (such as the experimental
`com.github.copilot/agents/egm.agent.md` profile) or hosts without `openspec`:

- Starting a **new** feature allows proceeding in `classic` mode after explicit
  user acknowledgment that the output will not be in OpenSpec format.
- `/egm-review` on an existing Change bundle offers halting or running a
  report-only semantic Goldfish review (skipping CLI calls and bypassing
  `egm-resolve` handoff; stamped `"CLI validation skipped"`).
- `/egm-resolve` and resuming `/egm-draft` on an existing Change bundle halt
  with shell/CLI remediation guidance.
- `/egm-drift-report` is strictly CLI-free and works on both `docs/designs/` and
  canonical `openspec/specs/` regardless of shell or CLI availability.

Claude reviewer adapters set `omitClaudeMd: true`; see the
[Claude integration](claude.md#reviewer-isolation). For Codex, issue [#237](https://github.com/google/elephant-goldfish-model/issues/237)
reports that Codex CLI 0.166.0 supplied project and user `AGENTS.md` files
despite `fork_turns: "none"`. For Antigravity CLI, the same issue reports
project `AGENTS.md` and `GEMINI.md` in reviewer context. These are reported
host-instruction leaks, not evidence that parent conversation turns leaked.
The Codex test and recorded Antigravity run check parent-turn isolation only;
neither verifies instruction-file exclusion. No host-specific exclusion
control is verified here for Codex or Antigravity.

To test that exclusion, put a benign instruction marker only in a host
instruction file, such as `AGENTS.md` or `GEMINI.md`. Have the marker tell the
model to report a unique token when asked, and keep it out of the parent turn
and the review target. Run a control check where the file is known to load
to confirm the probe reports the token. Run the control in a separate session
or after the reviewer run. Ask the reviewer to list every marker it can see
without using tools. Inspect both
the reviewer report and the child transcript to confirm no tool calls ran and
the token does not appear. Record the result separately for each host and
version. Those results are not recorded here.

**Claude Cowork** ([#105](https://github.com/google/elephant-goldfish-model/issues/105)) and **ChatGPT Work** ([#106](https://github.com/google/elephant-goldfish-model/issues/106)) have working installation paths with open cloud trace verification gaps. The README's prefix guidance covers only Antigravity (agy CLI), Claude Code, and Codex. For ChatGPT workspace imports, the skills are reached through `@egm` (see [ChatGPT](codex.md#chatgpt)); the command form in Claude Cowork is not recorded yet.

**omp** ([#186](https://github.com/google/elephant-goldfish-model/issues/186)) has a working installation path. Skills are invoked as `/skill:egm-<command>` (omp registers one command per skill; it has no `/egm-*` namespace). Community-verified on omp v18.12.6: all seven skills discover and resolve, and all nine reviewer personas register as subagents. End-to-end workflow fixtures are not yet automated for omp.

In omp, `skill://` reads are confined to each skill's own folder and reject `..` traversal, so plugin-root assets (`resources/`, `agents/`, `docs/`) cannot be read through `skill://` paths ([#455](https://github.com/google/elephant-goldfish-model/issues/455)). Until a dedicated omp adapter lands under [#186](https://github.com/google/elephant-goldfish-model/issues/186), resolve the physical plugin root two directories above the skill folder (for example via `realpath skill://<name>` or the physical path printed in the header of `read skill://<name>`) and read plugin-root assets by absolute path.

**Muse** (1.4.14) has a working installation path. `muse plugins validate` reports the plugin valid with all seven skills and all ten agent adapters supported; every agent tool projection is unsupported, so Claude tool allowlists do not restrict Muse reviewers. Install from a local path; `marketplace add` on this repository discovers zero plugins because Muse reads the Codex catalog first. End-to-end workflow fixtures passed on 2026-10-30 (brainstorm, draft, and uninterrupted review with 15 fresh-context reviewers); named `egm/egm-*` agents cannot be spawned in this runtime, so reviewers used the general-purpose fallback reading the installed persona first. See the [Muse guide](https://github.com/google/elephant-goldfish-model/blob/main/docs/muse.md). No skill routes a Muse session to that guide yet ([#252](https://github.com/google/elephant-goldfish-model/issues/252)), so point the session at it.

**ZCode** ([#368](https://github.com/google/elephant-goldfish-model/issues/368)) has a reported installation path that has not been independently tested. The reporter tested ZCode 3.17.2 (Linux) with EGM v0.1.1 at commit `5382b17`, which has seven skills; `egm-lite` and the later `.claude-plugin/marketplace.json` metadata changes landed after that commit and are untested on ZCode. According to the report, ZCode reads `.zcode-plugin/plugin.json`, then `.claude-plugin/plugin.json`, then `.codex-plugin/plugin.json`, loads Claude-style marketplaces, expands `${CLAUDE_PLUGIN_ROOT}` in skill content, and copies the whole plugin directory into its cache, which would meet the whole-plugin rule above. #368 attaches no logs, traces, or ZCode documentation for these details. The report says all seven skills register under the `/egm:` namespace and all ten agents (eight reviewer personas, the synthesizer, and the bootstrap orchestrator) register as named subagent types. Still unverified: whether reviewers spawn as named agents or through the generic subagent fallback, parent-turn isolation, host-instruction exclusion (`omitClaudeMd`), read-only tool enforcement, and the end-to-end workflow fixtures.

**Windsurf** (renamed Devin Desktop on 2026-06-02; [#376](https://github.com/google/elephant-goldfish-model/issues/376)) has experimental workspace routing. The rule and workflow files resolve the shared `skills/*/SKILL.md`, `agents/*.md`, and `resources/document_standards/*.md` files directly, and `.windsurf/rules/egm.md` also points to `resources/formats/resolver.md` (with `classic.md` or `openspec.md`). They do not copy skill text. Goldfish reviews stop if fresh-context, read-only subagent delegation is unavailable, and reviewers launch on the host's read-only subagent profile. Devin CLI 3000.12.43 runs on 2026-11-10 passed routing, human pauses, read-only reviewers, and parent-marker isolation with every file write denied, so no workflow ran to a final artifact. Devin Desktop and the Devin CLI run the same agent, Devin Local, which replaced Cascade. The Devin Desktop IDE remains untested. The CLI does not list `.windsurf/workflows/` as slash commands; `/egm-*` requests route through the rule. Denying a permission prompt ends the host's turn without a message; send a follow-up message to continue. See the [design](https://github.com/google/elephant-goldfish-model/blob/main/docs/designs/windsurf_support.md#recorded-cli-evidence-2026-11-10) for the evidence.

See the [harness test record](https://github.com/google/elephant-goldfish-model/blob/main/TESTING.md#harness-test-record) for tested surfaces and limits.

We welcome contributors who want to help verify and expand harness support.

### Contributing Support for New Harnesses

A harness counts as supported after `/egm-brainstorm`, `/egm-draft`, and
`/egm-review` run end to end through its plugin install. When contributing
support for another harness:

1. Add the appropriate manifest or configuration file to the repository root
   (e.g., matching the harness's plugin/extension standard).
2. Document install steps, manifest mapping, and delegation mechanics in this guide
   (`docs/harnesses.md`).
3. Verify that `/egm-brainstorm`, `/egm-draft`, and `/egm-review` run end to end,
   and attach verification notes or execution transcripts in your Pull Request description
   (as outlined in the [Pull Request Template](https://github.com/google/elephant-goldfish-model/blob/main/.github/PULL_REQUEST_TEMPLATE.md)).
