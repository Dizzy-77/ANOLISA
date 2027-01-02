#!/usr/bin/env python3
"""Hermes error context must leave valid JSON null results untouched."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path

PLUGIN_SRC = (
    Path(__file__).resolve().parents[1]
    / "adapters"
    / "tokenless"
    / "hermes"
    / "__init__.py"
)


class _TrustedStat:
    def __init__(self, real):
        self._real = real
        self.st_uid = 0

    def __getattr__(self, name):
        if name == "st_mode":
            return self._real.st_mode & ~0o002
        return getattr(self._real, name)


def _load_plugin():
    added_uid = not hasattr(os, "getuid")
    original_stat = os.stat
    if added_uid:
        os.getuid = lambda: 0
        os.stat = lambda path, *args, **kwargs: _TrustedStat(original_stat(path, *args, **kwargs))
    sys.modules.pop("hook_utils", None)
    spec = importlib.util.spec_from_file_location("hermes_plugin_error_context", PLUGIN_SRC)
    module = importlib.util.module_from_spec(spec)
    search_path = sys.path[:]
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = search_path
        if added_uid:
            del os.getuid
            os.stat = original_stat
    return module


class HermesErrorContextNullTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plugin = _load_plugin()

    def test_json_null_result_is_left_unchanged(self):
        self.assertIsNone(self.plugin._with_error_context("null", "Install ripgrep."))

    def test_other_json_scalars_are_left_unchanged(self):
        for result in ("[]", '"failed"', "true", "42", '{"additional_context": "x"}'):
            with self.subTest(result=result):
                self.assertIsNone(self.plugin._with_error_context(result, "Retry."))

    def test_plain_text_appends_the_context(self):
        self.assertEqual(
            self.plugin._with_error_context("command not found", "Retry."),
            "command not found\n\nRetry.",
        )

    def test_json_object_gets_a_parseable_field(self):
        context = 'Install "ripgrep" first.'
        result = self.plugin._with_error_context('{"error": "denied"}', context)
        self.assertIsNotNone(result)
        self.assertEqual(json.loads(result), {"error": "denied", "additional_context": context})

    def test_tool_error_disposition_keeps_null_json_valid(self):
        plugin = self.plugin
        original_resolve = plugin._resolve_binary
        original_run = plugin.run_compress
        original_retrieve = plugin.tokenless_retrieve_command_available
        plugin._resolve_binary = lambda name, fallback: f"/mock/{name}"
        plugin.run_compress = lambda *args: {
            "disposition": "tool_error",
            "additional_context": "Install ripgrep and retry.",
        }
        plugin.tokenless_retrieve_command_available = lambda: True
        try:
            result = plugin.on_transform_tool_result(
                tool_name="web_search",
                args={"query": "x"},
                result="null",
                status="error",
            )
        finally:
            plugin._resolve_binary = original_resolve
            plugin.run_compress = original_run
            plugin.tokenless_retrieve_command_available = original_retrieve
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
