# Test Plan: EGM Drift Report Skill

Frontmatter and link checks run in `pytest tests/unit` (see [TESTING.md](../../TESTING.md)).

## Protocol Verification Checklist

When evaluating or exploring `egm-drift-report` interactively in chat, verify:

-   **Step 1 (Check Input):** Asks which directory of designs or READMEs to
    check when none is given, instead of choosing one.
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
