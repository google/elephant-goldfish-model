# Test Plan: Goldfish Review Resolve Skill

Frontmatter, scenario structure, skill load limits, packaging, table formatting, and link checks run in `pytest tests/unit` (see [TESTING.md](../../TESTING.md)).

## Protocol Verification Checklist

### Mode 1: Propose Resolutions (inlined in `SKILL.md`)

When evaluating `egm-resolve` in **Propose Resolutions** mode (or Automated Mode with inline `FindingsList`):

-   **Backward Compatibility (Automated / Inline):** Invoking `egm-resolve` with `TargetFile` and inline `FindingsList` (no `Mode`) skips the mode selector and proceeds directly to Step 2. *Pass:* produces `CONTEST` / `ESCALATE` / `PROPOSE FIX` / `DECLINE` triage and `goldfish_review_report.md` without an extra mode prompt.
-   **Step 2 (Evaluate & Categorize):** Defends valid design choices with checkable evidence (`CONTEST`), gives the user refutations that no reviewed file supports (`ESCALATE`), drafts concrete repairs (`PROPOSE FIX`), and records Nits without a fix (`DECLINE`).
-   **Step 3 (Report Fixes):** Generates `goldfish_review_report.md`.
-   **Step 4 (Resolution Gate):** Prompts the user with clear decision choices (`Comment directly on the file`, `Auto accept`, `Continue to next phase`, `Interactive walkthrough`, `Custom instruction`) without modal popups, executes approved batch modifications, or switches cleanly to `references/interactive_walkthrough.md` when the user chooses `"walkthrough"`.

### Mode 2: Interactive Walkthrough (`references/interactive_walkthrough.md`)

When evaluating `egm-resolve` in **Interactive Walkthrough** mode against one `consolidated_review_report.md` and one multi-report pair (`zoom_out_report.md` + `critic_report.md`):

-   **Mode Prompt:** Interactive invocation with report file(s) and no `Mode` prompts between **Propose Resolutions** and **Interactive Walkthrough**. *Pass:* loads only `references/interactive_walkthrough.md` when walkthrough is chosen.
-   **Intake Banner & Skip Notice:** Opens by listing `TargetFile`, every `ReportFile` under review, skipped non-severity sections (such as Stage 6 Naive-Reader Paraphrase or summary tables), queued `Blocker` + `Major` counts, held `Nit` count, and `resolve_decisions.md` path. *Pass:* colliding generic IDs across multiple reports are qualified as `<report-stem>:<index>`.
-   **Read-Only Target During Walkthrough:** Re-reads cited lines/code per item, frames design trade-offs as concrete Options A/B/C with costs in plain chat, and writes decisions only to `resolve_decisions.md`. *Pass:* `git diff <TargetFile>` remains empty throughout the entire walkthrough until explicit final confirmation.
-   **Inline Revision & Ripple Pruning:** Revising an earlier item updates that ID's bullet in place inside `resolve_decisions.md`; logging a scope cut adds a `## Cross-Cutting Directives` entry and announces all `AUTO-RESOLVED` downstream IDs inline for immediate user veto. *Pass:* `resolve_decisions.md` contains strictly one entry per ID and only the 3 canonical statuses (`RESOLVED`, `WAIVED`, `AUTO-RESOLVED`).
-   **Resume vs. Start Fresh:** Re-invoking walkthrough when `resolve_decisions.md` already exists on disk prompts explicitly to resume or start fresh before modifying the ledger. *Pass:* never overwrites or silently resumes without confirmation.
-   **Design Decision Tagging & Persistence:** Settled items are auto-tagged in `resolve_decisions.md` as `design decision` (trade-offs, scope cuts, waived Blockers/Majors) or `implementation detail` (objective defects, style/Nits) and echoed in the confirmation line so the author can override them inline. *Pass:* the pre-apply confirmation summary routes `[design decision]` rationales (including waived ones) into matching sections of `TargetFile` (`## Alternatives Considered`, `## Non-Goals`, or `## Design Decisions`) while leaving waived `[implementation detail]` entries ledger-only.
-   **End-of-Flow Nits Gate & Confirmed Apply:** After Blockers and Majors finish, prints tally + 3-option Nits choice (`Nit 1 / K` walkthrough / batch-apply safe style & typo Nits / skip all Nits), shows consolidated edit summary, applies edits to `TargetFile` only after explicit confirmation, and passes Step 5 Markdown verification.
