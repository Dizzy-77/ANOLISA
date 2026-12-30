#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Regression tests for QwenPaw profile workspace resolution in the heartbeat checker.

QwenPaw's load_agent_config() resolves an agent's workspace from
config.json agents.profiles[agent_id].workspace_dir and reads agent.json and
HEARTBEAT.md from that directory, so the checker must not keep looking only
under workspaces/<agent_id>.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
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
    spec = importlib.util.spec_from_file_location("check_heartbeat_profile_workspace", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _write_workspace(path: Path, heartbeat: str | None, agent: dict | None) -> None:
    path.mkdir(parents=True, exist_ok=True)
    if heartbeat is not None:
        (path / "HEARTBEAT.md").write_text(heartbeat, encoding="utf-8")
    if agent is not None:
        (path / "agent.json").write_text(json.dumps(agent), encoding="utf-8")


class HeartbeatProfileWorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load()

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = Path(self._tmp.name)
        self.root = base / "root"
        self.default_workspace = self.root / "workspaces" / "ops"
        self.custom_workspace = base / "custom-ops"
        self.root.mkdir()

    def _write_profiles(self, profiles, *, bom: bool = False):
        data = {"agents": {"profiles": profiles}}
        prefix = "\ufeff" if bom else ""
        (self.root / "config.json").write_text(
            prefix + json.dumps(data), encoding="utf-8"
        )

    def _profile(self, workspace_dir):
        return {"ops": {"id": "ops", "workspace_dir": str(workspace_dir)}}

    def _run_cli(self, agent_id: str = "ops"):
        env = dict(os.environ)
        env.pop("QWENPAW_HEARTBEAT_FILE", None)
        env.pop("QWENPAW_WORKING_DIR", None)
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--working-dir",
                str(self.root),
                "--agent-id",
                agent_id,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
        )

    def test_profile_workspace_is_checked_instead_of_default(self):
        self._write_profiles(self._profile(self.custom_workspace), bom=True)
        _write_workspace(
            self.custom_workspace,
            "- check mail\n",
            {"heartbeat": {"enabled": True, "every": "1h"}},
        )
        problems, info = self.mod.check_heartbeat(str(self.root), "ops")
        self.assertEqual(problems, [])
        self.assertEqual(info["workspace"], str(self.custom_workspace))
        self.assertEqual(
            info["heartbeat_file"], str(self.custom_workspace / "HEARTBEAT.md")
        )
        self.assertEqual(info["agent_json"], str(self.custom_workspace / "agent.json"))
        result = self._run_cli()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(str(self.custom_workspace), result.stdout)
        self.assertIn("Heartbeat is enabled", result.stdout)

    def test_stale_default_workspace_cannot_mask_disabled_profile_heartbeat(self):
        self._write_profiles(self._profile(self.custom_workspace))
        _write_workspace(
            self.default_workspace,
            "- stale check\n",
            {"heartbeat": {"enabled": True, "every": "1h"}},
        )
        _write_workspace(
            self.custom_workspace,
            "- check mail\n",
            {"heartbeat": {"enabled": False}},
        )
        result = self._run_cli()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("Heartbeat will NOT run", result.stdout)
        self.assertIn("enabled", result.stdout)
        self.assertNotIn("Heartbeat is enabled", result.stdout)
        self.assertIn(str(self.custom_workspace), result.stdout)

    def test_profile_workspace_honors_heartbeat_filename_override(self):
        self._write_profiles(self._profile(self.custom_workspace))
        _write_workspace(
            self.custom_workspace,
            None,
            {"heartbeat": {"enabled": True, "every": "1h"}},
        )
        (self.custom_workspace / "CHECK.md").write_text("- check\n", encoding="utf-8")
        problems, info = self.mod.check_heartbeat(
            str(self.root), "ops", {"QWENPAW_HEARTBEAT_FILE": "CHECK.md"}
        )
        self.assertEqual(problems, [])
        self.assertEqual(info["heartbeat_file"], str(self.custom_workspace / "CHECK.md"))

    def test_unlisted_agent_is_reported_when_profiles_are_defined(self):
        self._write_profiles(
            {"default": {"id": "default", "workspace_dir": str(self.default_workspace)}}
        )
        _write_workspace(
            self.default_workspace,
            "- check mail\n",
            {"heartbeat": {"enabled": True, "every": "1h"}},
        )
        problems, _info = self.mod.check_heartbeat(str(self.root), "ops")
        self.assertTrue(
            any("agents.profiles" in p and "ops" in p for p in problems), problems
        )
        result = self._run_cli()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("agents.profiles", result.stdout)
        self.assertNotIn("Heartbeat is enabled", result.stdout)

    def test_empty_profiles_mapping_reports_the_missing_agent(self):
        self._write_profiles({})
        problems, _info = self.mod.check_heartbeat(str(self.root), "ops")
        self.assertTrue(any("agents.profiles" in p for p in problems), problems)

    def test_default_workspace_is_kept_when_profiles_are_absent_or_malformed(self):
        cases = (
            None,
            {"agents": {"profiles": []}},
            {"agents": {"profiles": {"ops": "not-an-object"}}},
            {"agents": {"profiles": {"ops": {"id": "ops"}}}},
            {"agents": {"profiles": {"ops": {"id": "ops", "workspace_dir": ""}}}},
            {"agents": {"profiles": {"ops": {"id": "ops", "workspace_dir": 7}}}},
            {"agents": []},
            {"agents": None},
        )
        for config in cases:
            with self.subTest(config=config):
                path = self.root / "config.json"
                if config is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_text(json.dumps(config), encoding="utf-8")
                workspace, heartbeat, agent_json = self.mod._workspace_paths(
                    str(self.root), "ops", "HEARTBEAT.md", self.mod._agent_profiles(
                        self.mod._load_root_config(str(self.root))
                    )
                )
                self.assertEqual(workspace, str(self.default_workspace))
                self.assertEqual(
                    heartbeat, str(self.default_workspace / "HEARTBEAT.md")
                )
                self.assertEqual(agent_json, str(self.default_workspace / "agent.json"))

    def test_profile_workspace_expands_user_home(self):
        profiles = {"ops": {"id": "ops", "workspace_dir": "~/custom-ops"}}
        self.assertEqual(
            self.mod._profile_workspace(str(self.root), "ops", profiles),
            os.path.expanduser("~/custom-ops"),
        )

    def test_profile_workspace_paths_survive_unreadable_root_config(self):
        (self.root / "config.json").write_text("{not json", encoding="utf-8")
        _write_workspace(
            self.default_workspace,
            "- check mail\n",
            {"heartbeat": {"enabled": True, "every": "1h"}},
        )
        problems, info = self.mod.check_heartbeat(str(self.root), "ops")
        self.assertEqual(problems, [])
        self.assertEqual(info["workspace"], str(self.default_workspace))


if __name__ == "__main__":
    unittest.main()
