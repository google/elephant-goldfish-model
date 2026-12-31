<p align="center">
  <a href="https://egm.dev"><img src="docs/assets/readme-header.svg" width="480" height="116" alt="Elephant-Goldfish Model"></a>
</p>

<p align="center">Design with an elephant. Review with a goldfish.</p>

<p align="center">
  <a href="#install">Install</a> &ensp;·&ensp;
  <a href="#try-your-first-design">Quickstart</a> &ensp;·&ensp;
  <a href="docs/getting_started.md">Documentation</a> &ensp;·&ensp;
  <a href="https://securityscorecards.dev/viewer/?repo=github.com/google/elephant-goldfish-model">OpenSSF Scorecard</a> &ensp;·&ensp;
  <a href="https://egm.dev">Website</a>
</p>

<br>

Develop ideas with context and review documents with fresh eyes. EGM is an open-source plugin for AI assistants.

**Elephant** holds your project context and drafts the specification. **Goldfish** reviewers examine the draft and referenced source material without the earlier conversation, helping expose unstated assumptions and blind spots. **You** make the architectural trade-offs and approve the specification before implementing.

Start with `/egm` and describe your task. It selects or resumes a workflow from the conversation, relevant project context, and supplied documents. Guidance adapts to your stated preferences and familiarity with EGM; approval and review requirements stay the same.

The built-in draft and design-review workflow targets software specifications. For other documents, choose reviewers and standards with `/egm-review-loop` (`/egm:egm-review-loop` in Antigravity and Claude Code). Bootstrap and drift reporting apply to software codebases.

https://github.com/user-attachments/assets/93c799a2-10a3-4266-af02-eb79dd33a9a2

## What a review caught

