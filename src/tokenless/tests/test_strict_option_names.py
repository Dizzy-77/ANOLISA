#!/usr/bin/env python3
"""Tokenless CLIs must reject abbreviated option names."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = {
    "gen_scenarios": (
        ROOT / "benchmark/l3-scenario/assets/scripts/gen_scenarios.py",
        "--head",
        "--headroom",
    ),
    "headroom_components": (
        ROOT / "benchmark/l1-compressor/assets/worker/headroom_components.py",
        "--case",
        "--cases",
    ),
    "analyze_solve_rate": (
        ROOT / "benchmark/l4-end-to-end/assets/scripts/analyze_solve_rate.py",
        "--eval",
        "--evals",
    ),
    "rewrite_bench": (
        ROOT / "benchmark/rewrite-latency/bench.py",
        "--var",
        "--variant",
    ),
}


class StrictOptionNameTests(unittest.TestCase):
    def run_script(self, script: Path, option: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(script), option],
            cwd=script.parent,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def test_abbreviated_options_are_rejected(self):
        for name, (script, option, _) in SCRIPTS.items():
            with self.subTest(script=name):
                result = self.run_script(script, option)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertTrue(
                    "unrecognized arguments" in result.stderr
                    or "the following arguments are required" in result.stderr,
                    result.stderr,
                )

    def test_help_lists_the_full_option_names(self):
        for name, (script, _, full_option) in SCRIPTS.items():
            with self.subTest(script=name):
                result = subprocess.run(
                    [sys.executable, str(script), "--help"],
                    cwd=script.parent,
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(full_option, result.stdout)


    def test_reportgen_module_rejects_abbreviated_llm(self):
        result = subprocess.run(
            [sys.executable, "-m", "reportgen", "--ll", "x", "--out", "tmp-report"],
            cwd=ROOT / "benchmark/reporting",
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("unrecognized arguments", result.stderr)


if __name__ == "__main__":
    unittest.main()
