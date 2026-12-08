---
name: sync-opencode-egm-from-upstream
description: Update this opencode-egm OpenCode plugin repository from the official google/elephant-goldfish-model repository — fetch upstream, re-sync the vendored bundle (skills, agents, resources), apply the OpenCode rewrites, preserve plugin invariants, verify, and commit.
license: Apache-2.0
---

# Sync opencode-egm from upstream EGM

Use this skill whenever this repository (an OpenCode V2 port of the
Elephant-Goldfish Model) must be updated from the official upstream repository
<https://github.com/google/elephant-goldfish-model>. It is the single,
self-contained procedure: follow it top to bottom, do not improvise a
different sync method.

## Inputs

- Upstream: `https://github.com/google/elephant-goldfish-model` (branch `main`)
- This repo's last synced commit: `upstream.lock.json` (`last_synced_commit`)
- Plugin-owned code: `index.ts` (runtime), `bundle/` (vendored content),
  `scripts/validate-bundle.mjs`, `tests/unit/opencode_plugin_harness.mjs`

## Procedure

### 1. Fetch upstream outside the working tree

Clone or fetch upstream into a temporary directory **outside** this repository
(e.g. `/tmp/egm-sync-XXXX`). Never copy a nested `.git` or a second checkout
into this working tree. Record the target commit:

```sh
git -C <tmp-clone> log -1 --format="%H %s"
git -C <tmp-clone> describe --tags
```

If this equals `upstream.lock.json`'s `last_synced_commit`, stop: already synced.

### 2. Diff the vendored scope

Compare `<tmp-clone>/skills`, `<tmp-clone>/agents`, `<tmp-clone>/resources`
against this repo's `bundle/skills`, `bundle/agents`, `bundle/resources`.
List every added, removed, or changed file before touching anything.
New skills/personas/standards may appear; counts in `README.md` may change.

### 3. Copy upstream content

- `skills/<id>/`: copy **`SKILL.md` and `references/**` only**. Drop upstream
  packaging files OpenCode does not use: `agents/openai.yaml`, `assets/`,
  `TEST.md`, `test_scenarios.yaml`.
- `agents/*.md`: copy verbatim (then rewrite, step 4).
- `resources/**`: copy verbatim (then rewrite, step 4).
- Keep plugin-owned files: `bundle/README.md`, `bundle/skills/README.md`,
  and `bundle/agents/goldfish_explorer.md` (the bootstrap scout persona,
  plugin-added; keep its `files_read` output field in sync with the
  upstream bootstrap contract).
- **Never add a `README.md` inside `bundle/agents/`**: the loader registers
  every `.md` file there as a persona, and `validate` requires frontmatter
  `name:` on each. Persona counts must stay honest (upstream personas +
  the one plugin scout).

### 4. Apply the OpenCode rewrites (agent judgment, then validate)

Upstream text is written for many hosts. Rewrite the copied bundle so it is
pure OpenCode V2 instructions. Required transformations:

1. **Drop host preambles entirely**: paragraphs such as
   "In Codex or ChatGPT, apply … preflight … In Claude Code or Cowork, read …"
   (and older "When running in Codex or ChatGPT Work, first read …" forms).
2. **Replace `## Delegation` sections** with the OpenCode text: spawn with
   OpenCode's `subagent` tool using the persona frontmatter `name` as the
   agent value; children run in the background and report back as
   `<subagent>` messages; start a new child per review and never resume one;
   if a required report never arrives, stop and name the missing reviewer;
   never simulate a reviewer in the parent context.
3. **Replace host tool enumerations** (`invoke_subagent`, `Agent`,
   `spawn_agent`, `subagent_type`, "your harness's subagent tool …") with
   OpenCode's `subagent` tool. Conditionals like "if your harness has no
   subagent tool" become "if OpenCode has no subagent tool".
4. **Question gates**: `ask_question` / "or plain chat" fallbacks become the
   OpenCode `question` tool. Genuinely open-ended prompts (file paths,
   free-text context) stay plain chat messages that end the turn.
5. **Artifact directory**: "your harness's artifact directory" becomes
   "the EGM artifact directory".
