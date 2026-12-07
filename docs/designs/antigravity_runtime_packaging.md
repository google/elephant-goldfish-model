# Antigravity runtime installation

- **Author:** @aaravkhanal
- **Status:** Proposal. Scope review and design review pending.
- **Date:** 2026-12-05
- **Tracking:** #606 (local agent installer; Antigravity is an initial host)
- **Related:** #272 (closed as completed on 2026-11-13)
- **Install guide coordination:** #643 / PR #648

## Problem and goals

EGM's repository root is both the development checkout and a plugin source.
Installing that tree directly exposes contributor files to Antigravity. In
particular, Antigravity treats the root `AGENTS.md` as misplaced plugin rule
content. Moving it into `rules/` would instead load repository contributor
instructions in users' workspaces.

Issue #272 is complete: the reporter and maintainer accepted strict validation
of the generated and installed runtime as the criterion, and confirmed that the
existing allowlisted runtime passes it. The remaining question is how every
Antigravity installation path selects that runtime. The README and harness guide
still direct CLI users to the repository root. The App and IDE guides also tell
the agent to install the repository URL, which can select the same unfiltered
root. Their manual instructions copy a fixed file list that duplicates the
allowlist maintained by `scripts/pack_plugin.py`.

The release process now publishes `egm-openai-<version>.zip`. On 2026-12-05,
the v0.2.0 archive checksum matched the GitHub release digest and
`agy plugin validate --strict` passed on the archive. The CLI does not install
a zip or a release asset URL directly: `agy plugin install <zip>` requires a
directory, and the release URL is interpreted as a GitHub repository path. After
extracting the archive, installing its directory succeeded in an isolated home,
and strict validation passed on the installed runtime. The local CLI binary did
not expose a semantic version through its documented commands, so this confirms
the behavior of the tested build, not compatibility with a named supported CLI
release. The implementation gate below requires repeating the check with a
recorded host version. This makes the published archive a usable input for the
documented paths, with extraction required for the CLI.

Use the existing allowlisted OpenAI runtime for all Antigravity install paths.
Keep contributor guidance in the development checkout and out of installed
plugins. Document the archive extraction step where required, and stop directing
the App and IDE agent-assisted path to the unfiltered repository URL.

## Scope

Goals:

- Reuse `scripts/pack_plugin.py --target openai` and its existing allowlist. Do
  not add another Antigravity target or duplicate the runtime inventory.
- Update the Antigravity CLI instructions in `README.md` and
  `docs/harnesses.md` to use the published OpenAI runtime archive, extracted to
  a directory before `agy plugin install`.
- Update the App and IDE agent-assisted instructions so asking `/plugin` to
  install the repository root is no longer presented as a supported install
  path. Provide a supported path to the allowlisted runtime.
- Update the App and IDE manual instructions to copy the extracted runtime
  contents rather than a separately maintained list of repository files.
- Coordinate the documentation edits with #643 / PR #648, which is making the
  harness guide the canonical install reference. This proposal changes the
  Antigravity source and path; it does not duplicate the guide-consolidation
  work.
- Keep the top-level logo reference valid and bundled in both runtime targets.
  Validate it in `scripts/pack_plugin.py` so missing or unbundled paths fail the
  build.
- Verify current release archive contents and strict validation, installation
  from the extracted directory, generated metadata references, and existing
  OpenAI/Claude package behavior.
- Record native Antigravity version and installation evidence. If native
  verification is unavailable, state that clearly and do not claim the install
  paths are verified.

Non-goals:

- Moving, renaming, or copying `AGENTS.md` into `rules/`.
- Changing Antigravity's validator or suppressing its warning in EGM.
- Adding an Antigravity-specific target, manifest fork, skill fork, or persona
  fork to the packager.
- Adding hooks, MCP servers, or permission changes.
- Claiming full Antigravity workflow or reviewer-isolation support from package
  validation alone.
- Publishing a new marketplace listing or a new release artifact format.
- Changing skill or persona contents, or changing Claude/OpenAI support claims.

## Package and manifest contract

