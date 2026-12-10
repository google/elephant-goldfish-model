# Fallback documentation links for unsupported harnesses

- **Author:** @n3wth
- **Status:** Proposed
- **Date:** 2026-12-04
- **Scope issue:** #615

## Overview

Add a clean, human-only link to `https://egm.dev/install` on unsupported-harness stop paths.
Keep normal workflow execution and generated artifacts free of external links.
Test that each fallback link has a no-fetch instruction and that `skills/`,
`openai/skills/`, `agents/`, and `resources/` contain no `utm_*` parameters.

## The Problem

Subagent-requiring skills (`egm-brainstorm`, `egm-review`, and `egm-review-loop`) stop when a host lacks fresh-context subagents.
Today, those stop paths reference local repository files such as `docs/harnesses.md`.
Users in ChatGPT web, Claude Cowork, or partial installs cannot open relative repository paths.
They hit a dead end without knowing which desktop or command-line hosts support full Goldfish reviews.

At the same time, adding general guidance links or tracking parameters inside `skills/` introduces real failure modes.
Agents that auto-fetch URLs waste tokens and break on offline or sandboxed hosts.
Query parameters such as `utm_*` in open-source skill text erode user trust and risk plugin store rejection.

## Goals

- Point users who hit an unsupported-harness stop to `https://egm.dev/install`.
- Mark every website link in bundled skill text as human-only so agents do not fetch it.
- Keep normal happy-path execution and generated design artifacts free of website links.
- Preserve one shared `skills/` tree with no per-harness skill forks.
- Enforce zero `utm_*` tracking parameters across `skills/`, `openai/skills/`, `agents/`, and `resources/` in unit tests.

## Non-Goals

- Add runtime network requests, remote servers, or plugin telemetry.
- Add `egm.dev` links to normal workflow steps, chat footers, or generated Markdown artifacts.
- Fork skill prose per harness or ask models to synthesize dynamic query parameters.
- Change `egm.dev` website pages, analytics configuration, or plugin manifests.
- Change the no-subagent branches in `egm-lite`. Its pre-implementation
  fallback and final review stop are part of a separate engineering workflow.

## Critical User Journeys

### Unsupported host stop in a review or brainstorm skill

- **Given:** A user runs `egm-brainstorm`, `egm-review`, or `egm-review-loop` in a host with no subagent tool.
- **When:** The skill detects the missing subagent capability and stops.
- **Then:** The assistant explains that a same-context review is not a Goldfish review.
- **Then:** The assistant shares `https://egm.dev/install` so the user can view supported applications and full-plugin installation steps.
- **Then:** The assistant does not fetch `https://egm.dev/install`.

### Independent review request in ChatGPT web

- **Given:** A user runs `egm-in-chat` in ChatGPT web and asks for independent reviewers or repository work.
- **When:** The skill checks available tools and sees that those capabilities are absent.
- **Then:** The assistant names the missing capability and offers same-context critique from pasted or attached text.
- **Then:** The assistant shares `https://egm.dev/install` without fetching it.

## Technical Plan

Update the unsupported-harness stop wording in five bundled Markdown files:

1. `resources/execution_instructions.md`: Under Subagent Delegation (Goldfish Isolation), tell the agent to share `https://egm.dev/install` when no subagent tool exists. State that the link is human-only and must not be fetched.
2. `skills/egm-brainstorm/SKILL.md`: Add the same human-only `https://egm.dev/install` sentence and no-fetch rule to the Delegation stop path.
3. `skills/egm-review/SKILL.md`: Add the same human-only `https://egm.dev/install` sentence and no-fetch rule to the inline no-subagent fallback in Execution Constraints and Delegation.
4. `skills/egm-review-loop/SKILL.md`: Add the same human-only `https://egm.dev/install` sentence and no-fetch rule to the Delegation stop path.
5. `openai/skills/egm-in-chat/SKILL.md`: In the Boundaries missing-capability clause, allow sharing `https://egm.dev/install` for supported applications and full-plugin installation, marked human-only and no-fetch.

Add a focused unit test module `tests/unit/test_fallback_doc_links.py` that checks:

1. Each of the five files above contains `https://egm.dev/install` and a no-fetch instruction (`do not fetch`).
2. No file under `skills/`, `openai/skills/`, `agents/`, or `resources/` contains `utm_` query parameters.

Existing tests (`test_skill_load_limits.py`, `test_link_integrity.py`, `test_packaging.py`, and `test_chatgpt.py`) check byte limits, link integrity, and archive parity.

## Alternatives Considered

### Add website guidance links with UTM parameters during normal execution

- **Pros:** Surfaces documentation links on every skill run.
- **Cons:** Agent `web_fetch` calls waste tokens and fail offline, tracking parameters in Apache-2.0 skill text damage developer trust, and link-stuffing risks third-party store rejection.
- **Reason for Rejection:** Rejected by author. Links belong only on blocked capability states, with zero tracking parameters and zero runtime fetches.

### Run a remote MCP server for plugin telemetry

- **Pros:** Measures invocations directly across hosts that support MCP.
- **Cons:** Adds server infrastructure, privacy scope, and runtime network dependencies.
- **Reason for Rejection:** Already declined in [README.md](README.md#declined-directions) (#553, #568).

### Keep relative `docs/harnesses.md` pointers only

- **Pros:** Requires zero edits to skill files.
- **Cons:** Leaves web and partial-install users with an unopenable relative path when a skill stops.
- **Reason for Rejection:** Rejected by author. Blocked users need a working canonical URL.

## Verification Plan

- Run `python3 -m pytest tests/unit` across the full unit suite, including `test_fallback_doc_links.py`, `test_skill_load_limits.py`, `test_link_integrity.py`, `test_packaging.py`, and `test_chatgpt.py`.
- Run `git diff --check` to check formatting.
- Check that all modified files stay within skill load size limits and contain no tracking query parameters.
