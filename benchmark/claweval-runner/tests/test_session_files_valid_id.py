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

"""Unit tests for session_files.valid_session_id()."""

from __future__ import annotations

import pytest

from ce_runner.session_files import SessionSnapshot, valid_session_id


@pytest.mark.parametrize(
    "bad_id",
    [".", "..", "a<b", "a>b", 'a"b', "a|b", "a?b", "a*b", "a/b", "a\\b", "a:b"],
)
def test_valid_session_id_rejects_dot_and_windows_invalid_chars(bad_id: str) -> None:
    assert valid_session_id(bad_id) is False


@pytest.mark.parametrize(
    "bad_id",
    [
        "nul",
        "NUL",
        "con",
        "prn",
        "aux",
        "com1",
        "COM9",
        "lpt1",
        "LPT9",
        "nul.txt",
        "con.session",
    ],
)
def test_valid_session_id_rejects_windows_device_names(bad_id: str) -> None:
    assert valid_session_id(bad_id) is False


@pytest.mark.parametrize("good_id", ["claweval-T001-1700000000", "session_abc.1"])
def test_valid_session_id_accepts_safe_ids(good_id: str) -> None:
    assert valid_session_id(good_id) is True


@pytest.mark.parametrize(
    "good_id",
    ["nul1", "console", "auxiliary", "com10", "lpt0", "aux-1"],
)
def test_valid_session_id_accepts_names_that_only_resemble_devices(good_id: str) -> None:
    assert valid_session_id(good_id) is True


def test_session_snapshot_never_resolves_a_device_session_id(tmp_path) -> None:
    snapshot = SessionSnapshot(tmp_path)
    assert snapshot._direct("nul") is None
    assert snapshot.by_id("nul") == ""
    assert snapshot.cli_fallback("nul", allow_generated=True, first_turn=True) == ""
