<!-- Copyright 2026 Google LLC. SPDX-License-Identifier: Apache-2.0 -->

## ADDED Requirements

### Requirement: Demo Greeting Output

The demo formatter SHALL return a deterministic plain-text greeting for any
non-empty subject name.

#### Scenario: Format greeting for a valid subject
- **GIVEN** a non-empty subject name `"world"`
- **WHEN** the caller invokes the demo formatter
- **THEN** the formatter returns `"Hello, world!"`
