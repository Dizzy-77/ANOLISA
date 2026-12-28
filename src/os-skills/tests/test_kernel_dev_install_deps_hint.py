#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Guard the install-deps.sh next-step hint against a hard-coded path."""

from __future__ import annotations

import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "devops" / "kernel-dev"
SCRIPT = SKILL / "scripts" / "install-deps.sh"
REFERENCE = SKILL / "references" / "install-deps-next-step.md"


class KernelDevInstallDepsHintTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not SCRIPT.is_file():
            raise unittest.SkipTest(f"missing script: {SCRIPT}")
        cls.source = SCRIPT.read_text(encoding="utf-8")

    def test_hint_is_built_from_the_script_directory(self) -> None:
        self.assertIn(
            'CHECK_ENV_HINT="$(hint_path_for "$SCRIPT_DIR" check-env.sh)"',
            self.source,
        )

    def test_no_hard_coded_script_root_hint_remains(self) -> None:
        self.assertNotIn("'./check-env.sh'", self.source)

    def test_complete_and_incomplete_paths_use_the_same_hint(self) -> None:
        self.assertEqual(self.source.count("$CHECK_ENV_HINT"), 2)

    def test_reference_documents_the_next_step_path(self) -> None:
        self.assertTrue(REFERENCE.is_file(), f"missing reference: {REFERENCE}")
        text = REFERENCE.read_text(encoding="utf-8")
        self.assertIn("scripts/check-env.sh", text)


if __name__ == "__main__":
    unittest.main()
