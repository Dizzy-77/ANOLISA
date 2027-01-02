#!/usr/bin/env python3
"""Host-rendered shell text must not be parsed as a process-status envelope."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

ADAPTERS = Path(__file__).resolve().parents[1] / "adapters" / "tokenless"
sys.path[:0] = [str(ADAPTERS / "common" / "hooks"), str(ADAPTERS)]

from hook_dispatch import load_adapter

HOSTS = ("codex", "copilot-shell", "qwencode", "unknown")


def _bash(wrapper_text: str, *, is_error: bool = False, exit_code: int = 0) -> dict:
    return {
        "tool_name": "Bash",
        "tool_input": {"command": "cat report.json"},
        "tool_response": {"llmContent": wrapper_text, "returnDisplay": "..."},
        "is_error": is_error,
        "exit_code": exit_code,
        "tool_use_id": "call-1",
    }


class WrapperTextStatusTests(unittest.TestCase):
    def test_wrapper_text_json_error_field_is_not_a_process_envelope(self):
        for host in HOSTS:
            with self.subTest(host=host):
                adapter = load_adapter(host)
                result = adapter.response(
                    _bash('{"ok": false, "error": {"code": 404}}')
                )
                self.assertEqual(result.status, "success")

    def test_wrapper_text_returncode_field_is_not_a_process_envelope(self):
        for host in HOSTS:
            with self.subTest(host=host):
                adapter = load_adapter(host)
                result = adapter.response(_bash('{"returncode": 2, "rows": [1, 2, 3]}'))
                self.assertEqual(result.status, "success")

    def test_host_error_flags_still_win_over_wrapper_text(self):
        for host in HOSTS:
            with self.subTest(host=host):
                adapter = load_adapter(host)
                result = adapter.response(_bash('{"ok": true}', is_error=True))
                self.assertEqual(result.status, "error")

    def test_raw_serialized_process_envelope_still_reports_error(self):
        for host in HOSTS:
            with self.subTest(host=host):
                adapter = load_adapter(host)
                payload = {
                    "tool_name": "Bash",
                    "tool_input": {"command": "false"},
                    "tool_response": '{"exit_code": 2, "stdout": "oops"}',
                    "is_error": False,
                    "tool_use_id": "call-2",
                }
                result = adapter.response(payload)
                self.assertEqual(result.status, "error")


if __name__ == "__main__":
    unittest.main()
