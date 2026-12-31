# Copyright 2026 Google LLC.
# SPDX-License-Identifier: Apache-2.0

"""Report whether an EGM install is complete. Reads files only; changes nothing."""

import argparse
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PACKER = runpy.run_path(str(HERE / "pack_plugin.py"))
REQUIRED = PACKER["REQUIRED_SHARED"]
HOST_FILES = PACKER["HOST"]
HOSTS = {"claude": "Claude Code", "codex": "Codex CLI", "agy": "Antigravity CLI"}
HOST_TIMEOUT = 5
WHOLE_PLUGIN = ("Install the whole plugin: skills read agents/ and "
                "resources/ at run time, so copying skills/ alone breaks EGM.")
NOT_PROOF = "this does not show that EGM is installed in it"
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)


def finding(check: str, status: str, detail: str, fix: str = "") -> dict:
  return {"check": check, "status": status, "detail": detail, "fix": fix}


def read_version(path: Path) -> str:
  """Return the version in a plugin.json, or "unknown" if it cannot be read."""
  try:
    return str(json.loads(path.read_text(encoding="utf-8")).get("version", "unknown"))
  except (OSError, ValueError, AttributeError):
    return "unknown"


def check_manifest(root: Path) -> tuple[str, list[dict]]:
  """Read the portable manifest and report the plugin version."""
  path = root / "plugin.json"
  if not path.is_file():
    return "unknown", [finding("manifest", "FAIL", "Missing plugin.json",
                               WHOLE_PLUGIN)]
  version = read_version(path)
  if version == "unknown":
    return "unknown", [finding("manifest", "FAIL", "Unreadable plugin.json or no version",
                               "Reinstall from the repository or a release ZIP.")]
  return version, [finding("manifest", "PASS", f"plugin.json is valid, version {version}")]


def check_resources(root: Path) -> list[dict]:
  """Name each required file that is missing, with one remedy."""
  results = []
  for name in REQUIRED:
    path = root / name
    if not path.is_file():
      results.append(finding("resource", "FAIL", f"Missing {name}", WHOLE_PLUGIN))
    elif any((root / Path(*Path(name).parts[:i])).is_symlink()
             for i in range(1, len(Path(name).parts) + 1)):
      results.append(finding("resource", "WARN", f"Symlinked path {name}",
                             "Hosts may not follow symlinks; install a plain copy."))
  if not results:
    results.append(finding("resource", "PASS",
                           f"All {len(REQUIRED)} required files are present"))
  return results


def check_adapters(root: Path) -> list[dict]:
  """Every agent needs a Claude Code adapter with the same file name."""
  adapters = root / ".claude-plugin/agents"
  if not any(adapters.glob("*.md")):
    return []  # the pattern check already reports a missing adapter folder
  return [finding("host-files", "FAIL",
                  f"Missing .claude-plugin/agents/{agent.name} for claude",
                  "Install the claude runtime bundle, or the whole checkout.")
          for agent in sorted(root.glob("agents/*.md"))
          if not (adapters / agent.name).is_file()]


def check_host_files(root: Path, host: str | None, version: str) -> list[dict]:
  """Check the files a host runtime needs. --host makes them required."""
  names = [host] if host else [name for name, patterns in HOST_FILES.items()
                               if (root / patterns[0]).is_file()]
  if not names:
    return [finding("host-files", "UNKNOWN",
                    "No host manifest found, so host files were not checked",
                    "Pass --host claude or --host openai to require them.")]
  results = []
  for name in names:
    for pattern in HOST_FILES[name]:
      if not any(path.is_file() for path in root.glob(pattern)):
        results.append(finding("host-files", "FAIL", f"Missing {pattern} for {name}",
                               f"Install the {name} runtime bundle, or the whole checkout."))
    manifest_name = HOST_FILES[name][0]
    manifest = root / manifest_name
    if manifest.is_file():
      host_version = read_version(manifest)
      if host_version == "unknown":
        results.append(finding("host-files", "FAIL", f"Unreadable {manifest_name}",
                               "Reinstall from the repository or a release ZIP."))
      elif version != "unknown" and host_version != version:
        results.append(finding("host-files", "FAIL",
                               f"{manifest_name} says {host_version}, but plugin.json says {version}",
                               "Reinstall; the files come from different versions."))
    if name == "claude":
      results += check_adapters(root)
  if not results:
    results.append(finding("host-files", "PASS",
                           f"Host files are present for {', '.join(names)}"))
  return results


