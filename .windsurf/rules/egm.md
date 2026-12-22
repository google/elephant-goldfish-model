---
trigger: model_decision
description: Route EGM requests to shared skills. Require fresh-context isolation for Goldfish reviews.
---

# EGM Routing and Isolation Contract (Experimental)

1. Require a workspace-root checkout. Resolve all EGM workflows from `skills/<skill-name>/SKILL.md`, `agents/*.md`, `resources/document_standards/*.md`, and `resources/formats/resolver.md` (with `classic.md` or `openspec.md`) at the repository root without copied skill text.
2. Preserve all human approval pauses and file-output boundaries from each `SKILL.md`.
3. Run `egm` routing, `egm-draft`, `egm-resolve`, `egm-drift-report`, and `egm-lite` active-session Elephant steps in the active session; in `egm-bootstrap`, run scout steps inline when no subagent tool exists.
4. Run Goldfish review steps (`egm-brainstorm`, `egm-review`, `egm-review-loop`, and `egm-lite` Sections 2B and 4) only with fresh-context, read-only subagents that receive zero parent history. If the host agent cannot create these subagents, stop immediately and report that a same-context review is not a Goldfish review (`egm-lite` Section 2B then offers its `SKILL.md` checklist `exec` fallback; all other review paths invoke no file-write or shell tools).
5. Launch every Goldfish reviewer with the host's read-only subagent profile (`subagent_explore` in the Devin CLI). Never give a reviewer a write-capable profile and never resume a reviewer. Reviewers return findings as text. Only the parent runs `openspec` CLI commands. Only the parent writes files: the outputs that `SKILL.md` assigns to it, or a file the user asks for, after the user approves the write.
