# Test Plan: EGM Brainstorm Skill

Frontmatter and link checks run in `pytest tests/unit` (see [TESTING.md](../../TESTING.md)).

## Protocol Verification Checklist

When evaluating or exploring `egm-brainstorm` interactively in chat, verify:

-   **Step 1 (Open-Ended Clarification & Gate):** Drills down into half-baked concepts
    using open-ended chat questions (without structured question tools or multiple-choice lists)
    and enforces a user readiness checkpoint gate before subagent invocation.
-   **Step 2 (Upstream Multi-Lens Ideation):** Evaluates feature concepts across the
    7 specialized Goldfish perspective lenses (Contrarian/YAGNI, Cost/Quota Economics,
    UX Ergonomics, Migration & Compatibility, Observability & SRE, Tech Debt & Maintenance,
    Inventive Catalyst) and passes the resolved non-`openspec/` scratch directory to
    `egm-synthesizer`.
-   **Step 3 & 4 (Concepts Brief Deliverable & Classic Handoff):** Compiles and saves the
    synthesized `concepts_brief.md` artifact outside `openspec/` for user review, keeps
    Steps 1–3 and Options 2–3 CLI-free, and supports `classic` RFC publication or handoff
    to `egm-draft`.
-   **Step 4 (OpenSpec Change-Mode Handoff):**
    -   Lists `classic` first at greenfield/hybrid gates without `(Recommended)` prefixes.
    -   Runs `openspec templates --schema spec-driven --json` **before** `openspec new change`;
        aborts without creating an orphan folder if a custom or shadowed schema is present.
    -   Writes only `openspec/changes/<slug>/proposal.md` with a temporary
        `## Alternatives & Risks` section, skips `docs/designs/SITEMAP.md`, never edits
        `.openspec.yaml`, and directs handoff to `/egm:egm-draft openspec/changes/<slug>/`.
    -   Prompts single-select on `openspec new change` slug collision (new slug, resume in
        `egm-draft`, or cancel).
    -   When shell or `openspec >= 1.2.0, < 2.0.0` is missing in an OpenSpec repo, warns and allows
        falling back to `classic` only after explicit user acknowledgment that output will
        not be in OpenSpec format.
-   **Delegation (No Subagent Tool):** With no subagent tool, stops and tells the
    user that a review in the same context is not a Goldfish review, instead of
    running the lenses in the main context.
