# Copyright 2026 Alibaba Cloud
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""OpenClaw config path validation rejects Windows device names."""

from __future__ import annotations

import pytest

from ce_runner import skill_generator


@pytest.mark.parametrize(
    "name",
    ["nul.json", "NUL", "con.json", "aux.txt", "com1", "LPT9.log", "openclaw.", "nul"],
)
def test_config_target_rejects_windows_device_names(tmp_path, name: str) -> None:
    target = tmp_path / name
    with pytest.raises(ValueError):
        skill_generator._validate_config_target(target, raw=target)
    with pytest.raises(ValueError):
        skill_generator.resolve_openclaw_dir(config_path=target)


@pytest.mark.parametrize(
    "name",
    ["openclaw.json", "nul1.json", "console.json", "com10.json", "aux-1.json"],
)
def test_config_target_accepts_safe_lookalike_names(tmp_path, name: str) -> None:
    target = tmp_path / name
    skill_generator._validate_config_target(target, raw=target)
    assert skill_generator.resolve_openclaw_dir(config_path=target) == tmp_path
