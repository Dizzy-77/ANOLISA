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

"""Regression tests for malformed SWE --slice values."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ, PYTHONUTF8="1", PYTHONPATH=str(ROOT / "src"))
    return subprocess.run(
        [
            sys.executable,
            "-c",
            "from swe_runner.cli import app; app()",
            "run",
            "--agent",
            "cosh",
            *args,
        ],
        input="",
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        env=env,
    )


@pytest.mark.parametrize("bad", ["0:abc", "abc:5", "1:2:3", "0:5.5", ":"])
def test_run_rejects_malformed_slice_before_environment_check(bad: str) -> None:
    result = _run_cli("--slice", bad)

    assert result.returncode == 1
    assert "Invalid --slice" in result.stdout + result.stderr
    assert "Docker command not found" not in result.stdout + result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize("good", ["0:5", "10:", ":5", "-131:"])
def test_run_accepts_valid_slice_forms(good: str) -> None:
    result = _run_cli("--slice", good)

    assert "Invalid --slice" not in result.stdout + result.stderr


@pytest.mark.parametrize("bad", ["0:abc", "abc:5", "1:2:3", "0:5.5", ":"])
def test_dataset_config_rejects_malformed_slice(bad: str) -> None:
    from pydantic import ValidationError

    from swe_runner.common.models import DatasetConfig

    with pytest.raises(ValidationError):
        DatasetConfig(slice_range=bad)