Use the existing `--target openai` output as the allowlisted Antigravity runtime.
It excludes root contributor instructions and other development-only files
while preserving shared skills, agents, resources, guides, assets, and license
files. Keep the current package layout and output naming; do not add another
target or independently maintained file inventory.

The root `plugin.json` has a top-level `logo` from #336 pointing to
`assets/icon.svg`. Keep host-specific `extensions.com.openai.interface`
metadata intact. Validate the top-level logo reference for both package targets
so missing or unbundled logo paths fail the build. The current release archive
must include the logo path and pass strict validation.

Release archives are generated by `scripts/prepare_release.py` from the
packager. There are no checked-in `distributions/claude/` guide copies on
current `main`; update canonical documentation and verify generated release
archives instead of editing or regenerating a checked-in Claude distribution.

## Installation and validation

The published OpenAI archive avoids requiring users to build from a checkout.
For the Antigravity CLI, download and extract the latest
`egm-openai-<version>.zip`, then run `agy plugin install` on the extracted
plugin directory. Do not give the ZIP or its GitHub release URL to
`agy plugin install`; both are rejected by the current CLI behavior verified
above. Keep the direct repository-root install command out of the CLI guide.

For the Antigravity App and IDEs, both `/plugin` agent-assisted installation and
manual copying must select the allowlisted runtime. The current agent-assisted
prompt points to the GitHub repository root. Replace it with an instruction
that obtains the published OpenAI archive and installs or copies its extracted
runtime, rather than asking the agent to install the repository URL. The manual
path should likewise use the extracted archive contents, not a hand-maintained
list of source directories.

The generated runtime and installed plugin must contain the same runtime files
and metadata. Validate the archive and installed directory with
`agy plugin validate --strict`. Test both CLI installation and the documented
App/IDE paths on a recorded supported host version. Root checkout validation
may continue to report contributor files by design; do not claim that the
checkout itself passes strict validation.

## Alternatives

| Option | Decision |
| --- | --- |
| Move contributor `AGENTS.md` to `rules/AGENTS.md` | Reject. It would turn repository contribution policy into an always-on user rule. |
| Remove or rename the root contributor instructions | Reject unless maintainers explicitly decide how contributors will receive the same guidance. |
| Add a third Antigravity package target | Not needed. The existing OpenAI runtime is allowlisted and passes strict validation. |
| Keep telling CLI and App/IDE users to install the repository root | Reject. It selects the unfiltered development checkout. |
| Install the release ZIP or release URL directly with `agy plugin install` | Not supported by the tested CLI. Extract the archive and install its directory. |
| Use the current release archive for CLI, App, and IDE paths | Preferred. It reuses the published allowlisted runtime and avoids parallel file lists. |
| Publish a generated branch for direct directory installation | Defer. The release archive is already published; a generated branch would need a separate justification. |

## Implementation and acceptance gates

This proposal changes no manifests, packaging code, installation instructions,
release artifacts, or support claims. After maintainers align the scope with
open issue #606 and coordinate with the install-guide work in #643 / PR #648,
an implementation PR may:

1. Verify the top-level logo is included in both runtime packages and reject a
   missing or unbundled logo path in the packager.
2. Update the README and `docs/harnesses.md` for the Antigravity CLI, App, and
   IDE installation paths. Explicitly cover the `/plugin` agent-assisted path
   so it does not continue to install the GitHub repository root.
3. Verify the published release ZIP, extracted runtime directory, installed
   plugin files, strict validation, links, metadata references, logo-path
   rejection, and existing host manifests.
4. Record the Antigravity host and version used for CLI installation and App/IDE
   checks. If a path cannot be tested, mark it not run and do not claim it is
   verified.
5. Run the required Antigravity brainstorm, draft, and review workflows before
   changing support status.

The install-path work belongs under an open, aligned issue. #606 is the current
candidate because it tracks a one-command installer and lists Antigravity CLI
as an initial host. Maintainers should confirm that it also covers the existing
App/IDE installation-path migration before implementation; if not, track that
migration in a separate issue rather than reopening completed issue #272.