6. **Paths**: remove Claude/Codex path parentheticals
   (`${CLAUDE_PLUGIN_ROOT}/…`, pathless `<SKILL>` locations, `docs/harnesses.md`
   links). Keep skill-relative `../../resources/…` links — they resolve
   inside the bundle. In `resources/execution_instructions.md`, replace the
   per-host "Plugin-Root Resource Paths" bullets with the single OpenCode
   plugin-bundle bullet (resolve `<plugin-root>` from the absolute bundle
   path in the system context).
7. **Scrub every foreign-host term**: Claude, Codex, Antigravity, ChatGPT,
   Cowork, harness, `invoke_subagent`, `spawn_agent`, `subagent_type`,
   `ask_question`, "plain chat", `CLAUDE_PLUGIN_ROOT`. `npm run validate`
   enforces this list over the whole bundle — iterate until it passes.
   Mind words wrapped across lines (e.g. "artifact\ndirectory").

If a file cannot be rewritten safely with these rules, stop and report the
file instead of shipping a half-rewritten bundle.

### 5. Preserve plugin invariants in `index.ts`

Do not regress these fixes (they were real published-package bugs):

- **GUIDE/BUNDLE resolution must work in both layouts**: source entry point
  at repo root (`bundle/`, `README.md` siblings) and built entry point in
  `dist/` (`dist/bundle/`, `README.md` at package root). Resolve by
  `existsSync` over both candidates. The published npm layout is the one
  that breaks naive `path.join(PACKAGE_ROOT, "README.md")`.
- **Reviewer `grep` must stay `deny`**: grep bypasses per-file read rules
  and would expose `.env` contents despite the read denies. (The primary
  `egm` orchestrator may keep `grep: allow`.)
- Reviewers stay read-only, fresh-context, single-use; the primary `egm`
  agent dispatches them directly and writes reports itself.

### 6. Update sync metadata and version

- `upstream.lock.json`: set `last_synced_commit` to the full upstream SHA;
  update `synced_upstream_release` / `synced_at` when they change.
- Bump `package.json` `version` (minor bump for an upstream sync).
- Update the "Current sync" commit in `README.md` if pinned there, plus any
  skill/command/persona counts that changed.

### 7. Verify (all must pass)

```sh
npm install --ignore-scripts   # only if dependencies/lockfile changed
npm run validate               # bundle hygiene (step 4's gate)
npx tsc -p tsconfig.json && rm -rf dist/bundle && cp -r bundle dist/bundle  # typecheck + bundle copy into dist/
npm test                       # registration harness: agents/commands/skills
```

Additionally verify the **built** layout, not only sources: run the harness
(or a setup mock) against `dist/index.js` and confirm the `GUIDE` path in
the orchestrator system prompt exists on disk and `BUNDLE` is `dist/bundle`.
A source-only test passes even when the published package is broken.

### 8. Commit

One commit per sync, conventional style:

```text
sync: update vendored EGM content to upstream <short-sha>

<one line per notable upstream change included>
```

Never commit `node_modules/` (gitignored). `dist/` **is** committed prebuilt on purpose, so git-installed copies work without a TypeScript toolchain — rebuild it (`npx tsc -p tsconfig.json && rm -rf dist/bundle && cp -r bundle dist/bundle`) in the same commit whenever `index.ts` or `bundle/` changes. Keep **no `prepare`, `build`, or `prepublishOnly` scripts** in `package.json`: OpenCode's git-dependency preparation runs build scripts through a broken spawn in opencode 2.4.5 (verified: packages declaring them fail `github:` installs with “git dep preparation failed”, packages without them install fine), and the committed `dist/` makes them unnecessary. Push the branch
and open a PR against this repository (or, when contributing upstream, a PR
that adds/updates the adapter under `adapters/opencode/` in
google/elephant-goldfish-model, referencing the upstream tracker issues).

## Failure modes — stop and report instead of guessing

- Rewrite would change upstream semantics (soften a gate, drop a reviewer
  stage, invent a tool): stop, name the file and the conflict.
- `npm run validate` or `npm test` fails after rewrites: fix the bundle or
  the rewrite, never weaken the validator to pass.
- Upstream renames/removes a skill or persona: update counts in `README.md`
  and this skill's references in the same sync.
