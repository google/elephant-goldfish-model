---
description: Route to canonical skills/egm-lite/SKILL.md without copied skill text.
---

1. Read `skills/egm-lite/SKILL.md` from the EGM package root.
2. Execute the skill, running active-session Elephant steps in the parent session.
3. Preserve all required human approval pauses and output boundaries from `skills/egm-lite/SKILL.md`.
4. Require fresh-context, read-only subagents that receive zero parent history before running Goldfish review steps (Sections 2B and 4). If the host agent cannot provide them, stop immediately and report that a same-context review is not a Goldfish review (`egm-lite` Section 2B then offers its `SKILL.md` checklist `exec` fallback; Section 4 invokes no write or shell tools).
5. Launch each reviewer with the host's read-only subagent profile. Never use a write-capable profile and never resume a reviewer. Reviewers return findings as text; only the parent writes files, within the outputs and approval gates `skills/egm-lite/SKILL.md` defines.
