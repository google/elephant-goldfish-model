# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Set every versioned plugin manifest to the version in a release tag."""

import argparse
import json
from pathlib import Path
import re
import shutil
import tempfile

from prepare_release import HOST_MANIFESTS, tag_version

VERSION_KEY = re.compile(r'"version"\s*:\s*')
VERSION_FIELD = re.compile(r'("version"\s*:\s*)"[^"\\]*"')


def _release(version: str) -> tuple[int, ...]:
    """Returns a comparable release version, or raises ValueError."""
    if not re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", version):
        raise ValueError(f"{version!r} is not MAJOR.MINOR.PATCH")
    return tuple(int(part) for part in version.split("."))


def _edited(relative: str, text: str, version: str) -> str:
    """Returns the manifest text with only its version value replaced."""
    if len(VERSION_KEY.findall(text)) != 1 or len(VERSION_FIELD.findall(text)) != 1:
        raise ValueError(f"{relative}: expected exactly one \"version\" field")
    updated = VERSION_FIELD.sub(lambda match: f'{match.group(1)}"{version}"', text)
    if json.loads(updated) != {**json.loads(text), "version": version}:
        raise ValueError(f"{relative}: version field could not be replaced safely")
    return updated


def _write_manifests(root: Path, updated: dict[str, str]) -> None:
    """Stage all writes and keep byte-for-byte backups until every replace succeeds."""
    staging = Path(tempfile.mkdtemp(prefix=".egm-bump-", dir=root))
    staged = []
    replaced = []
    failures = []
    try:
        for relative, text in updated.items():
            path = (root / relative).resolve(strict=True)
            # A rename can bypass a read-only file's permissions on POSIX.
            path.open("r+b").close()
            backup = staging / relative
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, backup)
            candidate = backup.with_suffix(".new")
            candidate.write_text(text, encoding="utf-8")
            shutil.copymode(path, candidate)
            staged.append((path, candidate, backup))

        for path, candidate, backup in staged:
            candidate.replace(path)
            replaced.append((path, backup))
    except OSError as error:
        for path, backup in reversed(replaced):
            try:
                backup.replace(path)
            except OSError as restore_error:
                failures.append(f"{path}: {restore_error}")
        if failures:
            raise OSError(
                f"{error}. Rollback failed for {', '.join(failures)}. "
                f"Originals retained in {staging}"
            ) from error
        raise
    finally:
        if not failures:
            shutil.rmtree(staging)


def bump(root: Path, tag: str) -> list[str]:
    """Updates every manifest in HOST_MANIFESTS to the tag's version.

    Reads and validates all manifests before writing any file. Only the
    version value changes; formatting and other metadata stay intact.
    Raises ValueError on invalid tags/manifests or OSError on I/O failure.
    """
    version = tag_version(tag)
    sources, versions = {}, {}
    for relative in HOST_MANIFESTS:
        sources[relative] = (root / relative).read_text(encoding="utf-8")
        try:
            manifest = json.loads(sources[relative])
        except json.JSONDecodeError as error:
            raise ValueError(f"{relative}: invalid JSON: {error}") from error
        if not isinstance(manifest, dict) or not isinstance(manifest.get("version"), str):
            raise ValueError(f"{relative}: must be a JSON object with a string version")
        versions[relative] = manifest["version"]
    current = versions[HOST_MANIFESTS[0]]
    if len(set(versions.values())) != 1:
        found = ", ".join(f"{name}={value}" for name, value in versions.items())
        raise ValueError(f"Manifest versions disagree: {found}")
    if _release(version) <= _release(current):
        raise ValueError(f"Tag {tag} must be newer than the current version {current}")
    updated = {name: _edited(name, text, version) for name, text in sources.items()}
    _write_manifests(root, updated)
    return list(updated)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True, help="new release tag, such as v0.3.0")
    args = parser.parse_args()
    try:
        changed = bump(Path(__file__).resolve().parents[1], args.tag)
    except (ValueError, OSError) as error:
        parser.exit(1, f"error: {error}\n")
    print(f"Updated {len(changed)} manifests to {args.tag[1:]}:")
    for name in changed:
        print(f"  {name}")
