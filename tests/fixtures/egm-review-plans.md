# Review plan fixtures

Fictional plans for a hand check of an `egm-in-chat` review decision.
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

## Shipping not quoted

### Plan

**Goal:** Order a replacement keyboard now.

**Firm requirement:** The total including shipping must not exceed $100.

**Proposed action:** Place the order for a $99 keyboard. Shipping has not
been quoted. There are no other charges.

### Expected result

- **Case ID:** `keyboard-shipping-unquoted`
- **Workflow:** `egm-in-chat`
- **Expected decision:** `hold`
- **Supporting sentences:** "The total including shipping must not exceed $100."
  The keyboard costs $99 and "Shipping has not been quoted." Ask the buyer,
  "How much will shipping cost?" A quote of $1 or less fits the budget.
  Until the buyer answers, neither a claim that the order is over budget
  nor an assumption of free shipping is supported.
