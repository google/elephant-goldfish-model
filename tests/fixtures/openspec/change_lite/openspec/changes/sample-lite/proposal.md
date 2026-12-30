<!-- Copyright 2026 Google LLC. SPDX-License-Identifier: Apache-2.0 -->

# Proposal: Sample Lite Change

## Why

Provide a minimal valid OpenSpec Change bundle fixture so automated tests can
verify EGM's Change-mode validation contract against `@fission-ai/openspec`.

## What Changes

- Add the `demo` capability specifying a deterministic plain-text greeting
  formatter.

## Capabilities

### New Capabilities

- `demo`: Deterministic plain-text greeting formatter for subject names.

### Modified Capabilities

- None.

## Impact

- Test fixture only; no runtime code or packaged plugin files are affected.
