# Antigravity runtime installation

- **Author:** @aaravkhanal
- **Status:** Proposal. Awaiting `approved-for-design` and design review.
- **Date:** 2026-12-08
- **Tracking:** #659 (Antigravity install paths)
- **Related:** #272 (completed), #606 (one-command installer), #643 / PR #648

## Problem and motivation

The README's Antigravity CLI quickstart uses one command to install the GitHub
repository root. The Antigravity App and IDE instructions also ask `/plugin` to
install that root. The install can complete, but `agy plugin validate --strict`
reports that root `AGENTS.md` is misplaced plugin rule content and exits with a
warning. The installed tree also contains development-only files. The available
evidence shows a strict-validation failure; it does not establish a separate
functional failure for users who do not require strict validation.

Issue #272 is complete: maintainers and the reporter accepted strict validation
of the generated and installed runtime, which the existing allowlisted runtime
passes. The remaining work is to make every Antigravity installation path use
that runtime. Issue #659 tracks this migration. It is separate from #606's npm
launcher proposal and coordinates with #643 / PR #648, which is consolidating
the install guide.

The release process publishes a versioned `egm-openai-<version>.zip`. There is
no fixed filename for the latest version. GitHub CLI can download the matching
asset from the latest release with:

```sh
gh release download --repo google/elephant-goldfish-model \
  --pattern 'egm-openai-*.zip'
```

The equivalent fallback is to open the repository's Releases page and download
the `egm-openai-<version>.zip` asset from the latest release. The archive has
no enclosing top-level directory; entries such as `plugin.json`, `skills/`, and
`agents/` are at its root. Create a new empty directory, extract the archive
there, and install that directory. `agy plugin install` rejects both the ZIP
and its GitHub release URL; the latter is treated as a repository path.

On 2026-12-08, Antigravity CLI 1.5.15 downloaded the latest v0.2.0 archive with
the GitHub CLI pattern above. Its SHA-256 matched the release digest, and
`agy plugin validate --strict` passed on the archive. Installing the extracted
archive from a fresh directory into an isolated home succeeded; strict
validation passed on the installed plugin. The scratch plugin was uninstalled.
The root checkout still fails strict validation on `AGENTS.md`. The App and IDE
`/plugin` experience has not been tested.

## Proposed scope

### Goals

- Reuse `scripts/pack_plugin.py --target openai` and its existing allowlist.
  Do not add another Antigravity target or duplicate the runtime inventory.
- Document how to retrieve the latest versioned OpenAI runtime. State that the
  GitHub CLI command above requires `gh`; provide the Releases-page fallback.
- Tell CLI users to extract the archive into a new, empty directory before
  running `agy plugin install` on that directory. Do not pass the ZIP or release
  asset URL directly to `agy plugin install`.
- Update App and IDE instructions so the `/plugin` assistant is not asked to
  install the repository root. Verify whether it can install the extracted
  runtime; if not, point users to the tested manual path instead.
- Change the App and IDE manual path to copy the extracted archive contents
  into a clean plugin directory instead of maintaining a second source-file
  list.
- Update every copied install command and its links in `README.md`,
  `docs/harnesses.md`, `docs/site/install.md`, and
  `site/src/components/Home.astro`. Coordinate with #643 / PR #648 so the
  harness guide remains the canonical detailed reference.
- Keep the top-level `logo` in the generated OpenAI runtime and validate its
  bundled file reference in `scripts/pack_plugin.py` for both package targets.
  A missing or unbundled logo path must fail the build.
- Verify release retrieval, checksum, archive contents, strict validation,
  installation from the extracted directory, and each documented App/IDE path
  using recorded host versions.

### Non-goals

- Moving, renaming, or copying contributor `AGENTS.md` into `rules/`.
- Requiring strict validation of the development checkout root or changing
  Antigravity's validator.
- Building the npm launcher in #606, changing the release format, or adding a
  generated branch or third package target.
