# EGM Setup & Workflow Guide

## Background

The **Elephant-Goldfish Model (EGM)** is an implementation of Spec-Driven
Development (SDD) based on Dave Rensin's foundational article
[Elephants, Goldfish, and the New Golden Age of Software Engineering](https://medium.com/@drensin/elephants-goldfish-and-the-new-golden-age-of-software-engineering-c33641a48874).

A general recommendation: start with the core philosophy before diving into the
tools. Going through the conversational sequence once or twice, especially if
you are unfamiliar with LLMs, will expose you to LLM quirks and develop your
intuition for using them.

If you do nothing else with EGM, do that a few times to see if you're getting
better responses out of the LLMs than you were before. Other than your time,
it's free, you don't have to install anything, and the instructions are labeled
1 to N.

If you like what that's doing for you, you'll start to notice some things. You
won't like copy-pasting your prompts all the time. You'll see some repetition
and wish the LLM could just do steps 1 to X on its own. The EGM framework is a
result of that. A bunch of people that practiced it for a while noticed some
emerging patterns and tried to make it easier to get started with fewer steps.

## Runtime Setup

The EGM skills and personas are packaged as a plugin for **Antigravity**, **Claude Code**, **Claude Cowork**, **OpenAI Codex**, and **ChatGPT Work** (see [Harnesses](harnesses.md) for installation instructions).

1.  **Skills**: The skills in `skills/` can be installed via the plugin/extension
    manifest. This guide shows their commands without a prefix (e.g.
    `/egm-brainstorm`, `/egm-draft`, `/egm-review`); see
    [Try your first design](../README.md#try-your-first-design) for how to
    invoke them in Antigravity (agy CLI), Claude Code, and Codex, such as the
    `/egm:` prefix.
2.  **Personas**: The prompts in `agents/` define isolated system instructions
    for subagents.

### Check Your Install

A valid manifest does not prove that the skills can reach their personas and
standards. To check an install without changing it, run the read-only diagnostic
from a checkout of the same version as the install:

```sh
python3 scripts/check_install.py --root <install folder>
```

Add `--host claude` or `--host openai` to also require that host's runtime
files. The release ZIPs do not include `scripts/`, so run it from a checkout of
the same version, which works only for releases that contain
`scripts/check_install.py`. If the versions differ, the file and host checks
report `UNKNOWN`, because the comparison could not run.

The exit code is 1 only when a check reports `FAIL`. `UNKNOWN` findings exit 0,
so a script that needs to know whether the files were compared should read
`files_compared` in the `--json` output. There, `ok` is true only when the files
were compared and nothing failed.

Install folders:

- **Claude Code**: the version folder
  `~/.claude/plugins/cache/<marketplace>/egm/<version>/`
  (see [Claude Code](claude.md)).
- **Antigravity**: `~/.gemini/config/plugins/egm/`
  (see [Harnesses](harnesses.md#antigravity-app-and-antigravity-for-ides)).
- **Codex and ChatGPT**: no folder is documented. Pass the folder your host
  reports, or the unpacked release ZIP.

A host CLI on your `PATH` only shows that the CLI exists, not that EGM is
installed in it, and static checks cannot show that reviewers start with fresh
context. Use the live probe in `TESTING.md` in the repository for that.

## Main Workflow

While EGM has a "main workflow", this process is not a prescription. The skills
are designed to be fluid. You can and should reach for them out of order if that
suits your needs.

The general goal is to have:

*   Code that does what you want
*   Documentation that explains why the code exists the way it does

You may find yourself going back and forth between skills to solve your problem
at hand, and this is encouraged. Do not forcibly use the design-first process if
you believe you can one-shot a simple bug fix. Use the right tool for the job.

Use whichever skill serves your immediate bottleneck.

**Specification formats (`classic` and optional OpenSpec Change mode)**: By
default, EGM writes single-file Markdown design documents under
`docs/designs/<feature>.md` (`classic` mode, zero external CLI required). If
your repository uses OpenSpec (or you choose OpenSpec at the format selector in
[Format resolver](../resources/formats/resolver.md)), the same skills operate in
place on OpenSpec Change bundles under `openspec/changes/<slug>/`—either `lite`
(`proposal.md`, delta `specs/<capability>/spec.md`, `design.md`) or `full`
(adding `tasks.md` and Implementation Readiness review). OpenSpec authoring,
CLI-backed review, and resolution require `@fission-ai/openspec`
(`>= 1.2.0, < 2.0.0`) on `PATH`; see
[Harnesses](harnesses.md#support-status--contributing-other-harnesses)
for fallback behavior when the CLI or shell is unavailable.

### Core Loop

The "core" workflow looks like:

1.  **`/egm-brainstorm`**: Start an upstream ideation session. This command
    prompts the developer to clarify the concept, then spawns a multi-lens Goldfish
    swarm to stress-test the concept and generate a structured `concepts_brief.md`
    artifact (and optionally publish a `classic` RFC or initialize
    `openspec/changes/<slug>/proposal.md` at Step 4).

2.  **`/egm-draft`**: Drafts a specification. Turns a concept brief or initial
    idea into a formal markdown design doc under `docs/designs/`, section by
    section, or drafts an OpenSpec Change bundle under
    `openspec/changes/<slug>/`, stage by stage.

3.  **`/egm-review`**: Reviews a design or OpenSpec Change bundle with
    **Goldfish**. Performs a multi-stage review in fresh, zero-context sessions
    to validate completeness, clarity, self-containment, and readiness (skipping
    Implementation Readiness cleanly when `tasks.md` or a detailed plan is
    absent).

    This will provide *a lot* of feedback by design. Take what you think is
    relevant. Ignore the rest. In `classic` mode, a review of all five stages
    runs at least 10 reviewer subagents (OpenSpec Change mode skips
    `egm-structural`, running 9 in `full` and 6 in `lite`), which takes time and
    tokens; see
    [What does a review cost, and how long does it take?](faq.md#q-what-does-a-review-cost-and-how-long-does-it-take).

4.  **Human Review**: Send a Pull Request with your design to another human. EGM
    does not replace human oversight, but encourages it. Human reviews are
    essential for ensuring long-term product consistency and prioritization.

5.  **Implement**: Tell AI to build to the plan. The instructions on how to
    implement it should be in your design doc or `tasks.md`. If the LLM makes a
    minor mistake, feel free to fix it yourself, or ask the LLM to make point
    fixes. If it is wildly off, update the specification and try again.

    > NOTE: Every team is going to have different skills that are relevant to
    > their implementation phase. Readability and style guides, profiling tools,
    > testing strategies, etc. EGM is not opinionated here. Add your skills to
    > your implementation plan!

## What to Run Next

When you return to a project, use the artifacts below to find the step to
continue. Check the working directory, your configured
[artifact directory](harnesses.md#artifact-directory), and `scratch/`.
Designs live in `docs/designs/` (or OpenSpec Change bundles in
`openspec/changes/<slug>/`).

A file shows that a step started, not that it finished. Match reports to the
design you mean; they may be partial or left over from another run. These are
starting points, not a required sequence.

| Artifact (written by) | Next step |
| :------------------- | :-------- |
| No artifacts or design yet | `/egm-brainstorm` for a new idea, or `/egm-bootstrap` to document existing code |
| `concepts_brief.md` (`/egm-brainstorm`) | Review the brief, then use `/egm-draft`. It can also start from notes or `discussion_summary.md` |
| `design_draft.md` (`/egm-draft`) | Continue the draft until it is ready to save as `docs/designs/<feature>.md` |
| `docs/designs/<feature>.md` or `openspec/changes/<slug>/` | Use `/egm-review <path>` when the design or Change bundle is ready for review (or `/egm-draft openspec/changes/<slug>/` to finish remaining OpenSpec stages) |
| `zoom_out_report.md`, `comprehension_report.md`, `critic_report.md`, `intermediate_zoom_out_report.md`, `implementation_readiness_report.md`, or `consolidated_review_report.md` (`/egm-review`) | Check where the review stopped. Continue its pending step, or use `/egm-resolve` on findings from a completed review |
| `goldfish_review_report.md` (from `/egm-review` or `/egm-resolve`) without `Status: resolved` | Return to the pending resolution step, or use `/egm-resolve` on the report |
| `goldfish_review_report.md` with `Status: resolved` | Confirm the target and that the full review finished. `/egm-review` can resolve findings before later stages run. Send the design for human review, then implement after approval |

Before implementing, confirm which design is in scope, that no review or
resolution step is pending, and that a human approved the design. A saved
design or resolved report alone does not establish approval.

Commands above use the same [host-specific forms](../README.md#try-your-first-design)
as the core loop. For a different task, choose from the
[skill descriptions](../README.md#choose-a-skill) instead of inferring a stage from files.

## Get Help with Setup

Start with the [harness guide](harnesses.md) and its linked instructions for
your application. If a skill is missing, check that installation and the
command form first. If a reviewer cannot read its persona or standards, check
the application's read permissions. A Goldfish review requires fresh-context
subagents; without them, stop and use a supported application.

For a usage question the guides do not answer, use
[Discussions Q&A](https://github.com/google/elephant-goldfish-model/discussions/categories/q-a).
For a failure, [open an issue](https://github.com/google/elephant-goldfish-model/issues/new?template=bug_report.yml)
with the application version, EGM version or commit, command, and error.
Remove secrets and private project content from any logs.

## Drift Detection

To ensure that your design specifications and active codebase remain
synchronized over time, EGM provides a CLI-free drift detection skill:

*   **`/egm-drift-report`**: Scan `docs/designs/`, canonical OpenSpec
    specifications under `openspec/specs/`, or both in hybrid repositories
    against referenced code for drift. In OpenSpec repos, capabilities touched
    by active `openspec/changes/<slug>/` bundles are annotated as `in-flight`,
    and `{YYYY-MM-DD}_DRIFT_REPORT.md` is always written outside `openspec/`.
    Any detected divergence should be reconciled—update the spec or the code; a
    human chooses which.

We recommend running this once per week. If you have a regular maintenance
rotation, incorporating this as a weekly ritual is useful.

## Bootstrapping Existing Codebases

### Structure

We recommend EGM project directories look something like this:

```text
path/to/project
├── _agents/                   # (optional, but recommended)
│   └── skills
│       └── <project>_elephant # Custom skill to load project context.
│           └── SKILL.md
└── docs/
    └── designs/               # EGM design directory
        ├── SITEMAP.md         # An index of design artifacts
        └── FEATURE.md         # A detailed design specification
```

### Bootstrapping

`/egm-bootstrap <path/to/project>` automatically generates, formats, and
performs a first-pass verification of READMEs across a directory tree to
establish codebase context. Humans should still review this output. It does this
using a bottom-up, recursive summarization process:

1.  **Leaf Directories**: For each leaf directory, generate a `README.md` that
    explains the directory's purpose and documents the function of each file.

2.  **Parent Directories**: Move up the tree recursively, generating parent
    `README.md` files by summarizing the subdirectories' READMEs.

3.  **Root Directory**: Compile the root `README.md` to provide a complete,
    high-level map of the system's architecture.

The structured context hierarchy lets Elephants navigate codebases more easily.
EGM prefers humans having control of these outputs, which is why this skill
exists. If all of your design artifacts already reference all the code, READMEs
may be unnecessary.

### Project Context Skill (Optional)

You can create a custom `<project>-elephant` skill specifically for your
project. This skill does not need to be complicated. It should tell the LLM
about your project, and give it links to the context you think is most relevant.
That's all.

This skill can be a handy way to give LLMs references to code paths, documents,
and important designs quickly.

As your codebase grows and more design documents are archived, this context
loader allows the Elephant to retrieve relevant architectural history, enabling
more informed design discussions and precise feature implementations.
