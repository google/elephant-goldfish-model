---
trigger: model_decision
description: Route Elephant-Goldfish Model (EGM) /egm-* and egm-lite phase requests (checklist, exec, review, goldfish) to shared skills; enforce fresh-context Goldfish isolation.
---

# Elephant-Goldfish Model (EGM) Routing and Isolation Contract

1. Require an `elephant-goldfish-model` workspace-root checkout (stop and report if `./skills/` is absent; see `docs/harnesses.md` for Windsurf / Devin Desktop / Devin CLI scope). Read canonical `skills/<skill-name>/SKILL.md`, `agents/*.md`, `resources/**`, and `docs/*.md` from the repository root, and `references/*` relative to `skills/<skill-name>/`.
2. Preserve all human approval pauses and positive/negative file-output boundaries from each `SKILL.md` and `resources/execution_instructions.md`.
3. Run active-session Elephant steps (`egm-draft`, `egm-resolve`, `egm-drift-report`, and `egm-lite` planning, `exec`, and triage phases) in the parent session. In `egm-bootstrap`, keep orchestration and contract writes in the parent; run `goldfish-explorer` scout steps on the read-only subagent profile when subagents exist, or inline when none exist.
4. Bypass `egm-synthesizer` via direct dispatch from the parent. Run Goldfish review dispatches (`egm-brainstorm` Step 2, `egm-review`, `egm-review-loop`, and `egm-lite` Sections 2B and 4) only with fresh-context, read-only subagents: if unavailable, stop the review immediately and report that a same-context review is not a Goldfish review (`egm-lite` Section 2B then offers its `SKILL.md` checklist `exec` fallback; other review paths invoke no file-write or shell tools).
5. Launch every Goldfish reviewer or read-only scout one-shot with the host's read-only subagent profile (`subagent_explore` in the Devin CLI), passing any persona's resolved `agents/<file>.md` path (matched by `name` frontmatter), and never resume a reviewer. Reviewers return findings as text; only the parent writes files, strictly within the outputs and approval gates each `SKILL.md` defines.
