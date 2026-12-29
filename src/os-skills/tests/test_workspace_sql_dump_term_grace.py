#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate TERM_GRACE_SECONDS handling in dump_sql_gzip.sh."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "system-admin"
    / "backup-restore"
    / "scripts"
    / "dump_sql_gzip.sh"
)
BASH = shutil.which("bash")


@unittest.skipUnless(os.name == "posix" and BASH, "requires POSIX and Bash")
class DumpSqlGzipTermGraceTests(unittest.TestCase):
    def test_invalid_term_grace_is_rejected_before_work(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "backup.sql.gz"
            for value in ("0", "-1", "abc"):
                with self.subTest(value=value):
                    env = dict(os.environ, TERM_GRACE_SECONDS=value)
                    result = subprocess.run(
                        [BASH, str(SCRIPT), str(output), "mysqldump", "myapp"],
                        cwd=tmpdir,
                        env=env,
                        stdin=subprocess.DEVNULL,
                        capture_output=True,
                        text=True,
                        timeout=10,
                    )
                    self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                    self.assertIn("TERM_GRACE_SECONDS", result.stderr)
                    self.assertFalse(output.exists())
                    self.assertEqual(list(Path(tmpdir).iterdir()), [])

    def test_leading_zero_grace_is_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            dump = bin_dir / "mysqldump"
            dump.write_text("#!/bin/sh\nprintf 'SQL\\n'\n", encoding="utf-8", newline="\n")
            dump.chmod(0o755)
            gzip_stub = bin_dir / "gzip"
            gzip_stub.write_text(
                '#!/bin/sh\nif [ "$1" = "-dc" ]; then cat "$3"; else cat; fi\n',
                encoding="utf-8",
                newline="\n",
            )
            gzip_stub.chmod(0o755)
            output = root / "backup.sql.gz"
            env = dict(os.environ, TERM_GRACE_SECONDS="08", PATH=f"{bin_dir}:/usr/bin:/bin")
            result = subprocess.run(
                [BASH, str(SCRIPT), str(output), "mysqldump", "myapp"],
                cwd=root,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertNotIn("value too great", result.stderr)
            self.assertTrue(output.exists())


if __name__ == "__main__":
    unittest.main()
