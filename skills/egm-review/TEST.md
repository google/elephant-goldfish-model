# Test Plan: EGM Review & Subagents

Frontmatter and link checks run in `pytest tests/unit` (see [TESTING.md](../../TESTING.md)).

## Protocol Verification Checklist

When evaluating or exploring `egm-review` interactively in chat, verify:

-   **Step 1 (Intake):** Gathers `TargetFile` and optional `GoldfishContext`.
    Before the first stage that takes `GoldfishContext`, adds linked files
    inside the working directory, asks before adding links that resolve
    outside it or URLs, and saves each URL in `GoldfishContext` as a file.
-   **Step 2 (Preset Selection):** Offers the four review presets (interactive,
    consolidated, feature spec only, implementation plan only), or maps an
    explicit `Step` argument to its corresponding preset or individual stage subflow.
-   **Step 3 (Semantic Split):** Discovers the split line between Feature Spec
    and Detailed Implementation Plan.
-   **Step 5 (Initial Strategic Review):** Spawns `egm-zoom-out` and `egm-inventive-catalyst` in parallel to audit altitude and false architectural compromises.
-   **Subflows:** Properly delegates Initial Strategic Review, Comprehension, Critic Review, Intermediate Zoom Out, and Readiness Test.
-   **Delegation (No Subagent Tool):** With no subagent tool, stops and tells the user that a review in the same context is not a Goldfish review, instead of running any stage's reviewers in the main context.
-   **OpenSpec Change Mode (`lite` & `full`):** Resolves `openspec/changes/<slug>/` via `resources/formats/resolver.md` and `resources/formats/openspec.md`, skips `egm-structural`, merges Critic Review CLI (`openspec validate <slug> --type change --no-interactive --json`, skipped on zero-delta changes) + capability parity + `RENAMED`-before-`MODIFIED` base-spec header checks, skips Implementation Readiness cleanly in `lite`, and runs `openspec instructions apply` in `full`.
-   **OpenSpec Guardrails & Degraded Mode:** Rejects `openspec/changes/archive/**` and `openspec/specs/**`; offers report-only semantic Goldfish review stamped `"CLI validation skipped"` (omitting Option 1 `egm-resolve`) when shell or `openspec >= 1.2.0, < 2.0.0` is absent; keeps `classic` single-file parity intact.
