# Test Plan: EGM Drift Report Skill

Frontmatter and link checks run in `pytest tests/unit` (see [TESTING.md](../../TESTING.md)).

## OpenSpec & Hybrid Repository Verification Checklist

-   **CLI-Free Execution:** Runs using host file/search tools only (zero `openspec` CLI invocations).
-   **Hybrid Gate:** Prompts once (`Audit docs/designs/`, `Audit openspec/specs/`, `Audit both`) when both directories exist and no target path is passed.
-   **Canonical Specs & `in-flight` Tagging:** Audits `openspec/specs/<capability>/spec.md` sequentially in the active session with full repo-relative headings, inspects `openspec/changes/<slug>/specs/<capability>/` folder presence (excluding `archive/`) read-only to tag overlapping capabilities `in-flight`, writes `{YYYY-MM-DD}_DRIFT_REPORT.md` outside `openspec/`, and rejects `openspec/changes/archive/**`.
