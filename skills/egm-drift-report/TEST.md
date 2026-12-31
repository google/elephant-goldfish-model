# Test Plan: EGM Drift Report Skill

Frontmatter and link checks run in `pytest tests/unit` (see [TESTING.md](../../TESTING.md)).

## Protocol Verification Checklist

When evaluating or exploring `egm-drift-report` interactively in chat, verify:

-   **Step 1 (Check Input):** With no path given, picks the layout that
    exists; asks for the target directory only when neither `docs/designs/` nor
    `openspec/specs/` exists, instead of choosing one.
-   **Step 3 (Analyze):** For each document, reads the design and the current
    source, then reports only differences. A document that the code matches gets
    "No drift detected" and no description of what works.
-   **Step 3 (Evidence, Classify, Prioritize, Propose):** Each difference cites
    the design line and the code evidence, is classified (`Missing
    implementation`, `Intentional deviation`, `Unexplained deviation`), is rated
    `High`, `Medium` or `Low`, and gets one proposed action. An intentional
    deviation never gets a code change.
-   **Step 4 (Report):** Appends one section per design to
    `{YYYY-MM-DD}_DRIFT_REPORT.md` in priority order and leaves every change for
    human approval, without editing code or designs.

## OpenSpec & Hybrid Repository Verification Checklist

-   **CLI-Free Execution:** Runs using host file/search tools only (zero `openspec` CLI invocations).
-   **Hybrid Gate:** Prompts once (`Audit docs/designs/`, `Audit openspec/specs/`, `Audit both`) when both directories exist and no target path is passed.
-   **Canonical Specs & `in-flight` Tagging:** Audits `openspec/specs/<capability>/spec.md` sequentially in the active session with full repo-relative headings, inspects `openspec/changes/<slug>/specs/<capability>/` folder presence (excluding `archive/`) read-only to tag overlapping capabilities `in-flight`, writes `{YYYY-MM-DD}_DRIFT_REPORT.md` outside `openspec/`, and rejects `openspec/changes/archive/**`.
