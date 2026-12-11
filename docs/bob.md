#### IBM Bob Integration

IBM Bob natively supports self-contained plugin directories under .bob/plugins/<plugin-name>/ (workspace-level) or ~/.bob/plugins/<plugin-name>/ (global). Because EGM's skills resolve ../../resources/ and ../../agents/ via relative paths, you can install this repository directly as a Bob plugin with zero modifications to skills/. 

#### Installation

#### Global Installation (All Workspaces)

Clone or symlink the repository into ~/.bob/plugins/egm: 

bash

mkdir -p ~/.bob/plugins
git clone https://github.com/google/elephant-goldfish-model.git ~/.bob/plugins/egm

Use code with caution.

Copy code text to clipboard.

Or run the included installer script from a local clone: 

bash

./scripts/install-bob.sh

Use code with caution.

Copy code text to clipboard.

#### Workspace-Level Installation (Single Project)

To scope EGM to a single repository (and optionally commit or gitignore .bob/plugins/egm), pass --local to the installer or clone directly into .bob/plugins/egm: 

bash

./scripts/install-bob.sh --local

Use code with caution.

Copy code text to clipboard.

Restart or reload the IBM Bob extension in VS Code after installing. Bob automatically discovers all slash commands under skills/*/SKILL.md (/egm-brainstorm, /egm-draft, /egm-review, /egm-lite, /egm-review-loop, /egm-resolve, /egm-drift-report, and /egm-bootstrap). 

#### Mode & Subagent Requirements

* **Use Agent or Advanced Mode:** Goldfish reviews require IBM Bob's native subagent tool to spawn isolated, zero-history reviewer contexts. Run EGM skills in **Agent** or **Advanced** mode so subagent, read, edit, and command tools are enabled.
* **Direct Flat Dispatch:** IBM Bob subagents do not nest child subagents. EGM automatically uses direct parallel subagent dispatch rather than egm-synthesizer.