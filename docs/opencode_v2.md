<!-- Copyright 2026 Google LLC. SPDX-License-Identifier: Apache-2.0 -->

# OpenCode V2 integration (experimental)

This adapter targets OpenCode CLI **2.4.5** (`@opencode/cli`) with native V2 `agents`, `permissions`, `commands`, `skills`, `plugins`, and the `subagent` tool.
For OpenCode 1.18.29, see [the V1 guide](opencode.md).
Installation checks and scripted probes do not establish workflow or isolation support.
Maintainer approval, live workflows, and isolation verification remain pending under [#282](https://github.com/google/elephant-goldfish-model/issues/282).

## Install

Use Python 3.10+ and a POSIX filesystem with symbolic links.
Windows is unverified: the probe needs symbolic links, and hard links, which a Windows run without symlink privilege falls back to, are outside the guard's reach.
Select a fixed candidate commit before installation and keep the installation at its original path.
The installer copies the complete canonical resource trees and the guard plugin. It does not change global or project configuration and refuses an existing destination.

```sh
git rev-parse HEAD
python3 adapters/opencode/install.py --interface v2 /absolute/egm-opencode-v2-candidate
npm install --prefix /absolute/opencode-v2 @opencode/cli@2.4.5
/absolute/opencode-v2/node_modules/.bin/opencode --version
```

Require version `2.4.5` before launch.
Inspect the generated `opencode.json` and `installation.json` before use.
`installation.json` records package identity, the host version, the SHA-256 of `opencode.json`, and hashes of every bundled and plugin file.
The configuration contains nine commands, eight reviewers, the `egm` primary agent, and the `egm-guard` plugin.

Start OpenCode from the project directory with the candidate configuration:

```sh
OPENCODE_CONFIG=/absolute/egm-opencode-v2-candidate/opencode.json opencode
```

OpenCode loads configuration and plugins from the reviewed project, and project configuration outranks `OPENCODE_CONFIG`.
For an untrusted repository or a verification run, also set `OPENCODE_DISABLE_PROJECT_CONFIG=1`, which skips project configuration, plugins, skills, and the project `AGENTS.md`.

Model calls require separate user authorization.
The configuration makes `egm` the default agent; the 2.4.5 terminal UI has no `--agent` flag. Keep `egm` selected for EGM workflows. The guard denies reviewer dispatch from other agents.
For review text, use an ordinary message rather than a slash command, for example `Use the egm-review skill to review /absolute/path/design.md.`
OpenCode evaluates shell blocks (an exclamation mark followed by a command in backticks) in slash-command arguments before agent tool permissions apply, whether or not the template contains `$ARGUMENTS`.
Do not paste untrusted review material into slash-command arguments.

To uninstall, stop sessions and remove only this candidate directory and its environment override.

## Paths and dispatch

Use the absolute bundle root in the generated prompt.
Resolve `agents/`, `resources/`, and `docs/` against that root, and `references/` against the skill's directory under `skills/`.
Resolve user files and outputs against the project directory. Never substitute project files for bundled personas.

Dispatch reviewers directly from `egm` with the `subagent` tool. Set `agent` to the persona's canonical frontmatter name and supply `description` and `prompt`.
Never pass `sessionID` or `background`; every review is a fresh child session.
OpenCode 2.3.0 and later return from the dispatch while the reviewer runs and deliver its last reply as a `<background-result>` message. Wait for every reviewer's result before synthesis.
The primary agent performs synthesis and writes reports; no nested synthesizer adapter is installed.
Bootstrap worker and scout delegation is outside this adapter's scope. Stop if bootstrap requires them; do not substitute a reviewer or simulate the missing worker.

Pass absolute paths for the target, standards, and selected sources.
Do not pass parent history, private reasoning, or memory.
Supply prior report paths only when the canonical stage requires them, such as `zoom_out_report.md` for Step 8 (Intermediate Zoom Out).
Read prior reports only when explicitly supplied and required by the canonical stage.
Do not retrieve unsolicited history, memory, or earlier reviewer findings.

End every reviewer prompt with an `EGM required reads:` line followed by one `- <absolute path>` line for each file the canonical stage requires that reviewer to read: the target, standards, and any supplied report.
Do not list the persona; the guard always requires it.
Keep the line with an empty list when there is no such file, as in a brainstorm whose concept is in the prompt.
Reviewers read the persona and every listed file from line 1 to the end, even when their review scope is a line range.

Stop if delegation is unavailable, a dispatch is rejected, or a reviewer result starts with `EGM: incomplete review`. Never simulate Goldfish reviewers in the parent conversation.
When brainstorm precedes draft, complete all seven brainstorm reviewers and synthesize their findings into `concepts_brief.md` before drafting.
For review, write each completed stage report before starting the next stage.
Before Step 8, verify `zoom_out_report.md` exists in the artifact directory and pass its absolute path to the reviewer; stop if it is missing.

Honor `EGM artifact directory: <path>` in the user's prompt or loaded instructions, resolving a relative directory against the project directory.
Preserve each readiness, section, and stage approval gate. Ask one plain-text question when the question tool is unavailable; cancelled questions, missing tools, and elapsed time are not approval.

## Guard plugin

The generated configuration asks before every `subagent` call from `egm`; a deny would hide the tool from the orchestrator on OpenCode 2.4.2 and later. The `egm-guard` plugin allows each dispatch it has validated and denies every other one. The plugin also registers the reviewer agents from its options. Without the plugin they do not exist, so no reviewer starts, even under `opencode run --auto`.

For each dispatch from `egm`, the guard:

- rejects a prompt without the `EGM required reads:` line, or with a listed file that is missing, empty, outside the project and the bundle, a `.env` file, or an instruction file (`AGENTS.md`, `CLAUDE.md`, or `GEMINI.md`);
- removes `sessionID` and `background`;
- replaces the result with an `EGM: incomplete review` notice unless the persona and every listed file were read in full, judged by the line ranges OpenCode reports for each read, and the reviewer ended with review text.
- on OpenCode 2.3.0 and later, where the dispatch returns while the reviewer runs, makes that check when the reviewer's `<background-result>` reaches `egm`;
- rejects `write` and `edit` calls from `egm` while any reviewer dispatch in the session is still running or incomplete. If a reviewer also fails on retry, report it in the conversation because the guard blocks writing a `Failed Reviewers` entry in that session.

For each reviewer request, the guard keeps the reviewer's own system prompt and the date and environment sources, drops every other instruction source (global, project, and nested instruction files, configured instructions, MCP and skill guidance) and every synthetic message, and limits tools to `read` and `glob`.
It checks reviewer reads on the resolved file, so symlinks to `.env` files or out of the project and the bundle are denied, even when project configuration or session rules allow more.
Reviewers cannot read instruction files (`AGENTS.md`, `CLAUDE.md`, or `GEMINI.md`), which would otherwise bring project instructions back.
A `glob` path outside the project and the bundle is rejected.

For `egm` itself, the generated rules ask before reading `.env` files or leaving the project. When a path inside the project resolves through a symlink to either, the guard asks as well.

Reviewers deny `grep`: its permission resource is the search pattern, so read rules cannot apply to it.
The primary agent asks before writes and shell commands, allows `question`, and allows `egm` and `egm-*` skills.

## Verification limits

Tool rules and plugin hooks are not process or filesystem isolation.

- Coverage is per line. OpenCode shortens lines longer than 2,000 characters.
- The orchestrator chooses the required-read list; live runs must check it against the canonical stage.
- Other project files can still carry instructions; the guard blocks the instruction filenames `AGENTS.md`, `CLAUDE.md`, and `GEMINI.md` (OpenCode loads only `AGENTS.md` itself).
- The orchestrator's `grep` searches file contents without the `.env` read rules.
- The write block is held in memory and covers `write` and `edit` only: a restart clears it, and `shell` can still write files after approval.
- When OpenCode offers no `subagent` tool, nothing stops a model from writing a report without reviewers; only the prompt tells it to stop.
- Hard links, races between a permission check and the read, and plugins that run after the guard are out of its reach.
- The guard relies on OpenCode 2.4.5 details such as `metadata.experimental.instructions` and the read output header. Keep the version pinned and rerun the probe before changing it.

Run the offline checks and the scripted native probe, which uses a local mock provider instead of a model:

```sh
pytest tests/unit/test_opencode_adapter.py
node --test tests/unit/opencode_v2_dispatch.test.mjs
python tests/integration/opencode_v2_native_probe.py \
  --source . --opencode /absolute/opencode-v2/node_modules/.bin/opencode --output /tmp/egm-opencode-v2-probe
```

Choose an output path that does not exist. A passing probe does not establish live model behavior, interactive approval gates, or full workflows.

For live evidence, export the orchestrator session and prepare a JSON array
with one entry per dispatch in export order. Each entry names the canonical
`stage` (`brainstorm` or `5` through `9`), the expected `reviewer`, and
`files` containing the absolute paths of the target and any supplied reports.
Derive the plan from the workflow and run inputs before inspecting the export.
For example, a Stage 7 plan can contain this entry:

```json
[{"stage": 7, "reviewer": "egm-design", "files": ["/project/design.md"]}]
```

```sh
python3 tests/integration/check_opencode_v2_required_reads.py \
  session-parent.json dispatch-plan.json --bundle /absolute/candidate/bundle
```

The command reports each dispatch's declared paths, missing paths, and extra
paths. It exits with a failure if any dispatch does not match the plan.

## Interface sources

Reference material for the OpenCode 2.4.5 interface:

- [Configuration and precedence](https://opencode.ai/docs/config/)
- [Agents](https://opencode.ai/docs/agents/)
- [Permissions](https://opencode.ai/docs/permissions/)
- [Tools and `subagent`](https://opencode.ai/docs/tools/)
- [Skills](https://opencode.ai/docs/skills/)
- [Commands](https://opencode.ai/docs/commands/)
- [Instructions and `AGENTS.md` discovery](https://opencode.ai/docs/instructions/)
- [Server plugins and hooks](https://opencode.ai/docs/build/plugins/server/)
- [Migration from V1](https://opencode.ai/docs/migrate-v1/)
