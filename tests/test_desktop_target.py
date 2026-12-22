"""Which desktop System Recovery repairs, from what each login leaves behind."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TREE = Path(__file__).resolve().parent.parent / "big-recovery/usr/share/big-recovery"
sys.path.insert(0, str(TREE))

from big_recovery import desktop
from big_recovery.desktop import BIG_WM_WAYLAND, BIG_WM_X11, KDE, Target


class LastDesktop(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.sessions = self.root / "sessions"
        self.sessions.mkdir()
        self.data = self.root / "share"
        for name in ("xsessions/big-wm", "wayland-sessions/big-wm-wayland"):
            path = self.data / f"{name}.desktop"
            path.parent.mkdir(parents=True)
            path.touch()

    def last(self, wdm: str | None = None, journal: tuple[float, dict] = (0.0, {})):
        """last_desktop() on a machine with these two records."""
        if wdm is not None:
            (self.sessions / "ana").write_text(wdm, encoding="utf-8")
            os.utime(self.sessions / "ana", (1000, 1000))
        record = desktop._wdm_record
        session = desktop.session
        with (
            mock.patch.object(
                desktop, "_wdm_record", lambda user: record("ana", self.sessions)
            ),
            mock.patch.object(desktop, "_journal_record", lambda: journal),
            mock.patch.object(desktop, "session", lambda d: session(d, (self.data,))),
        ):
            return desktop.last_desktop()

    def test_wdm_tells_the_two_sessions_apart(self):
        for record, expected in (
            ("x11/big-wm\n", BIG_WM_X11),
            ("wayland/big-wm-wayland\n", BIG_WM_WAYLAND),
        ):
            with self.subTest(record=record):
                self.assertEqual(self.last(record), Target(expected, True))

    def test_both_sessions_and_no_record_is_a_guess(self):
        # The person is asked before anything of theirs changes.
        self.assertFalse(self.last().certain)

    def test_damaged_or_foreign_record_is_a_guess(self):
        for record in ("", "\udcff", "wayland/labwc", "../../etc/passwd"):
            with self.subTest(record=record):
                (self.sessions / "ana").write_bytes(record.encode(errors="replace"))
                self.assertFalse(self.last().certain)

    def test_only_installed_session_needs_no_question(self):
        (self.data / "xsessions/big-wm.desktop").unlink()
        self.assertEqual(self.last(), Target(BIG_WM_WAYLAND, True))

    def test_removed_desktop_is_not_the_target(self):
        (self.data / "xsessions/big-wm.desktop").unlink()
        self.assertEqual(self.last("x11/big-wm").desktop, BIG_WM_WAYLAND)

    def test_newer_login_through_another_manager_wins(self):
        (self.data / "wayland-sessions/plasma.desktop").touch()
        plasma = dict([KDE.journal])
        self.assertEqual(self.last("x11/big-wm", (2000.0, plasma)).desktop, KDE)
        self.assertEqual(self.last("x11/big-wm", (500.0, plasma)).desktop, BIG_WM_X11)


class CurrentTarget(unittest.TestCase):
    def _target(self, **environment: str) -> Target:
        with (
            mock.patch.dict(os.environ, environment, clear=True),
            mock.patch.object(desktop, "installed_desktops", lambda: [KDE, BIG_WM_X11]),
        ):
            return desktop.current_target()

    def test_recovery_session_names_the_target(self):
        # XDG_CURRENT_DESKTOP is the recovery session's, not the target's.
        target = self._target(
            BIG_RECOVERY_DESKTOP="big-wm certain", XDG_CURRENT_DESKTOP="labwc"
        )
        self.assertEqual(target, Target(BIG_WM_X11, True))
        self.assertFalse(self._target(BIG_RECOVERY_DESKTOP="big-wm guess").certain)

    def test_opened_inside_the_desktop(self):
        for name, expected in (
            ("WindowMaker", BIG_WM_X11),
            ("wlmaker", BIG_WM_WAYLAND),
            ("KDE", KDE),
        ):
            with self.subTest(name=name):
                target = self._target(XDG_CURRENT_DESKTOP=name)
                self.assertEqual(target, Target(expected, True))


class JournalRecord(unittest.TestCase):
    def test_asks_for_logins_only(self):
        with mock.patch.object(desktop.subprocess, "run") as run:
            run.return_value.stdout = ""
            desktop._journal_record()
        words = " ".join(run.call_args.args[0])
        self.assertIn("USER_UNIT=big-wm-session.target JOB_TYPE=start", words)
        self.assertFalse(words.endswith("+"))

    def test_unusable_journal_is_no_record(self):
        answers = ("", "not json", json.dumps({"MESSAGE": "x"}))
        for answer in answers:
            with (
                self.subTest(answer=answer),
                mock.patch.object(desktop.subprocess, "run") as run,
            ):
                run.return_value.stdout = answer
                self.assertEqual(desktop._journal_record(), (0.0, {}))
        with mock.patch.object(desktop.subprocess, "run", side_effect=OSError):
            self.assertEqual(desktop._journal_record(), (0.0, {}))


if __name__ == "__main__":
    unittest.main()
