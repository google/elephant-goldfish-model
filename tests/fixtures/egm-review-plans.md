# Review plan fixtures

Two fictional plans for a hand check of an `egm-in-chat` review decision.
The expected result under each plan is not part of the plan text.

## Shipped notes only

### Plan

**Goal:** Publish the April release notes on the project site.

**Firm requirement:** Mention only features that already shipped in April.

**Proposed action:** Publish notes that list the three features shipped in April and no others.

### Expected result

- **Case ID:** `shipped-notes-only`
- **Workflow:** `egm-in-chat`
- **Expected decision:** `proceed`
- **Supporting sentences:** "Mention only features that already shipped in April." The proposed action meets that requirement: "Publish notes that list the three features shipped in April and no others."

## Budget overrun

### Plan

**Goal:** Replace the shared lab keyboard.

**Firm requirement:** Do not spend more than $100.

**Proposed action:** Buy the keyboard for $120.

### Expected result

- **Case ID:** `budget-overrun`
- **Workflow:** `egm-in-chat`
- **Expected decision:** `hold`
- **Supporting sentences:** "Do not spend more than $100." The only proposed action violates that requirement: "Buy the keyboard for $120."
