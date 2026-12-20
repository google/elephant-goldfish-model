# Test Plan: EGM Draft Skill

Frontmatter and link checks run in `pytest tests/unit` (see [TESTING.md](../../TESTING.md)).

## Protocol Verification Checklist

When evaluating or exploring `egm-draft` interactively in chat, verify:

-   **Step 1 (Format Resolution & Classic Parity):** Preserves single-file
    `docs/designs/<feature>.md` authoring, `design_draft.md` scratch placement
    outside `openspec/`, author resolution, `SITEMAP.md`/`README.md` registration,
    and `*Drafted with EGM*` footer in `classic` mode.
-   **Step 1 (OpenSpec Preflight, Resume & Fallback):**
    -   Verifies built-in `package`-sourced `spec-driven` schema before creating a
        new change (aborts cleanly with no orphan folder if custom/shadowed).
    -   Supports resuming an existing `openspec/changes/<slug>/` bundle via
        `openspec status --change <slug> --json`.
    -   When shell or `openspec >= 1.2.0, < 2.0.0` is missing, allows acknowledged fallback
        to `classic` for a **new** feature (explicit user acknowledgment), and
        halts when resuming an existing OpenSpec bundle.
-   **Steps 2–5 (OpenSpec `lite` vs. `full` & Trade-Off Migration):**
    -   Pulls templates and delimited `context`/`rules` via
        `openspec instructions <artifact> --change <slug> --json`.
    -   Supports zero-delta refactors (omitting `specs/` when no capabilities change).
    -   Migrates temporary `## Alternatives & Risks` from `proposal.md` into
        `design.md`'s native `## Decisions` and `## Risks / Trade-offs` sections and
        removes the temporary section from `proposal.md`.
    -   Omits `tasks.md` in `lite` profile; drafts flat column-0 `- [ ]` tasks in
        `full` profile.
-   **Step 4 (Classic Alternatives):** Reads rejected alternatives from the brief's
    `Alternatives Weighed` section, or asks the user if it is absent.
-   **Step 6 (Finalize & Validation):**
    -   Reports contradictions between the brief and the draft/bundle before
        finalization, waits for user decisions, and never self-grades against the
        Zoom Out standard.
    -   In OpenSpec mode, skips `SITEMAP.md` and `*Drafted with EGM*`, runs
        `openspec validate` (when `>= 1` delta exists) and `openspec instructions apply`
        (`full` mode), and halts to repair before handoff if `ERROR` or `blocked`.
