<!-- Copyright 2026 Google LLC. SPDX-License-Identifier: Apache-2.0 -->

# Design: Sample Lite Change

## Context

This minimal fixture exercises EGM's OpenSpec `lite` Change profile (no
`tasks.md`).

## Goals / Non-Goals

- **Goals:** Validate `openspec validate --type change --no-interactive --json`
  on a minimal `spec-driven` change bundle.
- **Non-Goals:** Modeling production services or multi-capability migrations.

## Decisions

- Keep the `demo` capability self-contained in a single delta spec file so
  fixture tests run without external dependencies.

## Risks / Trade-offs

- Minimal fixture coverage validates CLI schema compliance and parser behavior,
  not full multi-turn LLM output quality.
