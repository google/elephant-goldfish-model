bash

#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
MODE="symlink"
SCOPE="global"

for arg in "$@"; do
  case "${arg}" in
    --local) SCOPE="local" ;;
    --copy) MODE="copy" ;;
    -h|--help)
      echo "Usage: $0 [--local] [--copy]"
      echo "  --local   Install into ./.bob/plugins/egm instead of ~/.bob/plugins/egm"
      echo "  --copy    Copy files instead of creating a symlink"
      exit 0
      ;;
    *)
      echo "Unknown option: ${arg}" >&2
      exit 1
      ;;
  esac
done

if [ "${SCOPE}" = "local" ]; then
  TARGET_BASE=".bob/plugins"
else
  TARGET_BASE="${HOME}/.bob/plugins"
fi

TARGET_DIR="${TARGET_BASE}/egm"
mkdir -p "${TARGET_BASE}"
rm -rf "${TARGET_DIR}"

if [ "${MODE}" = "symlink" ]; then
  ln -s "${REPO_ROOT}" "${TARGET_DIR}"
  echo "Symlinked EGM plugin for IBM Bob: ${TARGET_DIR} -> ${REPO_ROOT}"
else
  cp -R "${REPO_ROOT}" "${TARGET_DIR}"
  rm -rf "${TARGET_DIR}/.git"
  echo "Copied EGM plugin for IBM Bob into: ${TARGET_DIR}"
fi

echo "Reload IBM Bob in VS Code and run /egm-brainstorm, /egm-draft, /egm-review, or /egm-lite in Agent mode."

Use code with caution.

Copy code text to clipboard.