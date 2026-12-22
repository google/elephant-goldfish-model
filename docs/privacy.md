<!-- Copyright 2026 Google LLC. SPDX-License-Identifier: Apache-2.0 -->

# EGM data handling

EGM is a set of skills, reviewer instructions, and local documentation workflows.
The runtime package does not operate a hosted service, database, analytics client,
or telemetry endpoint. It does not require a separate EGM account or credentials.

## Inputs and outputs

The host assistant reads the project files, design documents, prompts, and review
context supplied for the selected task. Those inputs can contain personal or
confidential information. Provide only the files needed for the review.

EGM writes briefs, design documents, OpenSpec Change bundles (when selected),
README files, and review reports to the user's workspace or the host's artifact
storage. Outputs can repeat information from the inputs. Local files persist
until the user deletes them; EGM does not apply an automatic retention period.

## Processing and external services

The selected host processes prompts, files, model responses, and agent activity
under that host's own account settings, terms, and privacy policy. Native agent
calls use the user's host account. EGM does not control host transcript, artifact,
backup, or model-provider retention.

Bootstrap can run local discovery commands and writes formatted Markdown
directly. It records project verification commands for the reader. The skill
instructs agents to leave project formatters, scripts, and tests unexecuted.

When OpenSpec Change mode (`resources/formats/openspec.md`) is selected or
auto-detected, the parent session invokes the user's installed `openspec` CLI
from `PATH` (verified outside the repository root) for scaffolding, template
lookup, and validation. Every `openspec` invocation sets `OPENSPEC_TELEMETRY=0`
(disabling OpenSpec's documented telemetry), `NO_COLOR=1` (plain output
formatting), and `CI=1` (suppressing interactive prompts). EGM relies on
OpenSpec's documented `OPENSPEC_TELEMETRY=0` flag rather than sandboxing
third-party CLI network calls itself. `classic` mode and `/egm-drift-report`
never invoke `openspec`.

Tool permissions remain under the host's control. EGM's runtime declares no MCP
server and installs no permission-approval hook.

## Development tools

The source repository also contains opt-in integration tests and fixture checks.
During `pytest tests/unit`, the OpenSpec fixture tests run automatically
whenever a supported `openspec` binary (`>= 1.2.0, < 2.0.0`) is available on
`PATH` (and fail if absent when `EGM_REQUIRE_OPENSPEC_CLI=1`). Opt-in
integration tests invoke host or format CLIs when explicitly enabled and inspect
outputs produced by their own test sessions to verify reviewer isolation and
fixture compatibility. They are excluded from runtime release packages. Website
and development tooling are also excluded.

## Questions

Use the [issue tracker](https://github.com/google/elephant-goldfish-model/issues)
for general questions. Do not include credentials, private documents, or personal
data in public reports. This notice describes the plugin's data flow; it does
not replace the privacy policies of the host or services the user invokes.
