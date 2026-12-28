#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Regression tests for architecture validation in kernel-dev install-deps.sh."""

from __future__ import annotations

import importlib.util
import os
import shutil
import tempfile
import unittest
from pathlib import Path

BASE = Path(__file__).with_name("test_kernel_dev_install_deps.py")
spec = importlib.util.spec_from_file_location("kernel_dev_install_deps_base", BASE)
base = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(base)


@unittest.skipUnless(os.name == "posix" and shutil.which("bash"), "requires POSIX bash")
class InstallDepsArchitectureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.bash = shutil.which("bash") or "bash"

    def test_unsupported_architecture_fails_before_package_install(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            yum_log = root / "yum.log"
            proc = base.run_install_deps(
                root,
                self.bash,
                build_dir_mode="valid_symlink",
                arch="ppc64le",
                yum_log=yum_log,
            )
        output = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 1, output)
        self.assertIn("Unsupported architecture: ppc64le", proc.stderr)
        self.assertIn("Supported: x86_64, aarch64", proc.stderr)
        self.assertNotIn("Installing common dependencies", proc.stdout)
        self.assertFalse(yum_log.exists())

    def test_supported_architectures_proceed(self) -> None:
        for arch in ("x86_64", "aarch64"):
            with self.subTest(arch=arch), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                yum_log = root / "yum.log"
                proc = base.run_install_deps(
                    root,
                    self.bash,
                    build_dir_mode="valid_symlink",
                    arch=arch,
                    yum_log=yum_log,
                )
                output = proc.stdout + proc.stderr
                self.assertEqual(proc.returncode, 0, output)
                self.assertIn(f"Architecture: {arch}", proc.stdout)
                self.assertIn("Installation Complete!", proc.stdout)
                self.assertTrue(yum_log.exists())
                self.assertGreaterEqual(len(yum_log.read_text(encoding="utf-8").splitlines()), 2)

    def test_build_dir_status_precedes_blank_line(self) -> None:
        for mode, expected_rc, status in (
            ("valid_symlink", 0, "Kernel build directory verified"),
            ("missing", 1, "Kernel build directory not found"),
        ):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                proc = base.run_install_deps(
                    root,
                    self.bash,
                    build_dir_mode=mode,
                    arch="x86_64",
                )
                self.assertEqual(proc.returncode, expected_rc, proc.stdout + proc.stderr)
                lines = proc.stdout.splitlines()
                index = lines.index("Verifying installation...")
                self.assertIn(status, lines[index + 1])
                self.assertEqual(lines[index + 2], "")
                self.assertEqual(lines[index + 3], "========================================")

    def test_invalid_architecture_characters_rejected_before_package_install(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            yum_log = root / "yum.log"
            proc = base.run_install_deps(
                root,
                self.bash,
                build_dir_mode="valid_symlink",
                arch="bad/arch",
                yum_log=yum_log,
            )
        output = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 1, output)
        self.assertIn("invalid host architecture", proc.stderr)
        self.assertFalse(yum_log.exists())


if __name__ == "__main__":
    unittest.main()
