# OpenCode V2 plugin adapter (`adapters/opencode/plugin`)

Native OpenCode V2 plugin port of EGM for this repository. It registers the
`egm` primary orchestrator agent, read-only Goldfish reviewer subagents
(including the plugin-added `egm-goldfish-explorer` bootstrap scout), and
`/egm-*` slash commands backed by the canonical skills in `bundle/skills`.

This directory is the in-tree copy of the standalone adapter published at
<https://github.com/almazid-shisir/opencode-egm>, synced to upstream commit
`91dd99f` (recorded in `upstream.lock.json`). The standalone repository is
where the adapter is installed from today:

```sh
opencode plugin add github:almazid-shisir/opencode-egm
```

From a local checkout of this repository, install it by path instead:

```sh
opencode plugin add ./adapters/opencode/plugin
```

OpenCode V2 is required (V1's `opencode plugin <module>` CLI cannot load
this plugin). Restart OpenCode after installation, then select the `egm`
agent or run `/egm-brainstorm`, `/egm-review`, `/egm-lite`, etc.

## Layout

- `index.ts` — plugin runtime. Loads every persona in `bundle/agents/` as a
  read-only subagent and every `bundle/skills/<id>/SKILL.md` as a command +
  skill. Resolves `GUIDE`/`BUNDLE` for both source and built layouts.
  Reviewers deny `grep` so `.env` contents cannot bypass the read rules.
- `bundle/` — vendored upstream `skills/`, `agents/`, and `resources/` with
  OpenCode rewrites applied (no foreign-host wording; see
  `scripts/validate-bundle.mjs`). Skill count follows upstream (8 skills,
  including `egm-lite`); personas are the 10 upstream agents plus the
  `egm-goldfish-explorer` scout.
- `skills/sync-from-upstream/SKILL.md` — the single skill that updates this
  adapter from upstream `main` (fetch, copy, rewrites, invariants,
  verification, commit conventions).
- `tests/unit/opencode_plugin_harness.mjs` — registration smoke harness.

## Verify

```sh
cd adapters/opencode/plugin
npm install --ignore-scripts
npm run validate
node --experimental-strip-types tests/unit/opencode_plugin_harness.mjs .
```

Live end-to-end workflow evidence (brainstorm/draft/review with human
approval pauses and isolation probes per #146/#282) is tracked separately
and is **not** claimed by this adapter yet.
