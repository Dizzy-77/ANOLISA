#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the documented instance-type sizing example matches each spec name.

The metadata-api.md example matched *large* before *xlarge*, so every
xlarge instance type took the large branch and configured 4 workers.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

METADATA_DOC = (
    Path(__file__).resolve().parents[1]
    / "aliyun"
    / "aliyun-ecs"
    / "references"
    / "metadata-api.md"
)
HEADING = "### 2. 根据实例规格动态配置"


def extract_bash_block(doc: Path, heading: str) -> str:
    text = doc.read_text(encoding="utf-8")
    marker = heading + "\n"
    if marker not in text:
        raise AssertionError(f"missing heading {heading!r} in {doc}")
    return text.split(marker, 1)[1].split("```bash\n", 1)[1].split("```", 1)[0]


class SizingDocTests(unittest.TestCase):
    def run_snippet(self, instance_type: str) -> subprocess.CompletedProcess:
        shell = shutil.which("sh")
        if not shell:
            self.skipTest("POSIX sh is required for the documented snippet")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bindir = root / "bin"
            bindir.mkdir()
            log = root / "curl.log"
            stub = bindir / "curl"
            stub.write_text(
                "#!/bin/sh\n"
                'printf "%s\\n" "$*" >> "$CURL_LOG"\n'
                'printf "%s" "$INSTANCE_TYPE"\n',
                encoding="utf-8",
            )
            stub.chmod(0o755)
            snippet = extract_bash_block(METADATA_DOC, HEADING)
            probe = 'printf "%s|%s\\n" "$INSTANCE_TYPE" "${WORKERS:-}"'
            env = {
                "PATH": f"{bindir}{os.pathsep}/usr/bin{os.pathsep}/bin",
                "HOME": str(root),
                "LC_ALL": "C",
                "CURL_LOG": str(log),
                "INSTANCE_TYPE": instance_type,
            }
            return subprocess.run(
                [shell, "-c", snippet + "\n" + probe],
                cwd=root,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=15,
            )

    def test_xlarge_instances_get_eight_workers(self):
        for instance_type in ("ecs.g6e.xlarge", "ecs.r8a.xlarge"):
            with self.subTest(instance_type=instance_type):
                proc = self.run_snippet(instance_type)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(proc.stdout.strip(), f"{instance_type}|8")

    def test_large_instances_still_get_four_workers(self):
        proc = self.run_snippet("ecs.g6e.large")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "ecs.g6e.large|4")

    def test_other_instances_leave_workers_unset(self):
        proc = self.run_snippet("ecs.t5.small")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "ecs.t5.small|")


if __name__ == "__main__":
    unittest.main()