def check_skills(root: Path) -> list[dict]:
  """Confirm every skill has frontmatter with a name and description."""
  skills = sorted(root.glob("skills/*/SKILL.md"))
  if not skills:
    return [finding("skill", "FAIL", "No skills found under skills/*/SKILL.md", WHOLE_PLUGIN)]
  results = []
  for skill in skills:
    match = FRONTMATTER.match(skill.read_text(encoding="utf-8", errors="replace"))
    keys = set(re.findall(r"^([A-Za-z-]+):", match.group(1), re.MULTILINE)) if match else set()
    if not {"name", "description"} <= keys:
      results.append(finding("skill", "FAIL",
                             f"{skill.relative_to(root)} lacks name or description frontmatter",
                             "Reinstall; the file is truncated or edited."))
  if not results:
    results.append(finding("skill", "PASS", "Skill frontmatter is present"))
  return results


def check_hosts(execute: bool) -> list[dict]:
  """Detect host CLIs on PATH. A CLI on PATH never proves EGM is installed."""
  results = []
  for command, label in HOSTS.items():
    path = shutil.which(command)
    if not path:
      results.append(finding("host", "UNKNOWN", f"{label}: `{command}` not on PATH"))
    elif not execute:
      results.append(finding("host", "UNKNOWN",
                             f"{label}: on PATH, version not queried; {NOT_PROOF}"))
    else:
      try:
        run = subprocess.run([path, "--version"], capture_output=True, text=True,
                             timeout=HOST_TIMEOUT, check=False)
        if run.returncode == 0:
          version = (run.stdout or run.stderr).strip().splitlines()[0]
          results.append(finding("host", "UNKNOWN",
                                 f"{label} {version} is on PATH; {NOT_PROOF}"))
        else:
          results.append(finding("host", "UNKNOWN",
                                 f"{label}: `--version` exited with code {run.returncode}"))
      except subprocess.TimeoutExpired:
        results.append(finding("host", "UNKNOWN", f"{label}: `--version` timed out"))
      except (OSError, IndexError):
        results.append(finding("host", "UNKNOWN", f"{label}: version not readable"))
  results.append(finding(
      "isolation", "UNKNOWN",
      "Fresh-context reviewers cannot be proven by static checks",
      "Run the live probe described in TESTING.md."))
  return results


def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--root", type=Path, default=HERE.parent,
                      help="installed plugin directory (default: this checkout)")
  parser.add_argument("--host", choices=sorted(HOST_FILES),
                      help="require the files this host runtime needs")
  parser.add_argument("--json", action="store_true", help="print JSON")
  parser.add_argument("--no-exec", action="store_true",
                      help="do not run host CLIs to read their versions")
  args = parser.parse_args(argv)
  root = args.root.resolve()
  if not root.is_dir():
    parser.error(f"folder not found: {root}")
  version, results = check_manifest(root)
  known = read_version(HERE.parent / "plugin.json")
  # The required-file lists belong to this checkout's version, not the install's.
  compared = version in ("unknown", known)
  if compared:
    results += check_resources(root) + check_host_files(root, args.host, version)
  else:
    results.append(finding(
        "resource", "UNKNOWN",
        f"Install is {version}, but this checkout lists the files of {known}; "
        "the two lists can differ, so the comparison could not run",
        f"A checkout of {version} can run it only if that release includes "
        "scripts/check_install.py."))
    flag = f" (--host {args.host} had no effect)" if args.host else ""
    results.append(finding(
        "host-files", "UNKNOWN",
        f"Host files were not checked because the file comparison could not run{flag}"))
  results += check_skills(root) + check_hosts(not args.no_exec)
  failed = any(item["status"] == "FAIL" for item in results)
  if args.json:
    # ok is true only when the file comparison ran and found no failure.
    print(json.dumps({"root": str(root), "version": version,
                      "files_compared": compared, "ok": compared and not failed,
                      "findings": results}, indent=2))
  else:
    print(f"EGM {version} at {root}")
    shown = set()
    for item in results:
      print(f"[{item['status']}] {item['check']}: {item['detail']}")
      if item["fix"] and item["fix"] not in shown:
        shown.add(item["fix"])
        print(f"       fix: {item['fix']}")
  return 1 if failed else 0


if __name__ == "__main__":
  sys.exit(main())
