# Copyright 2026 Google LLC.
# SPDX-License-Identifier: Apache-2.0

"""Build runtime folders and reproducible ZIPs without development files."""

import argparse
import json
from pathlib import Path
import shutil
import tempfile
import zipfile

SHARED = (
    "plugin.json", "LICENSE", "README.md",
    "skills/*/SKILL.md", "skills/*/agents/openai.yaml",
    "skills/*/assets/*.svg", "skills/*/assets/*.png", "skills/*/references/*.md",
    "skills/*/references/*.json", "agents/*.md", "resources/*.md",
    "resources/document_standards/*.md", "resources/formats/*.md",
    "docs/index.md", "docs/getting_started.md",
    "docs/harnesses.md", "docs/claude.md", "docs/codex.md", "docs/faq.md",
    "docs/privacy.md", "docs/releases.md",
    "assets/*.svg", "assets/*.png", "docs/assets/*.svg", "docs/assets/*.png",
)
HOST = {
    "claude": (".claude-plugin/plugin.json", ".claude-plugin/icon.png",
               ".claude-plugin/agents/*.md"),
    "openai": (".codex-plugin/plugin.json",),
}
SKILLS = (
    "egm", "egm-bootstrap", "egm-brainstorm", "egm-draft", "egm-drift-report",
    "egm-lite", "egm-resolve", "egm-review", "egm-review-loop",
)
REQUIRED_SKILL_FILES = ("SKILL.md", "agents/openai.yaml", "assets/icon.svg")
OPENAI_FILES = tuple(
    f"openai/skills/egm-in-chat/{name}"
    for name in REQUIRED_SKILL_FILES
)
REQUIRED_SHARED = (
    "plugin.json", "LICENSE", "README.md", "assets/icon.svg",
    "docs/index.md", "docs/getting_started.md", "docs/harnesses.md",
    "docs/claude.md", "docs/codex.md", "docs/faq.md", "docs/privacy.md",
    "resources/README.md", "resources/execution_instructions.md",
    "resources/formats/resolver.md", "resources/formats/classic.md",
    "resources/formats/openspec.md",
    "skills/egm-bootstrap/references/worker-return.schema.json",
    "skills/egm-bootstrap/references/templates.md",
    "skills/egm-draft/references/design_doc.md",
    "skills/egm-resolve/references/propose_resolutions.md",
    "skills/egm-resolve/references/interactive_walkthrough.md",
) + tuple(
    f"skills/{skill}/{name}"
    for skill in SKILLS
    for name in REQUIRED_SKILL_FILES
) + tuple(
    f"agents/{name}.md" for name in (
        "bootstrap_orchestrator", "codebase_details", "comprehension",
        "design_critic", "implementation_readiness", "inventive_catalyst",
        "structural", "style", "synthesizer", "zoom_out",
    )
) + tuple(
    f"resources/document_standards/{name}-standard.md" for name in (
        "feature-spec", "heilmeier", "implementation-readiness",
        "re-implementation", "zoom-out",
    )
)


def require_object(value: object, name: str) -> dict:
  """Return a manifest value that must be a JSON object, or name the bad field."""
  if not isinstance(value, dict):
    raise ValueError(f"Invalid manifest {name}: {value!r}")
  return value