- Changing skills, reviewer personas, or EGM runtime behavior.
- Claiming full Antigravity workflow or reviewer-isolation support from package
  validation alone.

## Package and installation contract

The `--target openai` runtime is the allowlisted source for Antigravity. It
excludes repository contributor files while retaining the shared skills,
agents, resources, docs, assets, and license. The archive's root is the plugin
root; extraction must place its contents directly into a newly created empty
directory. Do not copy a hard-coded subset of repository files.

The root `plugin.json` has a top-level `logo` pointing to `assets/icon.svg`.
The release v0.2.0 archive includes both entries, and its logo reference is
bundled. Keep OpenAI interface metadata intact. Add a packager check for the
portable top-level logo reference so future releases cannot contain a missing
or unbundled asset path.

For CLI users, the preferred path is: download the OpenAI archive from the
latest release, create an empty extraction directory, unpack into it, and run
`agy plugin install` on that directory. The current one-command repository-root
path is simpler, but it selects the development checkout and
`agy plugin validate --strict` exits with a warning for `AGENTS.md`. The archive
path adds a GitHub CLI (or browser download), extraction, and install steps. It
is preferred when users need a clean allowlisted plugin or strict validation;
the docs must state this added setup cost plainly.

For the App and IDE, test whether `/plugin` can install a local extracted
runtime. If supported, direct it to that directory. If not, remove the root-URL
agent instruction and offer the manual archive path: download the same latest
asset, extract it into an empty directory, then copy the extracted runtime
contents into a clean `~/.gemini/config/plugins/egm/` directory. Do not claim
this path works until it is tested in the App and IDE.

## Alternatives considered

| Option | Decision |
| --- | --- |
| Keep the one-command install from the repository root | Simplest. It installs the unfiltered development checkout; strict validation fails on the ignored root `AGENTS.md`. Existing evidence does not show a separate functional failure. |
| Download and install the versioned allowlisted archive | Preferred when strict validation and clean runtime contents matter. It takes extra steps: find the latest asset, download it, create an empty directory, extract the flat archive, and install that directory. |
| Pass the ZIP or its release URL directly to `agy plugin install` | Rejected. CLI 1.5.15 rejects the ZIP as a non-directory; the release URL is interpreted as a repository subpath. |
| Move contributor `AGENTS.md` into `rules/` | Rejected. It would turn repository contributor guidance into a plugin rule for users. |
| Add a third Antigravity package target | Not needed. The OpenAI runtime already supplies the allowlist and passes strict validation. |

## Implementation and acceptance gates

This proposal changes no install commands, packager behavior, release files, or
support claims. After maintainers apply `approved-for-design` to #659 and review
this design, an implementation PR may:

1. Add the top-level logo-reference check and tests for valid, missing, and
   unbundled logo paths in both package targets.
2. Update `docs/harnesses.md`, `README.md`, `docs/site/install.md`, and
   `site/src/components/Home.astro` so every Antigravity path uses the
   allowlisted runtime. Coordinate around #643 / PR #648 and its install-doc
   checks.
3. Include exact latest-release retrieval steps, a Releases-page fallback, and
   explicit instructions to extract the flat ZIP into a new empty directory.
4. Test the `/plugin` path in the Antigravity App and IDE. If it cannot install
   an extracted local runtime, remove the repository-root prompt and document
   the manual archive path instead.
5. Verify archive checksum and contents, strict archive validation, directory
   installation, strict installed validation, logo-path rejection, links, and
   release build freshness. Record the host versions. Re-test CLI 1.5.15 or a
   newer supported release after implementation changes.
6. Run EGM `/egm-review` and `/egm-resolve` on the design before implementation;
   record findings, resolutions, accepted risks, and checks that remain open.
7. Run the required Antigravity brainstorm, draft, and review workflows before
   changing support claims.

Issue #659 is a Feature inquiry and currently awaits maintainer scope approval.
Do not merge this Stage 1 PR until it receives `approved-for-design`. Do not
reopen completed issue #272 or use #606 to track a change outside its npm
launcher scope.
