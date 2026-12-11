---
name: egm-drift-report
license: Apache-2.0
disable-model-invocation: true
description: >-
  Runs drift detection on all design documents to check for document and
  code consistency. Produces an actionable report with differences. Use when the
  user asks to detect drift or check for consistency across all design documents
  or READMEs in a directory.
metadata:
  logo: assets/icon.svg
---

# Detect Drift In Designs and Code

In Codex or ChatGPT, apply [Codex integration](../../docs/codex.md) preflight
before each phase. Stop and report if unreadable.
In Claude Code or Cowork, read `${CLAUDE_PLUGIN_ROOT}/docs/claude.md` first.

When the user asks to detect drift across all designs or a set of READMEs, the
goal is to identify all instances where the codebase has diverged or failed to
implement the specifications described by those designs or READMEs.

1.  **Check Input & Format Resolution (CLI-Free)**: Load `resources/formats/resolver.md` and the applicable Format Module(s) (built-in `resources/formats/classic.md`, `resources/formats/openspec.md`, or a trusted host-registered descriptor). Never invoke the `openspec` CLI — use host file and search tools only.
    *   Apply the active descriptor's `## Drift Scope` (rejecting `openspec/changes/archive/**`).
    *   If no path is provided: auto-select whichever layout exists (`docs/designs/`, `openspec/specs/`, or a host-registered spec root); if both `docs/designs/` and `openspec/specs/` exist (hybrid repo), ask **one** single-select question (`Audit docs/designs/`, `Audit openspec/specs/`, `Audit both`); if neither exists, ask the user for the target directory.
    *   If an explicit active `openspec/changes/<slug>/` path is provided, audit that single change bundle directly.
2.  **List Documents**:
    *   For `classic` (`docs/designs/`): list design documents (skipping `README.md` and `SITEMAP.md`) or target READMEs.
    *   For `openspec` (`openspec/specs/`): list canonical `openspec/specs/<capability>/spec.md` files sequentially in the active session (do not audit `openspec/changes/**` as drifted docs on zero-argument runs). Inspect active `openspec/changes/<slug>/specs/<capability>/` directory names (excluding `openspec/changes/archive/`) read-only solely to tag overlapping canonical capabilities as `in-flight (openspec/changes/<slug>/)`.
3.  **Analyze**: For EACH specification sequentially in the active session:

    *   **Contextualize**: Read the design document. Identify the intent,
        proposed changes, and specific filenames/symbols mentioned.
    *   **Locate Source**: Find the corresponding source code files in the
        source tree. If paths aren't explicit, use code search or grep to
        locate the relevant classes, functions, or API endpoints mentioned in
        the doc. Prompt the user to add missing links to the document to make
        future detection cheaper.
    *   **Verify**: Read the current state of those source files.
    *   **Detect Drift**: Compare the design vs. reality. Look specifically for:
        *   Missing Features: Logic described in the doc but absent in the code.
        *   Incomplete Models: Dataclasses/Classes/Structs/Protos missing fields
            specified in the design.
        *   Logic Shortcuts: Hardcoded values where dynamic logic was planned.
        *   Architectural Divergence: Implementation using different
            patterns/libraries than proposed.
    *   **Filter**: Report ONLY the differences. Do not describe what is working
        or what matches. If the code matches the design perfectly, output "No
        drift detected."
    *   **Cite Evidence**: For each difference, record the design requirement
        (doc path and line) and the code evidence (file and line, or the
        searches that found nothing). Do not report a difference without both.
    *   **Classify**: Mark each difference as one of:
        *   `Missing implementation`: the design asks for it and the code has
            no trace of it.
        *   `Intentional deviation`: the code differs on purpose. Cite the
            commit, issue, code comment or later design that records the
            choice.
        *   `Unexplained deviation`: the code differs and nothing records why.
    *   **Prioritize**: Rate each difference `High`, `Medium` or `Low` and give
        the reason in one sentence. Rate higher when a reader who trusts the
        design would build something broken, and lower when only wording or
        naming differs.
    *   **Propose**: Recommend one action: `Code change` (implement the
        design), `Design correction` (update the doc to match the code), or
        `Accept deviation` (a maintainer records why the code differs). An
        intentional deviation never gets a code change.

4.  **Report**: Produce a single report listing all discrepancies found.

    *   Append the analysis for each file to `{YYYY-MM-DD}_DRIFT_REPORT.md`
        in the resolved scratch directory (per `resources/formats/openspec.md` Scratch Reports — **never** inside `openspec/`) using your file-writing tool.
    *   Use full repo-relative headings (`## openspec/specs/<capability>/spec.md` for OpenSpec specs, avoiding bare `## spec.md` collisions) and include an `In-flight change: openspec/changes/<slug>/` annotation when an active unarchived change touches that capability.
    *   List findings in priority order, `High` first.
    *   Strict Format:

        ```markdown
        ## <REPO_RELATIVE_SPEC_PATH>

        *   **[<Priority>] <Classification>**: <divergence>
            *   Design: <doc path:line and the requirement>
            *   Code: <file:line, or the searches that found nothing>
            *   Record: <for an Intentional deviation, the commit, issue, code comment or later design that records the choice; omit otherwise>
            *   Priority: <one-sentence reason>
            *   Proposed action: <Code change | Design correction | Accept deviation>
        <Or "No drift detected">
        ```

    *   Do not edit code or design documents. The report proposes changes and
        a human approves them.

5.  **Guidance**

    -   Be rigorous. If a design doc mentions a specific object, field or file
        name and the code doesn't have it, that is a reportable drift. On `classic` design docs and READMEs, double check for reverse coverage (logic absent from the doc); on behavioral OpenSpec `spec.md` files, suppress symbol-level reverse-coverage prompts and audit requirement/scenario fidelity.
    -   Read files liberally to ensure you are looking at the current state
        of the code, not relying on memory.
    -   Process the files sequentially to ensure the tool output buffer doesn't
        overflow.
