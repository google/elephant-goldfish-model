# Copyright 2026 Google LLC.
# SPDX-License-Identifier: Apache-2.0

from pathlib import Path
import subprocess


def test_unsigned_cla_report() -> None:
  script = Path(__file__).resolve().parents[1] / "unsigned_cla_report.cjs"
  result = subprocess.run(
      ["node", "--test", str(script)], capture_output=True, text=True, timeout=30,
  )
  assert result.returncode == 0, result.stdout + result.stderr
