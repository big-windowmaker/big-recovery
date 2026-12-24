"""Finding, starting and installing the programs System Recovery opens."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from unittest import mock

TREE = Path(__file__).resolve().parent.parent / "big-recovery/usr/share/big-recovery"
sys.path.insert(0, str(TREE))

from big_recovery import checks, tools
from gi.repository import GLib


class Resolve(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.bin = Path(folder.name)
        patch = mock.patch.dict(os.environ, {"PATH": folder.name})
        patch.start()
        self.addCleanup(patch.stop)

    def _program(self, name: str, mode: int = 0o755) -> None:
        (self.bin / name).write_text("#!/bin/sh\n", encoding="utf-8")
        (self.bin / name).chmod(mode)

    def test_first_installed_command(self):
        self._program("second")
        commands = (("first", "-a"), ("GDK_BACKEND=x11", "second", "-b"))
        self.assertEqual(
            tools.resolve(commands), (("GDK_BACKEND=x11",), ("second", "-b"))
        )

    def test_missing_or_not_executable(self):
        self._program("broken", 0o644)
        self.assertIsNone(tools.resolve((("absent",), ("broken",))))


class Failure(unittest.TestCase):
    def test_closed_by_the_person(self):
        for code, signal in ((0, 0), (0, 15), (0, 1)):
            self.assertIsNone(tools.failure(code, signal, "warning: x"))

    def test_reason_reaches_the_person(self):
        self.assertIn("11", tools.failure(0, 11, ""))
        self.assertIn("7", tools.failure(7, 0, ""))
        self.assertEqual(
            tools.failure(1, 0, "a\n\x1b[31mlast words\x1b[0m\n"), "last words"
        )

    def test_known_causes_replace_a_traceback(self):
        output = "Traceback\nModuleNotFoundError: No module named 'gi'\n"
        self.assertNotIn("Traceback", tools.failure(1, 0, output))
        self.assertNotIn("ModuleNotFoundError", tools.failure(1, 0, output))


class ErrorLine(unittest.TestCase):
    def test_the_line_that_says_why(self):
        for output, expected in (
            ("error: one\nerror: two\n==> hook\n", "error: two"),
            ("==> ERROR: no kernel\ndone\n", "==> ERROR: no kernel"),
            ("errors are fine\nlast\n\n", "last"),
        ):
            with self.subTest(output=output):
                self.assertEqual(tools.error_line(output), expected)

    def test_silence_is_said(self):
        self.assertTrue(tools.error_line(" \n"))


class Launch(unittest.TestCase):
    def _run(self, *argv: str) -> str | None:
        """What the person hears of a program that ended."""
        loop = GLib.MainLoop()
        heard = []

        def ended(_pid: int, reason: str | None) -> None:
            heard.append(reason)
            loop.quit()

        with (
            tempfile.TemporaryDirectory() as folder,
            mock.patch.object(tools, "_activation_token", lambda _argv: None),
            mock.patch.object(tools.GLib, "get_user_runtime_dir", lambda: folder),
        ):
            tools.launch(((), argv), lambda _pid, _argv: None, ended)
            GLib.timeout_add_seconds(5, loop.quit)
            loop.run()
            self.assertEqual(list(Path(folder).iterdir()), [])
        return heard[0]

    def test_a_program_that_dies_at_once_is_reported(self):
        self.assertEqual(
            self._run("sh", "-c", "echo no display >&2; exit 3"), "no display"
        )

    def test_a_handed_over_window_is_no_failure(self):
        # A single-instance program ends at once, with 0, after waking its window.
        self.assertIsNone(self._run("true"))

    def test_a_program_that_cannot_start_raises(self):
        with self.assertRaises(GLib.Error):
            self._run("/nonexistent/program")


class InstallPlan(unittest.TestCase):
    def _plan(self, waiting: str = "", code: int = 0, rows: str = "", **found):
        answers = {
            "-Qu": CompletedProcess([], 0, waiting, ""),
            "-S": CompletedProcess([], code, rows, "error: target not found: x"),
        }
        state = {"package_manager_running": False} | dict.fromkeys(
            ("update", "disk", "network")
        )
        state |= found
        with (
            mock.patch.multiple(
                checks, **{k: (lambda *_a, v=v: v) for k, v in state.items()}
            ),
            mock.patch.object(tools, "_pacman", lambda *args: answers[args[0]]),
        ):
            return tools.install_plan("x")

    def test_what_it_brings(self):
        plan = self._plan(rows="extra\tx\t100\nbig-wm\ty\t23\n")
        self.assertEqual(
            (plan.packages, plan.size, plan.repositories),
            (["x", "y"], 123, ["big-wm", "extra"]),
        )

    def test_refused(self):
        rows = "extra\tx\t100\n"
        for case in (
            {"package_manager_running": True},
            {"update": object()},
            {"disk": object()},
            {"network": object()},
            {"waiting": "glibc 1 -> 2\n"},  # it would upgrade only a part
            {"code": 1},
        ):
            with self.subTest(case=case), self.assertRaises(tools.InstallBlocked):
                self._plan(**{"rows": rows} | case)

    def test_ignored_updates_do_not_wait(self):
        self.assertTrue(self._plan("linux 1 -> 2 [ignored]\n", rows="extra\tx\t1\n"))


if __name__ == "__main__":
    unittest.main()
