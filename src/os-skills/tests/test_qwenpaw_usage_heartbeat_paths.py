#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Direct unit tests for the heartbeat workspace path guards."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "ai"
    / "qwenpaw-usage"
    / "scripts"
    / "check_heartbeat.py"
)


def _load():
    spec = importlib.util.spec_from_file_location("check_heartbeat_paths", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class HeartbeatPathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load()

    def test_agent_workspace_rejects_traversal_ids(self):
        for agent_id in ("../escaped", "..", ".", "a/b", "a\\b", "", "a/../b"):
            with self.subTest(agent_id=agent_id):
                with self.assertRaises(ValueError):
                    self.mod._agent_workspace("/tmp/root", agent_id)

    def test_agent_workspace_accepts_plain_ids(self):
        workspace = self.mod._agent_workspace("/tmp/root", "default")
        self.assertTrue(workspace.endswith("workspaces/default") or workspace.endswith("workspaces\\default"))

    def test_heartbeat_filename_rejects_path_components(self):
        for name in ("../secret.md", "a/b.md", "a\\b.md", "", ".", "..", "D:secret.md"):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    self.mod._heartbeat_filename({"QWENPAW_HEARTBEAT_FILE": name})

    def test_heartbeat_filename_accepts_dotted_names(self):
        self.assertEqual(
            self.mod._heartbeat_filename({"QWENPAW_HEARTBEAT_FILE": "a..b.md"}),
            "a..b.md",
        )

    def test_heartbeat_filename_defaults_to_heartbeat_markdown(self):
        self.assertEqual(self.mod._heartbeat_filename({}), "HEARTBEAT.md")

    def test_check_heartbeat_reports_an_invalid_agent_id(self):
        problems, info = self.mod.check_heartbeat("/tmp/root", "../escaped", environ={})
        self.assertEqual(len(problems), 1)
        self.assertIn("agent id", problems[0])
        self.assertEqual(info["workspace"], "")


if __name__ == "__main__":
    unittest.main()