An EGM maintainer wrote a design for a dashboard feature that compares two weeks of repository star growth. The author and the agent that drafted the design had both read it and thought it was ready. Reviewers working without the earlier conversation documented 11 findings in the [design review report](https://github.com/n3wth/egm-dashboard/blob/6d60eceabafdaa96fbd2f8184eefac21375c51af/docs/ask-analyst/consolidated_review_report.md). Two examples show how the plan changed.

* The plan relied on `npm run build` to check the change, but that build does not bundle the Cloudflare Worker that the change modifies. The reviewer that read the codebase found this, and the plan now includes a separate Worker bundle check before merge.
* The design did not say which star-count sample to use when a day has duplicate or invalid samples. A reviewer that read only the document found the gap, and the design now uses the latest valid sample for each day.

An automated pull request review later found that a chart had lost its standard actions and that the code changed a protected stylesheet. An EGM review does not replace code review or tests.

## Install

Choose your coding agent. Install the complete plugin so its skills can read the reviewer prompts and document standards. This quickstart covers the common hosts. The [install guide](docs/harnesses.md#install) lists every host, its full commands, and its known limits.

### ChatGPT (web or desktop) and Codex desktop

Open the [EGM plugin page](https://chatgpt.com/plugins/plugins_6aeb90f47ec88191a3c107e01d3eb357) and select **Install**.

### Antigravity CLI

```sh
agy plugin install https://github.com/google/elephant-goldfish-model
```

For the **Antigravity App** and **Antigravity for IDEs** (Visual Studio Code extension), run `/plugin` or see the [install guide](docs/harnesses.md#antigravity-app-and-antigravity-for-ides).

### Claude Code

```sh
claude plugin marketplace add google/elephant-goldfish-model
claude plugin install egm@egm
```

### Codex CLI

```sh
codex plugin marketplace add google/elephant-goldfish-model
codex plugin add egm@egm
```

### IBM Bob

```sh
git clone https://github.com/obenedek20/elephant-goldfish-model-bob.git
cd elephant-goldfish-model-bob
./scripts/install_bob.sh
```

Start a new session after installation. For **Claude Cowork**, **ChatGPT Work**, omp, Muse, and other hosts, and for what each host does not support yet, see the [install guide](docs/harnesses.md#install).

Then choose a starting point:

- **You have a design document, README, or PR plan:** [review it against the code](#try-a-60-second-review-on-existing-code).
- **You have an idea and no document yet:** [write your first design](#try-your-first-design).

## Try a 60-second review on existing code

Review an existing design document, README, or PR plan against the live code. The commands below use the `/egm:` prefix for Antigravity (agy CLI) and Claude Code. In Codex, select the corresponding specialist in the skill picker. To let EGM select the workflow, describe the same task with `/egm` (`/egm:egm` in namespaced hosts).

A review requires a session that can create fresh subagents. See [supported environments and verification limits](docs/harnesses.md#support-status--contributing-other-harnesses).

<img src="skills/egm-review/assets/icon.svg" width="20" height="20" align="top" alt=""> **Review an existing document**

```text
/egm:egm-review docs/designs/webhooks.md
```

Use the path to your design doc, or to a PR plan saved as Markdown. Fresh reviewers check the design, its clarity, its fit with the code, and its implementation plan.

The review runs in stages. Each stage writes its findings to a report file, starting with `zoom_out_report.md`, and the agent gives you the path. Read the report, then choose whether to continue to the next stage, update the document first, or pause the review.

<img src="skills/egm-drift-report/assets/icon.svg" width="20" height="20" align="top" alt=""> **Check for drift**

```text
/egm:egm-drift-report docs/designs/
```

The agent compares each document in the folder with the current source code and writes the differences to a dated file named `YYYY-MM-DD_DRIFT_REPORT.md`. For each difference, you decide whether to update the document or the code.

## Try your first design

Open your project in your coding agent and choose a feature that needs design decisions. This example adds webhook delivery: what should happen when a delivery fails, or the same event arrives twice?

The examples use specialist commands. In Antigravity (agy CLI) and Claude Code, add the `/egm:` prefix, for example `/egm:egm-brainstorm`. On agy CLI 1.4.10 an unprefixed name is completed to the prefixed command ([#220](https://github.com/google/elephant-goldfish-model/issues/220)), but 1.4.8 does not ([#196](https://github.com/google/elephant-goldfish-model/issues/196)), so keep the prefix. In Codex, select the corresponding specialist in the skill picker. Brainstorming and review require a session that can create fresh subagents.

<img src="skills/egm-brainstorm/assets/icon.svg" width="20" height="20" align="top" alt=""> **Explore the idea**

```text
/egm-brainstorm Add webhook delivery to this project.
```

Discuss requirements and trade-offs with the agent. Fresh reviewers challenge the proposal, and the agent saves the agreed direction in `concepts_brief.md`. Read the brief and confirm that it matches what you agreed. Then choose to continue to the draft, keep refining the brief, or stop and keep it for later.

<img src="skills/egm-draft/assets/icon.svg" width="20" height="20" align="top" alt=""> **Draft the specification**

```text
/egm-draft
```

The agent turns the brief into `design_draft.md`, pausing after each section for your feedback in chat. Approve each section or ask for changes before the agent writes the next one.

<img src="skills/egm-review/assets/icon.svg" width="20" height="20" align="top" alt=""> **Review the draft**

```text
/egm-review design_draft.md
```

Use the draft path returned by the agent.

Fresh reviewers check the design, its clarity, its fit with the code, and its implementation plan. Each stage writes its findings to a report file and waits for you. Choose which findings to address, either with the agent or by editing the draft yourself. When you approve the design, ask your coding agent to implement it.

See the [workflow guide](docs/getting_started.md) for the full process, including saving approved specifications under `docs/designs/`.

## How it works

<table>
  <thead><tr><th align="left">Role</th><th align="left">Context</th><th align="left">Responsibility</th></tr></thead>
  <tbody>
    <tr valign="top"><td><strong>Elephant</strong></td><td>Your project, requirements, and earlier decisions</td><td>Explore the problem and draft the specification.</td></tr>
    <tr valign="top"><td><strong>Goldfish</strong></td><td>The document and its referenced source material, without the earlier conversation</td><td>Find missing assumptions, unclear requirements, and implementation risks.</td></tr>
    <tr valign="top"><td><strong>You</strong></td><td>The goals and constraints that matter</td><td>Resolve trade-offs, approve the design, and decide what to build.</td></tr>
  </tbody>
</table>

Goldfish reviews require fresh subagent contexts. If your agent cannot create them, EGM stops the review. A review does not replace tests or human judgment. See [supported environments and verification limits](docs/harnesses.md#support-status--contributing-other-harnesses).

By default, EGM works on single-file Markdown design documents under `docs/designs/` (`classic` mode, zero external CLI required). Repositories using OpenSpec can optionally use the same skills in place on OpenSpec Change bundles (`openspec/changes/<slug>/`, `lite` or `full`) when `@fission-ai/openspec` (`>= 1.2.0, < 2.0.0`) is installed on `PATH`; see the [format resolver](resources/formats/resolver.md).

## Choose a skill

Start with `/egm` to select or resume the next workflow. You can also name an action or invoke a specialist directly. You do not have to follow the full sequence.

<table>
  <thead><tr><th align="left">Skill</th><th align="left">Use it to…</th></tr></thead>
  <tbody>
    <tr valign="top"><td width="160" valign="top"><a href="skills/egm/SKILL.md">/egm</a></td><td>Start or resume the next workflow from your task and project context.</td></tr>
    <tr valign="top"><td width="160" valign="top"><img src="skills/egm-brainstorm/assets/icon.svg" width="20" height="20" alt="" align="top">&nbsp;<a href="skills/egm-brainstorm/SKILL.md">Brainstorm</a></td><td>Test an idea and write a concept brief.</td></tr>
    <tr valign="top"><td width="160" valign="top"><img src="skills/egm-draft/assets/icon.svg" width="20" height="20" alt="" align="top">&nbsp;<a href="skills/egm-draft/SKILL.md">Draft</a></td><td>Turn a brief or existing notes into a design document.</td></tr>
    <tr valign="top"><td width="160" valign="top"><img src="skills/egm-resolve/assets/icon.svg" width="20" height="20" alt="" align="top">&nbsp;<a href="skills/egm-resolve/SKILL.md">Resolve</a></td><td>Work through review findings and agree on changes.</td></tr>
    <tr valign="top"><td width="160" valign="top"><img src="skills/egm-bootstrap/assets/icon.svg" width="20" height="20" alt="" align="top">&nbsp;<a href="skills/egm-bootstrap/SKILL.md">Bootstrap</a></td><td>Create or update documentation for an existing codebase.</td></tr>
    <tr valign="top"><td width="160" valign="top"><img src="skills/egm-lite/assets/icon.svg" width="20" height="20" alt="" align="top">&nbsp;<a href="skills/egm-lite/SKILL.md">Lite</a></td><td>Fast-track small iterations, spec revisions, refactors, and bug fixes.</td></tr>
    <tr valign="top"><td width="160" valign="top"><img src="skills/egm-review/assets/icon.svg" width="20" height="20" alt="" align="top">&nbsp;<a href="skills/egm-review/SKILL.md">Review</a></td><td>Review a design with fresh agents across five stages.</td></tr>
    <tr valign="top"><td width="160" valign="top"><img src="skills/egm-review-loop/assets/icon.svg" width="20" height="20" alt="" align="top">&nbsp;<a href="skills/egm-review-loop/SKILL.md">Review&nbsp;loop</a></td><td>Run a configured group of reviewers for a specific review task.</td></tr>
    <tr valign="top"><td width="160" valign="top"><img src="skills/egm-drift-report/assets/icon.svg" width="20" height="20" alt="" align="top">&nbsp;<a href="skills/egm-drift-report/SKILL.md">Drift&nbsp;report</a></td><td>Compare checked-in documents with the current source code.</td></tr>
  </tbody>
</table>

## Learn more

- [Getting started](docs/getting_started.md): the workflow and project layout (classic and optional OpenSpec Change mode).
- [Format resolver](resources/formats/resolver.md): how EGM selects `classic` vs. OpenSpec Change bundles.
- [Setup](docs/harnesses.md): installation, agent capabilities, and known limits.
- [Architecture](https://github.com/google/elephant-goldfish-model/blob/main/docs/designs/architecture.md): how skills and reviewers fit together.
- [Testing](https://github.com/google/elephant-goldfish-model/blob/main/TESTING.md): checks, execution records, and verification limits.
- [Dave Rensin’s original essay](https://medium.com/@drensin/elephants-goldfish-and-the-new-golden-age-of-software-engineering-c33641a48874): the ideas behind EGM.

## Contribute

New to EGM? Pick a [good first issue](https://github.com/google/elephant-goldfish-model/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22).

See the [accessibility statement](https://github.com/google/elephant-goldfish-model/blob/main/ACCESSIBILITY.md)
for accessibility goals, known limits, and how to report barriers.

Read [contributing](https://github.com/google/elephant-goldfish-model/blob/main/CONTRIBUTING.md) for PRs, [issues](https://github.com/google/elephant-goldfish-model/issues) for bugs, and [discussions](https://github.com/google/elephant-goldfish-model/discussions) for questions.

## License

[Apache 2.0](LICENSE). This is not an officially supported Google product.
