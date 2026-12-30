#!/usr/bin/env python3
"""Regression tests: install_openclaw.py validates --openclaw-package.

The package spec is passed to `npm install -g` as one argv element. An empty
value or one that starts with `-` is parsed by npm as an option instead of a
package, so `--openclaw-package=--prefix=/tmp/x` acted on npm's prefix setting
and never installed OpenClaw. Empty, option-like and control-laden specs are
rejected while ordinary package specs, including npm range specs with spaces,
keep working.
"""

from __future__ import annotations

import importlib.util
import io
import sys
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
SCRIPT = Path(__file__).resolve().parents[1] / "ai/install-openclaw/scripts/install_openclaw.py"


def _load_installer():
    spec = importlib.util.spec_from_file_location("install_openclaw_package", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class TestInstallOpenclawPackageOption(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ioc = _load_installer()

    def _parse_args(self, *extra_argv: str):
        with patch.object(sys, "argv", ["install_openclaw.py", *extra_argv]):
            return self.ioc.parse_args()

    def test_rejects_option_like_blank_and_control_values(self) -> None:
        for argv in (
            ("--openclaw-package=--prefix=/tmp/x",),
            ("--openclaw-package=-g",),
            ("--openclaw-package=--registry=https://example.invalid",),
            ("--openclaw-package=",),
            ("--openclaw-package=   ",),
            ("--openclaw-package", ""),
            ("--openclaw-package=openclaw@latest\x07",),
            ("--openclaw-package=openclaw@latest\t",),
            ("--openclaw-package=openclaw@latest\u0085",),
        ):
            with self.subTest(argv=argv):
                stderr = io.StringIO()
                with redirect_stderr(stderr):
                    with self.assertRaises(SystemExit) as caught:
                        self._parse_args(*argv)
                self.assertEqual(caught.exception.code, 2)
                message = stderr.getvalue()
                self.assertTrue(
                    "openclaw-package" in message or "expected one argument" in message,
                    message,
                )

    def test_separate_option_like_value_is_rejected_by_argparse(self) -> None:
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as caught:
                self._parse_args("--openclaw-package", "--prefix=/tmp/x")
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("expected one argument", stderr.getvalue())

    def test_accepts_and_trims_ordinary_package_specs(self) -> None:
        for value, expected in (
            ("openclaw@latest", "openclaw@latest"),
            ("  openclaw@1.2.3  ", "openclaw@1.2.3"),
            ("@scope/openclaw@2.0.0", "@scope/openclaw@2.0.0"),
            ("file:./vendored/openclaw", "file:./vendored/openclaw"),
            ("https://registry.example/openclaw-1.0.0.tgz", "https://registry.example/openclaw-1.0.0.tgz"),
            ("openclaw@>=1.2.3 <2.0.0", "openclaw@>=1.2.3 <2.0.0"),
            ("openclaw@1.2.3 || 2.x", "openclaw@1.2.3 || 2.x"),
            ("file:./my dir/openclaw", "file:./my dir/openclaw"),
        ):
            with self.subTest(value=value):
                args = self._parse_args("--openclaw-package=" + value)
                self.assertEqual(args.openclaw_package, expected)

    def test_default_package_still_parses(self) -> None:
        self.assertEqual(self._parse_args().openclaw_package, "openclaw@latest")


if __name__ == "__main__":
    unittest.main()
