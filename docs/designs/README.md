# EGM Design Specifications

This directory contains the canonical technical design specifications defining
the Elephant-Goldfish Model (EGM) framework, skills, reviewer personas, and
operational guardrails.

| Document | Author | Primary Component |
| :------- | :----- | :---------------- |
| [whiteboard_check.md](whiteboard_check.md)<br>Proposed optional, off-by-default check before an interactive review concludes: a fresh comprehension Goldfish asks the runner up to three questions from the design alone and lists answers that contradict it, without scores or blocking the conclusion. | [@atrearyan](https://github.com/atrearyan) | [`egm-review`](../../skills/egm-review/SKILL.md), [`comprehension`](../../agents/comprehension.md) (#76) |
| [egm_resolve_walkthrough.md](egm_resolve_walkthrough.md)<br>Draft design extending `egm-resolve` with an Interactive Walkthrough mode alongside Propose Resolutions, branching mode-specific instructions into `skills/egm-resolve/references/`, maintaining an in-place `resolve_decisions.md` ledger across sessions, supporting multi-report intake and inline ripple pruning, and confirming edits before applying. | [@eewing314](https://github.com/eewing314) | [`egm-resolve`](../../skills/egm-resolve/SKILL.md) |
| [fallback_doc_links.md](fallback_doc_links.md)<br>Proposed human-only `https://egm.dev/install` fallback links on unsupported-harness stops, with explicit no-fetch and zero-tracking-parameter unit tests. | [@n3wth](https://github.com/n3wth) | [`execution_instructions.md`](../../resources/execution_instructions.md), [`egm-brainstorm`](../../skills/egm-brainstorm/SKILL.md), [`egm-review`](../../skills/egm-review/SKILL.md), [`egm-review-loop`](../../skills/egm-review-loop/SKILL.md), [`egm-in-chat`](../../openai/skills/egm-in-chat/SKILL.md) (#615) |
| [openspec.md](openspec.md)<br>Implemented native in-place OpenSpec Change-mode (`lite` and `full`) integration via checked-in Format Modules (`resolver`, `classic`, `openspec`), zero new slash commands, multi-file Goldfish fan-out, format-neutral `egm-style` syntax guards, cross-platform CLI fixture verification, and CLI-free dual-format `egm-drift-report`. | [@eewing314](https://github.com/eewing314) | [`resources/formats/`](../../resources/README.md), [`egm-brainstorm`](../../skills/egm-brainstorm/SKILL.md), [`egm-draft`](../../skills/egm-draft/SKILL.md), [`egm-review`](../../skills/egm-review/SKILL.md), [`egm-review-loop`](../../skills/egm-review-loop/SKILL.md), [`egm-resolve`](../../skills/egm-resolve/SKILL.md), [`egm-drift-report`](../../skills/egm-drift-report/SKILL.md) (#383) |
| [egm_router.md](egm_router.md)<br>Proposed shared entry point that selects or resumes existing workflows while preserving approval and capability boundaries. | [@n3wth](https://github.com/n3wth) | `egm` (#327) |
| [muse_routing.md](muse_routing.md)<br>Proposed Muse session routing across skill preambles directing sessions to the harness guide. | [@AshokTechie](https://github.com/AshokTechie) | [Harness integrations](../harnesses.md) (#252) |
| [site_documentation.md](site_documentation.md)<br>Proposed multi-page guide, skill reference, and shared site interface. | [@n3wth](https://github.com/n3wth) | Website and documentation |
| [lite.md](lite.md)<br>Rapid ad-hoc engineering protocol enforcing a decoupled 5-phase state machine with Elephant and Goldfish persona switching for small, rapid iterations, specification revisions, code refactors, and bug fixes. | [@njeunje](https://github.com/njeunje) | [`egm-lite`](../../skills/egm-lite/SKILL.md) |
| [triz_integration.md](triz_integration.md)<br>Draft Soviet TRIZ method integration introducing the Inventive Catalyst persona to eliminate false architectural compromises in `/egm-brainstorm` and Step 5 of `/egm-review`. | [@briansuchy](https://github.com/briansuchy) | [`egm-brainstorm`](../../skills/egm-brainstorm/SKILL.md), [`egm-review`](../../skills/egm-review/SKILL.md) (#37) |
| [ask.md](ask.md)<br>Not planned. Workflow guidance is retained in the getting-started docs. | [@smituparmar01](https://github.com/smituparmar01) | Historical `egm-ask` proposal (#175) |
| [skill_icons.md](skill_icons.md)<br>Canonical skill artwork shared by plugins, the README, and the website. | [@n3wth](https://github.com/n3wth) | Skill presentation |
| [runtime_packaging.md](runtime_packaging.md)<br>Implemented runtime package boundaries, permissions, and validation. | [@n3wth](https://github.com/n3wth) | Runtime packaging implementation (#136) |
| [releases.md](releases.md)<br>Implemented versioned archives, checksums, and manual release procedure. | [@n3wth](https://github.com/n3wth) | Release implementation (#137) |
| [claude_release_branch_distribution.md](claude_release_branch_distribution.md)<br>Draft publication of the attested Claude runtime to a generated branch for directory submission. | [@n3wth](https://github.com/n3wth) | Claude directory publication (#121) |
| [architecture.md](architecture.md)<br>System architecture of the EGM framework covering component models, end-to-end dataflow, and agent lifecycle. | [@quinnjim](https://github.com/quinnjim), [@eewing314](https://github.com/eewing314) | [EGM Framework Architecture](../../README.md) |
| [brainstorm.md](brainstorm.md)<br>Fast zero-doc ideation tool using a 7-lens Goldfish swarm to audit and stress-test early concepts before drafting. | [@briansuchy](https://github.com/briansuchy) | [`egm-brainstorm`](../../skills/egm-brainstorm/SKILL.md) |
| [feature_artifact_folders.md](feature_artifact_folders.md)<br>Proposed numbered, per-feature workspace folders for briefs, drafts, and review artifacts. (#448) | [@Aaravkhanal](https://github.com/Aaravkhanal) | [`egm-brainstorm`](../../skills/egm-brainstorm/SKILL.md), [`egm-draft`](../../skills/egm-draft/SKILL.md), [`egm-review`](../../skills/egm-review/SKILL.md) |
| [draft.md](draft.md)<br>Iterative section-by-section specification drafting protocol and semantic boundary definitions. | [@quinnjim](https://github.com/quinnjim), [@eewing314](https://github.com/eewing314) | [`egm-draft`](../../skills/egm-draft/SKILL.md) |
| [drift_report.md](drift_report.md)<br>Automated scanner to detect and report divergence between checked-in design specifications and live codebase implementations. | [@quinnjim](https://github.com/quinnjim) | [`egm-drift-report`](../../skills/egm-drift-report/SKILL.md) |
| [bootstrap.md](bootstrap.md)<br>Bottom-up recursive bootstrapping and sentinel-block upserting of documentation across package and repository trees. | [@briansuchy](https://github.com/briansuchy) | [`egm-bootstrap`](../../skills/egm-bootstrap/SKILL.md) |
| [review.md](review.md)<br>Multi-stage verification protocol and automated resolution engine using isolated Goldfish reviewer personas. | [@tearseb](https://github.com/tearseb), [@briansuchy](https://github.com/briansuchy) | [`egm-review`](../../skills/egm-review/SKILL.md) |
| [synthesizer.md](synthesizer.md)<br>Intermediate orchestration subagent to coordinate swarm fan-out, deduplicate critiques, and normalize link citations. | [@briansuchy](https://github.com/briansuchy) | [`synthesizer`](../../agents/synthesizer.md) |
| [additional-harnesses.md](additional-harnesses.md)<br>Proposed support for Cursor, OpenCode, and Copilot CLI. Maintainer scope approval is pending. | [@n3wth](https://github.com/n3wth) | [Harness integrations](../harnesses.md) |
| [windsurf_support.md](windsurf_support.md)<br>Proposed experimental Windsurf (Devin Desktop) workspace routing and Goldfish isolation boundary. | [@n3wth](https://github.com/n3wth) | [Harness integrations](../harnesses.md) (#376) |
| [opencode_v2_guard.md](opencode_v2_guard.md)<br>Proposed experimental OpenCode V2 output with a guard plugin for reviewer isolation and review completion; support remains unverified. | [@Israel-Kli](https://github.com/Israel-Kli) | [Harness integrations](../harnesses.md) (#282) |
| [multi_harness_support.md](multi_harness_support.md)<br>Proposed integration requirements and verification gates for Hermes Agent, OpenClaw, and Delta; native support remains unverified. | [@Seburan](https://github.com/Seburan), [@yathamsriram243-blip](https://github.com/yathamsriram243-blip) | [Harness Architecture](../harnesses.md) |
| [plugin_listing_presentation.md](plugin_listing_presentation.md)<br>Proposed listing text, starter prompts, and packaged skill assets without workflow-body changes. | [@n3wth](https://github.com/n3wth) | Plugin presentation (#122) |
| [egm_chat.md](egm_chat.md)<br>Proposed document-first skill (`egm-in-chat`) in one OpenAI plugin for ChatGPT web and desktop, with capability checks, same-context critique, and evaluation evidence. | [@n3wth](https://github.com/n3wth) | `egm-in-chat` (#414, #460) |
| [managed_agents_eval.md](managed_agents_eval.md)<br>Proposed Managed Agents behavioral evaluation harness targeting Google Cloud Managed Agents (`claude.googleapis.com`), private GCS output storage, and private Google Cloud execution. | [@n3wth](https://github.com/n3wth) | Managed Agents evaluation harness ([#558](https://github.com/google/elephant-goldfish-model/issues/558), [#559](https://github.com/google/elephant-goldfish-model/issues/559), [#494](https://github.com/google/elephant-goldfish-model/issues/494)) |

## Declined Directions

Proposals declined without an active implementation track:

*   **MCP server**: Not planned (2026-12-01, [#553](https://github.com/google/elephant-goldfish-model/issues/553), [#568](https://github.com/google/elephant-goldfish-model/pull/568)). EGM does not ship or
    require an MCP server. See
    [Alternatives Considered](architecture.md#alternatives-considered).
*   **Mandatory third-party CLIs and default format replacement**: Not planned
    (2026-12-01, [#450](https://github.com/google/elephant-goldfish-model/pull/450)). Optional format integrations require design review and must
    keep Markdown workflows working without forced CLI installs. See
    [Alternatives Considered](architecture.md#alternatives-considered).
*   **Separate `/egm-ask` skill**: Not planned ([#175](https://github.com/google/elephant-goldfish-model/issues/175), [#298](https://github.com/google/elephant-goldfish-model/pull/298)). See
    [ask.md](ask.md).

## Scope Limits

*   **Browser operation** ([#270](https://github.com/google/elephant-goldfish-model/issues/270)).
    The host owns browser actions and permissions. EGM reviewers can use
    screenshots and DOM snapshots supplied as evidence. Revisit a dedicated
    EGM command if a reproducible review needs live browser state and the host
    cannot supply adequate evidence within its permission model.
*   **Plugin packaging** ([#345](https://github.com/google/elephant-goldfish-model/issues/345),
    [#606](https://github.com/google/elephant-goldfish-model/issues/606)).
    Keep the existing whole-plugin release pipeline and let onboarding delegate
    to native installers. Revisit Agent Package Manager (APM) when a concrete
    host install gap and a verified whole-plugin installation justify
    maintaining a second package path.
*   **Artifact folders** ([#448](https://github.com/google/elephant-goldfish-model/issues/448),
    [#110](https://github.com/google/elephant-goldfish-model/issues/110)).
    Keep artifact locations explicit and configurable. Selecting the highest
    numbered folder can pick another feature's design during parallel work.
    Revisit folder conventions if contributors show recurring collisions that
    explicit paths cannot resolve.
*   **Pull request evidence** ([#530](https://github.com/google/elephant-goldfish-model/issues/530),
    [#534](https://github.com/google/elephant-goldfish-model/pull/534)).
    Use the [pull request template](../../.github/PULL_REQUEST_TEMPLATE.md) and
    link the relevant review reports. Revisit automation when contributors
    show repeated manual work the template leaves behind.
*   **Bug diagnosis** ([#294](https://github.com/google/elephant-goldfish-model/issues/294)).
    Use the host for root-cause investigation. Revisit a separate diagnosis
    skill if a blinded comparison shows better root-cause analysis on the same
    failures than the host workflow.
*   **Pre-commit review** ([#295](https://github.com/google/elephant-goldfish-model/issues/295)).
    Use [`egm-lite`](../../skills/egm-lite/SKILL.md) for general diff review.
    Keep #295 open to evaluate staged-index review in Lite, including when the
    index differs from the working tree. Track approved-design conformance
    separately in [#436](https://github.com/google/elephant-goldfish-model/issues/436).
