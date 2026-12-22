"""System Recovery's checks that read the running system."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TREE = Path(__file__).resolve().parent.parent / "big-recovery/usr/share/big-recovery"
sys.path.insert(0, str(TREE))

from big_recovery import checks


class PackageManagerRunning(unittest.TestCase):
    def _proc(self, root: Path, *names: str) -> Path:
        for pid, name in enumerate(names, start=100):
            (root / str(pid)).mkdir()
            (root / str(pid) / "comm").write_text(name + "\n", encoding="utf-8")
        (root / "self").mkdir()
        (root / "db.lck").touch()
        return root

    def test_package_managers_seen(self):
        # An update in progress is not an interrupted one.
        for name in ("pacman", "pamac-broker", "pamac-daemon", "packagekitd"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                proc = self._proc(Path(tmp), "systemd", name)
                self.assertTrue(checks.package_manager_running(proc, proc / "db.lck"))
                (proc / "db.lck").unlink()  # open, with nothing to install
                self.assertFalse(checks.package_manager_running(proc, proc / "db.lck"))

    def test_lock_from_before_the_boot_is_nobodys(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self._proc(Path(tmp), "pamac-broker")
            os.utime(proc / "db.lck", (500.0, 500.0))
            with mock.patch.object(checks, "boot_time", lambda: 1000.0):
                self.assertFalse(checks.package_manager_running(proc, proc / "db.lck"))

    def test_other_programs_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self._proc(Path(tmp), "systemd", "pamac-tray", "kwin_wayland")
            self.assertFalse(checks.package_manager_running(proc, proc / "db.lck"))


class Update(unittest.TestCase):
    STARTED = "[2026-12-20T10:00:00-0300] [ALPM] transaction started\n"
    COMPLETED = "[2026-12-20T10:01:00-0300] [ALPM] transaction completed\n"

    def _update(self, log: str, lock: float | None = None) -> checks.Finding | None:
        """update() with this log and a lock of that age against the boot."""
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(checks, "package_manager_running", lambda: False),
            mock.patch.object(checks, "boot_time", lambda: 1000.0),
        ):
            path = Path(tmp) / "pacman.log"
            path.write_text(log, encoding="utf-8")
            if lock is not None:
                (Path(tmp) / "db.lck").touch()
                os.utime(Path(tmp) / "db.lck", (lock, lock))
            return checks.update(path, Path(tmp) / "db.lck")

    def test_interrupted(self):
        for log, lock, found in (
            ("", None, False),
            (self.STARTED + self.COMPLETED, None, False),
            (self.STARTED + self.COMPLETED + self.STARTED, None, True),
            (self.STARTED, None, True),
            (self.STARTED + self.COMPLETED, 500.0, True),
            # Taken since this boot: it may belong to a program at work.
            (self.STARTED + self.COMPLETED, 2000.0, False),
        ):
            with self.subTest(log=log, lock=lock):
                self.assertEqual(self._update(log, lock) is not None, found)

    def test_unreadable_log_is_not_an_answer(self):
        with self.assertRaises(OSError):
            checks.update(Path("/nonexistent/pacman.log"), Path("/nonexistent/lock"))


class Live(unittest.TestCase):
    def test_memory_is_not_a_full_disk(self):
        with (
            mock.patch.object(checks, "live", lambda: True),
            mock.patch.object(checks, "LOW_SPACE_BYTES", 1 << 80),
        ):
            self.assertIsNone(checks.disk())


class Video(unittest.TestCase):
    def test_nomodeset_was_asked_for(self):
        for cmdline, chosen in (
            ("root=x nomodeset quiet\n", True),
            ("root=x quiet nomodesetx\n", False),
        ):
            with tempfile.NamedTemporaryFile("w", encoding="utf-8") as file:
                file.write(cmdline)
                file.flush()
                self.assertEqual(checks.video_off_by_choice(Path(file.name)), chosen)


if __name__ == "__main__":
    unittest.main()
