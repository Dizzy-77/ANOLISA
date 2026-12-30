#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Signal cleanup regression tests while mdadm --detail --scan is running.

The scan ran as a foreground command substitution, so HUP/INT/TERM were
deferred until a slow or stuck mdadm scan returned and the active child could
not be signalled.
"""

from __future__ import annotations

import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

SCRIPT = Path(__file__).resolve().parents[1] / "system-admin/alinux-admin/scripts/mdadm-config.sh"
BASH = shutil.which("bash")
ORIGINAL = "MAILADDR ops@example.com\nARRAY /dev/md0 metadata=1.2 UUID=abc\n"
NEW_SCAN = "ARRAY /dev/md0 metadata=1.2 UUID=abc\nARRAY /dev/md1 metadata=1.2 UUID=def\n"

BLOCKING_SCAN = (
    'printf "mdadm %s\\n" "$*" >> "$LOG_FILE"\n'
    "sleep 30 >/dev/null 2>&1 &\n"
    "sp=$!\n"
    'trap \'kill "$sp" 2>/dev/null || true; printf "mdadm_stopped\\n" >> "$LOG_FILE"; exit 143\' TERM\n'
    ': > "$READY_FILE"\n'
    'wait "$sp"\n'
)

STUBBORN_SCAN = (
    'printf "mdadm %s\\n" "$*" >> "$LOG_FILE"\n'
    "trap '' TERM\n"
    'printf "%s" "$$" > "$READY_FILE.pid"\n'
    ': > "$READY_FILE"\n'
    "exec sleep 30\n"
)

SLOW_SCAN = (
    'printf "mdadm %s\\n" "$*" >> "$LOG_FILE"\n'
    "sleep 0.2\n"
    'cat "$SCAN_FILE"\n'
)


def _write_stub(bin_dir: Path, name: str, body: str) -> None:
    path = bin_dir / name
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write("#!/bin/sh\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


@unittest.skipUnless(os.name == "posix" and BASH, "requires POSIX and Bash")
class MdadmScanSignalTests(unittest.TestCase):
    def _start(self, root: Path, scan_stub: str, *, scan_output: str = NEW_SCAN):
        bin_dir, tmpdir, etc_dir = root / "bin", root / "tmp", root / "etc"
        for directory in (bin_dir, tmpdir, etc_dir):
            directory.mkdir(exist_ok=True)
        config, scan_file = etc_dir / "mdadm.conf", root / "scan.txt"
        config.write_text(ORIGINAL, encoding="utf-8")
        scan_file.write_text(scan_output, encoding="utf-8")
        log_file, ready = root / "events.log", root / "ready"
        _write_stub(bin_dir, "id", 'printf "0\\n"\n')
        _write_stub(bin_dir, "sudo", 'printf "sudo %s\\n" "$*" >> "$LOG_FILE"\nexec "$@"\n')
        _write_stub(bin_dir, "mdadm", scan_stub)
        _write_stub(bin_dir, "dracut", 'printf "dracut %s\\n" "$*" >> "$LOG_FILE"\nexit 0\n')
        env = {
            "HOME": str(root), "TMPDIR": str(tmpdir), "PATH": f"{bin_dir}:/usr/bin:/bin",
            "LOG_FILE": str(log_file), "READY_FILE": str(ready), "SCAN_FILE": str(scan_file),
            "LC_ALL": "C", "TERM": "dumb", "MDADM_TERM_GRACE_SECONDS": "1",
        }
        proc = subprocess.Popen(
            [BASH, str(SCRIPT), "--config", str(config)], cwd=root, env=env,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            start_new_session=True,
        )
        deadline = time.monotonic() + 10.0
        while not ready.exists() and time.monotonic() < deadline and proc.poll() is None:
            time.sleep(0.02)
        self.assertTrue(ready.exists(), "mdadm scan stub never started")
        return proc, log_file, config, scan_file, tmpdir

    def _events(self, log_file: Path) -> list[str]:
        return log_file.read_text(encoding="utf-8").splitlines() if log_file.exists() else []

    def test_interrupt_during_scan_stops_mdadm_and_keeps_signal_status(self) -> None:
        for sig, expected_rc in ((signal.SIGHUP, 129), (signal.SIGINT, 130), (signal.SIGTERM, 143)):
            with self.subTest(signal=sig.name), tempfile.TemporaryDirectory() as tmp:
                proc, log_file, config, _scan, tmpdir = self._start(Path(tmp), BLOCKING_SCAN)
                try:
                    os.kill(proc.pid, sig)
                    stdout, stderr = proc.communicate(timeout=8)
                finally:
                    if proc.poll() is None:
                        os.killpg(proc.pid, signal.SIGKILL)
                        proc.communicate(timeout=5)
                events = self._events(log_file)
                self.assertEqual(proc.returncode, expected_rc, stdout + stderr)
                self.assertIn("mdadm --detail --scan", events)
                self.assertIn("mdadm_stopped", events)
                self.assertFalse(any(line.startswith("dracut ") for line in events), events)
                self.assertEqual(config.read_text(encoding="utf-8"), ORIGINAL)
                self.assertFalse((config.parent / "mdadm.conf.bak").exists())
                self.assertEqual(list(tmpdir.iterdir()), [])
                self.assertEqual(list(config.parent.glob(".mdadm.conf.tmp.*")), [])

    def test_stubborn_scan_is_killed_after_grace_and_removed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proc, log_file, config, _scan, tmpdir = self._start(root, STUBBORN_SCAN)
            try:
                os.kill(proc.pid, signal.SIGTERM)
                stdout, stderr = proc.communicate(timeout=10)
            finally:
                if proc.poll() is None:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.communicate(timeout=5)
            self.assertEqual(proc.returncode, 143, stdout + stderr)
            pid = int((root / "ready.pid").read_text())
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)
            self.assertEqual(config.read_text(encoding="utf-8"), ORIGINAL)
            self.assertEqual(list(tmpdir.iterdir()), [])

    def test_slow_scan_still_merges_config_when_not_interrupted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proc, log_file, config, _scan, tmpdir = self._start(Path(tmp), SLOW_SCAN)
            stdout, stderr = proc.communicate(timeout=10)
            self.assertEqual(proc.returncode, 0, stdout + stderr)
            events = self._events(log_file)
            self.assertIn("mdadm --detail --scan", events)
            self.assertIn("dracut -f", events)
            self.assertIn("ARRAY /dev/md1 metadata=1.2 UUID=def", config.read_text(encoding="utf-8"))
            self.assertEqual((config.parent / "mdadm.conf.bak").read_text(encoding="utf-8"), ORIGINAL)
            self.assertEqual(list(tmpdir.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
