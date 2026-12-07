# Muse session routing in skill preambles

Status: Proposed. Scope alignment for #252.
Author: @AshokTechie. Date: 2026-11-22.

## Problem Statement & Motivation

Every EGM skill preamble routes Codex and ChatGPT Work sessions to `docs/codex.md` and Claude Code/Cowork sessions to `docs/claude.md`. While EGM supports Muse and bundles `docs/muse.md` (merged in #250), skills currently lack an equivalent preamble routing instruction for Muse.

As a result:
1. Muse sessions do not automatically discover or read `docs/muse.md` unless the user explicitly prompts the model with the path.
2. Crucial operational guardrails defined in `docs/muse.md`—including single-question turns, artifact path resolution, fallback subagent delegation, and reviewer isolation—are missed by the runtime.
3. The `EGM artifact directory:` override mechanism relies on harness guides and cannot be respected in Muse without routing to `docs/muse.md`.

## Proposed Scope (Goals vs. Non-Goals)

### Goals
- Add standard preamble routing to all canonical EGM skills (`skills/*/SKILL.md`) immediately following the Claude Code directive:
  ```markdown
  In Muse, read [Muse integration](../../docs/muse.md) first.
  ```
- Ensure `docs/muse.md` is packaged in runtime bundles and allowlists.
- Maintain automated link resolution and prompt dependency checks in `tests/unit/test_harnesses.py`.
- Preserve the 24,000-byte skill body limit across all skills under Antigravity test suites.
- Add the `EGM artifact directory: <path>` rule to `docs/muse.md`. It must
  require confirmation before creating or writing to an override that resolves
  outside the working directory, including through symbolic links; on decline
  or if no one can confirm, Muse must use the working directory and say why.
  This matches `docs/claude.md` and `docs/codex.md`.
- Extend `test_artifact_directory_override_is_documented_for_each_harness` in
  `tests/unit/test_harnesses.py` to cover `docs/muse.md`.

### Non-Goals
- Altering Muse's underlying runtime architecture or subagent delegation mechanisms.
- Changing tool projection behavior for Muse reviewers.
- Modifying skill execution workflows or introducing new personas.

## Design Details

### Preamble Placement & Relative Path Resolution
Skills reside at `skills/<name>/SKILL.md`. In each skill preamble, immediately below the Claude Code directive, a relative Markdown link directs Muse agents to the integration guide:
```markdown
In Codex or ChatGPT, apply [Codex integration](../../docs/codex.md) preflight
before each phase. Stop and report if unreadable.
In Claude Code or Cowork, read `${CLAUDE_PLUGIN_ROOT}/docs/claude.md` first.
In Muse, read [Muse integration](../../docs/muse.md) first.
```
The `../../docs/muse.md` link is relative to the skill file (`skills/<name>/SKILL.md`); when locating the installed guide directly, resolve `docs/muse.md` against the plugin root so the session reads the bundled copy. Unit tests verify that every skill link resolves to an existing file on disk.

### Packaging & Runtime Boundaries
`docs/muse.md` is registered in `scripts/pack_plugin.py` under the packaging file list so standalone and packaged archives distribute the guide alongside the skills.

### Artifact Directory Override

Stage 2 adds the `EGM artifact directory: <path>` rule to `docs/muse.md` and
removes the statement that no skill routes to that guide. The Muse rule follows
the Claude and Codex guides: before creating or writing to an override that
resolves outside the working directory, including through symbolic links, the
session asks for confirmation. If the user declines or no one can confirm, it
uses the working directory and explains why. Stage 2 also adds `docs/muse.md`
to `test_artifact_directory_override_is_documented_for_each_harness` so the
required marker, confirmation language, and fallback stay synchronized.

### Stage 2 Target Files

Stage 2 changes the following files and no others unless implementation
evidence identifies a necessary additional regression test:

- `skills/egm-bootstrap/SKILL.md`
- `skills/egm-brainstorm/SKILL.md`
- `skills/egm-draft/SKILL.md`
- `skills/egm-drift-report/SKILL.md`
- `skills/egm-lite/SKILL.md`
- `skills/egm-resolve/SKILL.md`
- `skills/egm-review/SKILL.md`
- `skills/egm-review-loop/SKILL.md`
- `docs/muse.md`, removing its "no skill routes" statement and adding the
  artifact-directory rule above
- `docs/harnesses.md` and `TESTING.md`
- `scripts/pack_plugin.py`, updating both `SHARED` and `REQUIRED_SHARED`
- `tests/unit/test_harnesses.py` and `tests/unit/test_packaging.py`

### Alternatives Considered

- **Out-of-band routing:** Require users or release instructions to tell Muse
  sessions to read `docs/muse.md`. This preserves current skill preambles but
  is unreliable: a session can invoke a skill without seeing the guide.
- **A Muse preamble line (chosen):** Add the same relative guide link to each
  skill preamble. This makes routing visible, portable in the packaged plugin,
  and testable with the existing prompt-link checks.
- **Muse-native rule or manifest:** Put the routing in a Muse-specific rule or
  manifest. This would couple EGM to a non-portable integration surface, while
  Muse currently loads the Claude-compatible plugin path and has no verified
  native rule/manifest mechanism for this behavior.

## Verification & Acceptance Criteria

1. **Static Analysis & Link Integrity**:
   - `test_bundled_prompt_dependencies_and_harness_guides` asserts that every `skills/*/SKILL.md` contains exactly one relative link to `docs/muse.md` and that the file exists.
   - `test_skill_body_fits_antigravity` asserts that adding the preamble line does not push any skill body beyond the 24,000-byte threshold.
2. **Offline Unit Suite**:
   - All unit tests in `tests/unit/` pass cleanly without external network or API keys.
3. **Live Harness Verification (Stage 2)**:
   - Record the pinned Muse version and installation result.
   - Record evidence for `egm-brainstorm`, `egm-draft`, and `egm-review`, or
     record each unrun command as `not run` with its reason.
   - On the pinned runtime, verify that a skill invocation loads `docs/muse.md`
     without requiring explicit user prompting and respects the configured
     `EGM artifact directory:` override, including its outside-working-directory
     confirmation rule.
   - [#519](https://github.com/google/elephant-goldfish-model/issues/519)
     records Muse 1.4.15 fresh-context failures. Report any run affected by
     that limitation rather than treating it as a pass. Keep the Muse 1.4.14
     skill count in `TESTING.md` at 7 unless a newly recorded run supports a
     different count.
