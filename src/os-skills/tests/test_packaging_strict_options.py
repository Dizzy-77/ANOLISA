#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Packaging helpers must reject abbreviated option names."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

PACKAGING = Path(__file__).resolve().parents[1] / "packaging"


class PackagingStrictOptionTests(unittest.TestCase):
    def run_script(self, script: Path, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(script), *args],
            cwd=script.parent,
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_cosh_manifests_rejects_abbreviated_write(self):
        result = self.run_script(PACKAGING / "cosh_manifests.py", "--wri")
        self.assertEqual(result.returncode, 2)
        self.assertIn("unrecognized arguments", result.stderr)

    def test_cosh_manifests_help_lists_write(self):
        result = self.run_script(PACKAGING / "cosh_manifests.py", "--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--write", result.stdout)

    def test_package_rejects_abbreviated_version(self):
        result = self.run_script(
            PACKAGING / "raw" / "package.py",
            "--output-dir",
            "out",
            "--vers",
            "1.0.0",
            "--target-arch",
            "x86_64",
            "--epoch",
            "0",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("--version", result.stderr)

    def test_package_help_lists_the_documented_options(self):
        result = self.run_script(PACKAGING / "raw" / "package.py", "--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        for option in ("--source-dir", "--output-dir", "--version", "--target-arch", "--epoch"):
            self.assertIn(option, result.stdout)


if __name__ == "__main__":
    unittest.main()
