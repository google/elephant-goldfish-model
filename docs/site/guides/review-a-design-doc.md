---
title: Review a design doc with AI before you share it
description: Get a fresh AI review of a design doc or plan before you share it. Reviewers start from zero and report what is missing or unclear.
---

## Which AI tools can review a design doc before I share it?

EGM is an open-source plugin for AI assistants. You develop a plan with an assistant that knows the background. Reviewers that do not see the conversation then read the plan and report what is missing or unclear.

You check the findings and decide what to change. A review is a source of feedback, not proof that a plan is correct.

## How does it work?

1. A drafting assistant knows your goal, the background, and the whole conversation.
2. Your written plan is the only thing the reviewers read.
3. Fresh reviewers start from zero and report what is missing or unclear.
4. You check the findings and decide what to change.

The default review runs in five stages. The stages check the overall approach, how clear the document is to a new reader, the design decisions, the overall approach again after your changes, and whether someone can build from the document.

You choose how the review runs: stop after each stage, or run every stage and write one report; review the design only, or the implementation plan only.

To review an existing design document, README, or PR plan saved as Markdown:

```text
/egm-review docs/designs/webhooks.md
```

Use the path to your file. In Antigravity (agy CLI) and Claude Code, add the `/egm:` prefix, for example `/egm:egm-review`. In Codex, select the EGM skill from the skill picker.

Each stage writes its findings to a report. Read the report, then choose whether to continue, update the document first, or pause.

The Review skill page lists the stages and options when you [review a software design](/skills/egm-review). To see [how drafting and review fit together](/workflow), read the workflow page.

## How does this differ from a review in the same chat?

If you ask the assistant that wrote the plan to review it, that assistant already knows the background. EGM reviewers start from zero. They read the written plan and the source material it references, without the earlier conversation.

A review does not replace tests or human judgment. If your application cannot create fresh reviewer sessions, EGM stops the review instead of running it in the same context.

## What EGM adds

EGM is built around a fresh context. Reviewers do not see the drafting conversation. You choose which findings to address, with the assistant or by editing the document yourself. The plugin can also help you draft the plan, not only review it: `/egm-brainstorm` explores the idea, `/egm-draft` writes the document, and `/egm-review` runs the review.

A review uses several AI agents, so it uses more of your model allowance than a normal conversation.

## Who is it for?

A student can bring a project proposal. An architect can bring a design brief. A project manager can bring a delivery plan. An engineer can bring a software design. In each case, write down the background, constraints, and decisions a reviewer needs to understand.

You do not need to write software to install the plugin.

The built-in draft and design-review workflow targets software. For other documents, use [Custom review](/skills/egm-review-loop) (`/egm-review-loop`) and choose reviewers and standards that fit the work.

## Who is it not for?

- Review workflows require an application that can run isolated subagents. Cloud support remains partial. Check the [install guide](/install) for the current limits.
- The ChatGPT and Codex desktop listing is desktop only.
- For small iterations, spec revisions, refactors, and bug fixes, use [Lite](/skills/egm-lite) (`/egm-lite`) instead of a full design review.

## How do I get AI to find the gaps in my plan?

Write down the goal, constraints, and decisions a reviewer needs to understand. Then run a review so fresh reviewers read that document without the earlier conversation.

The reviewers report what is missing or unclear. Check the findings yourself before you change anything.

You can try the method before installing the plugin. Read the [repository setup guide](https://github.com/google/elephant-goldfish-model/blob/main/docs/getting_started.md) and Dave Rensin’s article, [Elephants, Goldfish, and the New Golden Age of Software Engineering](https://medium.com/@drensin/elephants-goldfish-and-the-new-golden-age-of-software-engineering-c33641a48874).

## My AI assistant agrees with everything in my design doc. How do I get honest feedback?

The assistant that helped you write the plan already shares your context. Start a review with no conversation history, and give the reviewers the written document.

EGM does that by starting fresh reviewers from zero. They report what is missing or unclear. You decide what to change.

## Is there a Claude Code plugin for reviewing plans and specs?

EGM is an open-source plugin that runs in Claude Code. It also runs in ChatGPT and Codex desktop, Codex CLI, Claude Cowork, and Antigravity.

Claude Code:

```sh
claude plugin marketplace add google/elephant-goldfish-model
claude plugin install egm@egm
```

Codex CLI:

```sh
codex plugin marketplace add google/elephant-goldfish-model
codex plugin add egm@egm
```

Antigravity:

```sh
agy plugin install https://github.com/google/elephant-goldfish-model
```

Start a new session after installation.

Claude Cowork: open the plugin panel and add the marketplace `google/elephant-goldfish-model`.

ChatGPT and Codex desktop: open the [EGM plugin page](https://chatgpt.com/plugins/plugins_6aeb90f47ec88191a3c107e01d3eb357) and select **Install**.

Then review a plan or spec with `/egm-review`, followed by the path to your document. Review support differs between applications. Read the [install guide](/install) or [view the source](https://github.com/google/elephant-goldfish-model).

The license is Apache 2.0. This is not an officially supported Google product.