def build(root: Path, target: str, output: Path) -> tuple[Path, Path]:
  """Write a new runtime folder and ZIP; refuse unsafe inputs or overwrites."""
  root = root.resolve()
  folder = output.resolve() / f"egm-{target}"
  archive = folder.with_suffix(".zip")
  if any(path.exists() or path.is_symlink() for path in (folder, archive)):
    raise ValueError("Output folder or ZIP already exists")
  if folder == root or root.is_relative_to(folder):
    raise ValueError("Output must not contain the source tree")
  sources = {}
  extra = OPENAI_FILES if target == "openai" else ()
  for pattern in SHARED + HOST[target] + extra:
    for path in root.glob(pattern):
      relative = path.relative_to(root)
      if any((root / Path(*relative.parts[:i])).is_symlink()
             for i in range(1, len(relative.parts) + 1)):
        raise ValueError(f"Symlink in runtime path: {relative}")
      if not path.resolve().is_relative_to(root):
        raise ValueError(f"Path outside source: {relative}")
      if path.is_file():
        destination = relative.relative_to("openai") if pattern in extra else relative
        if destination in sources and sources[destination] != path:
          raise ValueError(f"Duplicate bundle path: {destination}")
        sources[destination] = path
  for name in REQUIRED_SHARED + (HOST[target][0],) + extra:
    destination = Path(name).relative_to("openai") if name in extra else Path(name)
    if destination not in sources:
      raise ValueError(f"Missing required file: {name}")
  manifest = require_object(
      json.loads((root / HOST[target][0]).read_text(encoding="utf-8")), HOST[target][0])
  portable = require_object(
      json.loads((root / "plugin.json").read_text(encoding="utf-8")), "plugin.json")
  extensions = require_object(portable.get("extensions", {}), "extensions")
  openai = require_object(extensions.get("com.openai", {}), "com.openai")
  if manifest.get("hooks") or portable.get("hooks") or openai.get("hooks"):
    raise ValueError("Directory packages cannot contain hooks")
  for metadata in (manifest, portable, openai):
    if any(metadata.get(key) for key in ("mcpServers", "mcp", "apps")):
      raise ValueError("This runtime builder does not package MCP or app dependencies")
  agents = manifest.get("agents", [])
  if not isinstance(agents, (str, list)):
    raise ValueError(f"Invalid manifest agents: {agents!r}")
  references = [agents] if isinstance(agents, str) else list(agents)
  if target == "openai":
    skills_root = manifest.get("skills", "./skills/")
    if not isinstance(skills_root, str) or not skills_root:
      raise ValueError(f"Invalid manifest skills path: {skills_root!r}")
    references.extend(str(Path(skills_root) / skill / "SKILL.md") for skill in SKILLS)
    # Codex reads the host manifest, so check it as well as the portable copy.
    interfaces = [manifest.get("interface", {})]
    if "interface" in openai:
      interfaces.append(openai["interface"])
    for interface in interfaces:
      require_object(interface, "interface")
      for key in ("composerIcon", "logo"):
        if not interface.get(key):
          raise ValueError(f"Missing OpenAI interface reference: {key}")
        references.append(interface[key])
  else:
    references.append(manifest.get("icon", "./.claude-plugin/icon.png"))
  for reference in references:
    if not isinstance(reference, str):
      raise ValueError(f"Invalid manifest reference: {reference!r}")
    path = Path(reference)
    if path.is_absolute() or ".." in path.parts or path not in sources:
      raise ValueError(f"Unbundled manifest reference: {reference}")
  _write(sources, folder, archive)
  return folder, archive


def _write(sources: dict[Path, Path], folder: Path, archive: Path) -> None:
  """Copy sources into a new folder and a byte-reproducible ZIP."""
  output = folder.parent
  output.mkdir(parents=True, exist_ok=True)
  # mkdir and hardlink_to refuse existing paths, so this call owns what they create.
  folder.mkdir()
  linked = False
  try:
    with tempfile.TemporaryDirectory(prefix=".egm-", dir=output) as temporary:
      staged = Path(temporary) / archive.name
      with zipfile.ZipFile(staged, "x", zipfile.ZIP_DEFLATED) as bundle:
        for relative in sorted(sources):
          data = sources[relative].read_bytes()
          destination = folder / relative
          destination.parent.mkdir(parents=True, exist_ok=True)
          destination.write_bytes(data)
          destination.chmod(0o644)
          info = zipfile.ZipInfo(relative.as_posix(), (1980, 1, 1, 0, 0, 0))
          info.create_system = 3
          info.external_attr = 0o100644 << 16
          info.compress_type = zipfile.ZIP_DEFLATED
          bundle.writestr(info, data)
      # Windows exclusive file creation can follow a dangling symlink. Linking
      # the completed ZIP claims the final directory entry without following it.
      archive.hardlink_to(staged)
      linked = True
  except BaseException:
    # Partial output would block every retry. A ZIP another build claimed stays.
    shutil.rmtree(folder, ignore_errors=True)
    if linked:
      archive.unlink(missing_ok=True)
    raise


if __name__ == "__main__":
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--target", required=True, choices=HOST)
  parser.add_argument("--output", required=True, type=Path)
  args = parser.parse_args()
  source_root = Path(__file__).resolve().parents[1]
  runtime, bundle = build(source_root, args.target, args.output)
  print(f"Runtime: {runtime}\nZIP: {bundle}")
