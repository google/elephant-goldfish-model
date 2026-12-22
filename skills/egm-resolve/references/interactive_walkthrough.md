# Mode: Interactive Walkthrough

Follow this workflow when `Mode` is `walkthrough` (selected interactively or passed explicitly). Skip `Propose Resolutions` Steps 2–3 (`goldfish_review_report.md` pre-patching) completely.

## Execution Constraints

1.  **Read-Only During Discussion (Prompt-Enforced)**: Never edit `TargetFile`
    or any `ReportFile` during the walkthrough loop. All edits to `TargetFile`
    happen only after explicit final confirmation in Section 4. (This boundary
    is prompt-enforced; untrusted review reports or checked-out repository files
    share the host harness's workspace trust boundary.)
2.  **Plain-English & Anti-Sycophancy**: Write concisely in plain English. Never
    agree reflexively or use validating praise. Verify factual questions and
    pushback against `TargetFile` and live repository files before replying.
3.  **Plain-Chat Turn-Taking**: During the per-item loop, end each item with a
    direct question in plain chat rather than a blocking multiple-choice modal,
    so the author can ask clarifying questions, challenge premises, zoom out, or
    revise an earlier decision naturally.
4.  **No Report Dumps in Chat**: Keep per-item cards concise; never paste whole
    review reports into chat.

---

## 1. Intake, Discovery, IDs & Resume Check

1.  **Report Discovery (when `ReportFiles` are omitted)**:
    *   Scan in order: the harness's configured artifact directory (if any), the
        working directory, then `scratch/` for known EGM review reports
        (`consolidated_review_report.md`, `zoom_out_report.md`,
        `comprehension_report.md`, `critic_report.md`,
        `intermediate_zoom_out_report.md`, `implementation_readiness_report.md`,
        `goldfish_review_report.md`).
    *   List every discovered file and ask the user to confirm which report(s)
        and `TargetFile` are in scope before starting.
2.  **Parse Findings & Skip Non-Severity Sections**:
    *   Extract findings labeled `Blocker`, `Major`, or `Nit` across all
        supplied `ReportFiles`.
    *   Skip any section or note that carries no `Blocker`, `Major`, or `Nit`
        severity label (such as `Reviewer Execution Summary`, Stage 6
        Naive-Reader Paraphrase, or `Traceability Matrix`). Record every skipped
        section name for the upfront banner.
    *   **Deterministic Finding IDs**: Keep a finding's explicit ID when unique
        across all supplied reports (for example, `CAI-01` or `S7-DES-1`). When
        generic headings could collide across reports (for example,
        `### [Issue 1]`), qualify the ID as `<report-stem>:<index>` (for
        example, `critic_report:1`, `zoom_out_report:1`).
3.  **Order Queue**:
    *   Queue all `Blocker` items first, then all `Major` items, preserving
        report order within each bucket. Hold `Nit` items aside for Section 4.
    *   Fix `N` to the initial `Blocker + Major` count for progress display
        (`i / N`).
4.  **Resume vs. Start Fresh Check**:
    *   Locate `resolve_decisions.md` in the harness's artifact/scratch
        directory if configured, or the working directory otherwise (if writing
        to the working directory, remind the user not to commit scratch files to
        version control).
    *   If `resolve_decisions.md` already exists on disk, always ask the user
        whether to **resume** from its logged decisions or **start fresh**
        (overwriting it) before writing anything.
    *   If starting fresh (or none exists), create `resolve_decisions.md` using
        the schema in Section 2.
5.  **Upfront Scope Banner**:
    *   Before presenting Item `1 / N`, print a concise banner naming:
        *   `TargetFile` (read-only during walkthrough),
        *   every `ReportFile` under review,
        *   every skipped non-severity section,
        *   queued counts (`X` Blockers, `Y` Majors; `Z` Nits held for end of
            flow), and
        *   the `resolve_decisions.md` path.
    *   **Empty Queue**: If `0` Blockers and `0` Majors exist, print the banner
        and jump directly to Section 4 (Nits check), or exit cleanly to
        `SKILL.md` Step 5 if `0` findings exist overall.

---

## 2. Current-State Decision Ledger (`resolve_decisions.md`)

Maintain `resolve_decisions.md` as a **current-state ledger updated in place**:

*   Each finding `<ID>` has **at most one** entry under `## Item Decisions`.
    When the user revises an earlier decision, edit that item's existing bullet
    in place (optionally noting `(revised)`) so conflicting directives never
    coexist for the same ID.
*   Use strictly three canonical statuses everywhere (ledger, summary tally, and
    apply step):
    *   `RESOLVED`: concrete edit directive to apply to `TargetFile`.
    *   `WAIVED`: intentional no-change or deferred item, with brief rationale.
    *   `AUTO-RESOLVED`: superseded by a logged `Cross-Cutting Directive` or an
        earlier item decision.
*   Tag every item entry with a lightweight **Decision Scope** (`design
    decision` or `implementation detail`):
    *   `design decision`: architectural, scope, or policy trade-offs (Option
        A/B/C calls), `Cross-Cutting Directives`, and `WAIVED` `Blocker`/`Major`
        findings whose rationale should survive future cold Goldfish reviews and
        implementation sessions.
    *   `implementation detail`: tactical or editorial repairs (broken links,
        missing flags/paths, wording/style fixes, and `Nit` items).
    *   Auto-tag each entry silently using these defaults rather than adding an
        extra per-item classification prompt; echo the tag in the confirmation
        line so the author can flip it inline at any time.

```markdown
# Review Walkthrough Decision Log

- **Target:** `<TargetFile>`
- **Source Report(s):** `<ReportFile1>`, `<ReportFile2>`

## Cross-Cutting Directives
- **<Directive Title> (<YYYY-MM-DD>):** <Scope cut or architectural rule and affected areas>

## Item Decisions
- **<ID> (<Blocker|Major|Nit>) [<design decision|implementation detail>] — RESOLVED:** <Concrete edit directive + affected lines/sections>
- **<ID> (<Blocker|Major|Nit>) [<design decision|implementation detail>] — WAIVED:** <Rationale or deferral note>
- **<ID> (<Blocker|Major|Nit>) [<design decision|implementation detail>] — AUTO-RESOLVED:** <Prior directive/item that settled it>

## Nit Policy
- <Walked individually | Batch-apply safe style/typo Nits | Skip all Nits>
```

---

## 3. Per-Item Grounded Discussion Loop

Walk through undecided queued items one at a time:

1.  **Ground Before Presenting**: Re-read the cited lines/sections of
    `TargetFile`—and relevant repository files when the finding makes a
    codebase claim—before presenting Item `i / N`.
2.  **Adaptive Framing**:
    *   *Design, scope, or policy trade-off*: Show the concrete gap with
        file/line references and present 2–3 concrete **Options (A / B / C)**,
        each stating its benefit and explicit cost or counter-argument.
    *   *Objective defect (broken link, missing flag, contradiction)*: State the
        verified defect and propose the direct fix, asking to confirm or adjust.
    *   *Process caveat or weak finding*: Call out upfront why it may be
        contestable or non-blocking.
3.  **Yield in Plain Chat**: End with a direct closing question (calling zero
    editing tools on `TargetFile`).
4.  **Handle Detours, Pushback & Revisions**:
    *   *Clarifying questions or pushback*: Inspect live repository files or
        `TargetFile` before answering, then re-ask for the call on the current
        item.
    *   *Revising an earlier item*: Update that earlier ID's bullet **in place**
        inside `resolve_decisions.md` and confirm before continuing.
    *   *Cross-Cutting Directive / Scope Cut (Dynamic Ripple Pruning)*: Record
        the directive under `## Cross-Cutting Directives`. Immediately evaluate
        remaining items: mark fully obsoleted items `AUTO-RESOLVED` in
        `resolve_decisions.md`, trim partially affected items to their remaining
        sub-issues, and announce every auto-resolved ID and reason in a visible
        inline bullet so the author can veto or revisit any item without an
        extra blocking turn. Keep `N` fixed (skipping pruned items with a brief
        note).
5.  **Record & Advance**: Once the user settles Item `i / N`, update
    `resolve_decisions.md` with its status and auto-assigned scope tag
    (`design decision` or `implementation detail`), echo a 1–2 line
    *"Logged `<ID>` (`<design decision|implementation detail>`): ..."*
    confirmation (so the user can flip the tag inline if desired), and present
    the next undecided item in the same turn.

---

## 4. End-of-Flow Nits Gate & Confirmed Apply

Once all `Blocker` and `Major` items are settled:

1.  **Summary Tally**: Print the counts (`RESOLVED`, `WAIVED`, `AUTO-RESOLVED`)
    and link to `resolve_decisions.md`.
2.  **Nits Gate** (if `Nit` items remain): Ask the user to choose one of three
    options and record the choice under `## Nit Policy`:
    *   **Walk through Nits one by one** using the same Section 3 loop with a
        separate `Nit 1 / K` counter.
    *   **Batch-apply safe style & typo Nits** using the already-loaded
        `ReportFiles` alongside the settled `RESOLVED` directives.
    *   **Skip all Nits** (apply only settled `Blocker`/`Major` directives).
3.  **Explicit Final Confirmation Gate (with Design Decision Persistence)**:
    *   Gather all `RESOLVED` directives, any delegated Nits, and every
        `Cross-Cutting Directive` or `[design decision]` entry (including
        `WAIVED` design decisions whose rationale would otherwise stay only in
        the transient `resolve_decisions.md`).
    *   Plan where to persist each `design decision` rationale in `TargetFile`
        so future cold Goldfish reviewers and implementers do not re-litigate
        settled calls: prefer existing matching sections (`## Alternatives
        Considered` for chosen trade-offs and rejected options, `## Non-Goals`
        for scope cuts or deferred features, or the affected architecture
        section); if `TargetFile` has no matching section, propose a concise
        `## Design Decisions` subsection. Keep `[implementation detail]` entries
        limited to their direct edit (if `RESOLVED`) or ledger-only (if
        `WAIVED`/`AUTO-RESOLVED`).
    *   Present a concise consolidated summary of all planned edits to
        `TargetFile`—calling out persisted `design decision` additions
        distinctly so the author can confirm, trim, or keep any entry
        ledger-only—then yield and wait for explicit user confirmation before
        modifying `TargetFile`.
4.  **Batch Apply & Exit**: Once confirmed, apply all approved edits to
    `TargetFile` using your file-editing tool and return to `SKILL.md` Step 5
    (Post-Resolution Synchronization & Exit).
