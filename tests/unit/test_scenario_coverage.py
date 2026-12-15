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

"""Unit tests verifying behavioral scenario coverage across all skills."""

import pathlib
from typing import List

import yaml


def test_all_skills_have_co_located_test_scenarios(
    discovered_skills: List[pathlib.Path],
    repo_root: pathlib.Path,
) -> None:
  """Verifies every discovered skill package contains test_scenarios.yaml."""
  for skill_path in discovered_skills:
    scenarios_file = skill_path / "test_scenarios.yaml"
    assert scenarios_file.exists(), (
        f"Missing required co-located test_scenarios.yaml in {skill_path}"
    )

    data = yaml.safe_load(scenarios_file.read_text(encoding="utf-8"))
    assert isinstance(data, dict), (
        f"{scenarios_file} must parse as a dictionary"
    )
    assert data.get("skill") == skill_path.name, (
        f"'skill' in {scenarios_file} ({data.get('skill')}) must match "
        f"directory name {skill_path.name}"
    )

    scenarios = data.get("scenarios", [])
    assert scenarios, f"{scenarios_file} must define at least one scenario"
    seen_scenario_ids = set()
    for sc in scenarios:
      assert "scenario_id" in sc, (
          f"Scenario in {scenarios_file} missing 'scenario_id'"
      )
      scenario_id = sc["scenario_id"]
      assert scenario_id not in seen_scenario_ids, (
          f"Duplicate scenario_id '{scenario_id}' in {skill_path} "
          f"({scenarios_file})"
      )
      seen_scenario_ids.add(scenario_id)
      assert "eval_type" in sc, (
          f"Scenario in {scenarios_file} missing 'eval_type'"
      )
      assert "turns" in sc and sc["turns"], (
          f"Scenario in {scenarios_file} missing non-empty 'turns'"
      )
      system_prompt = sc.get("system_prompt")
      if isinstance(system_prompt, dict):
        skill_file = system_prompt.get("skill_file")
        assert skill_file and (repo_root / skill_file).is_file(), (
            f"Scenario '{sc['scenario_id']}' in {scenarios_file} missing valid "
            f"system_prompt.skill_file: {skill_file!r}"
        )
        rules = system_prompt.get("rules", [])
        if skill_path.name in {"egm-bootstrap", "egm-review"}:
          assert "resources/execution_instructions.md" in rules, (
              f"Scenario '{sc['scenario_id']}' in {scenarios_file} must include "
              "'resources/execution_instructions.md' in system_prompt.rules"
          )
        for rule_path in rules:
          assert (repo_root / rule_path).is_file(), (
              f"Scenario '{sc['scenario_id']}' in {scenarios_file} references "
              f"missing rule file '{rule_path}'"
          )
