"""System Recovery's window: what a person gets back whatever way a check, a
report or a repair ends. Needs a display (gtk4-broadwayd serves)."""

import os
import sys
import tempfile
import time
import unittest
from ctypes import CDLL
from pathlib import Path
from unittest import mock

TREE = Path(__file__).resolve().parent.parent / "big-recovery/usr/share/big-recovery"
sys.path.insert(0, str(TREE))

import gi

# Before GTK opens a Wayland display, as in __main__.
CDLL("libgtk4-layer-shell.so.0")
for name, version in (("Gtk4LayerShell", "1.0"), ("Gtk", "4.0"), ("Adw", "1")):
    gi.require_version(name, version)
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

Gtk.init_check()
DISPLAY = Gdk.Display.get_default() is not None
if DISPLAY:
    from big_recovery import actions, backups, checks, desktop, tools, window, windows

    app = Adw.Application(
        application_id="br.com.biglinux.Recovery.Test",
        flags=Gio.ApplicationFlags.NON_UNIQUE,
    )
    app.register()


def descendants(widget: Gtk.Widget):
    yield widget
    child = widget.get_first_child()
    while child:
        yield from descendants(child)
        child = child.get_next_sibling()


def words(button: Gtk.Button) -> str:
    child = button.get_child()
    return child.get_label() if isinstance(child, Gtk.Label) else ""


def wait(condition, seconds: float = 5) -> bool:
    """Run the main loop until the condition holds."""
    end = time.monotonic() + seconds
    while not condition() and time.monotonic() < end:
        GLib.MainContext.default().iteration(False)
    return bool(condition())


def running(pid: str) -> bool:
    """False for a zombie too: a container's first process may never reap it."""
    try:
        stat = Path("/proc", pid, "stat").read_text(encoding="utf-8")
    except (FileNotFoundError, ProcessLookupError):
        return False
    return stat.rpartition(")")[2].split()[0] != "Z"


@unittest.skipUnless(DISPLAY, "needs a display")
class WindowTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.bin = Path(folder.name)
        self.state = {
            "disk": lambda: None,
            "update": lambda: None,
            "network": lambda: None,
            "video": lambda: None,
            "connection_type": lambda: "802-3-ethernet",
            "video_driver": lambda: "i915",
            "live": lambda: False,
            "package_manager_running": lambda: False,
        }
        patches = [
            mock.patch.object(checks, name, lambda n=name: self.state[n]())
            for name in self.state
        ]
        path = f"{folder.name}:{os.environ['PATH']}"
        patches.append(mock.patch.dict(os.environ, {"PATH": path}))
        # It would answer this computer's NetworkManager.
        patches.append(mock.patch.object(window.wifi_agent, "register"))
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.window = window.RecoveryWindow(app)
        self.addCleanup(self.window.destroy)

    def button(self, text: str) -> Gtk.Button:
        return next(
            w
            for w in descendants(self.window.nav)
            if isinstance(w, Gtk.Button) and words(w) == text
        )

    def says(self, text: str) -> bool:
        return any(
            text in w.get_label()
            for w in descendants(self.window)
            if isinstance(w, Gtk.Label) and w.get_visible()
        )


class Checks(WindowTest):
    def test_failing_checks_end_as_unknown(self):
        def broken():
            raise OSError("no such file")

        for kind in ("disk", "update", "network", "video"):
            with self.subTest(kind=kind):
                self.state[kind] = broken
                self.window.refresh()
                self.assertTrue(wait(lambda: not self.window.pending))
                self.state[kind] = lambda: None
                self.assertEqual(set(self.window.unknown), {kind})
                self.assertTrue(self.says("no such file"))
                self.assertTrue(self.button("Check again"))

    def test_answers_of_an_earlier_round_are_dropped(self):
        self.assertTrue(wait(lambda: not self.window.pending))
        earlier = self.window.round
        self.window.refresh()
        self.window.check_done(
            earlier, "disk", (checks.Finding("disk", {}), None), None
        )
        self.assertIn("disk", self.window.pending)
        self.assertEqual(self.window.findings, [])

    def test_live_system_is_not_called_healthy(self):
        self.state["live"] = lambda: True
        self.window.refresh()
        self.assertTrue(wait(lambda: not self.window.pending))
        self.assertIn("install media", self.window.headline.get_label())


class UnknownDesktop(WindowTest):
    def test_a_repair_asks_which_desktop_first(self):
        both = [desktop.BIG_WM_X11, desktop.BIG_WM_WAYLAND]
        self.window.target = desktop.Target(both[0], False)
        with mock.patch.object(desktop, "installed_desktops", lambda: both):
            symptom = next(
                w
                for w in descendants(self.window.nav)
                if isinstance(w, Gtk.Button)
                and any(
                    isinstance(c, Gtk.Label) and c.get_label() == "Desktop problem"
                    for c in descendants(w)
                )
            )
            symptom.emit("clicked")
        self.assertIsNotNone(self.window.dialog)
        self.assertEqual(self.window.nav.get_visible_page().get_tag(), "home")
        self.window.dialog.force_close()

    def test_undo_waits_for_the_recovery_session(self):
        self.window.target = desktop.Target(desktop.BIG_WM_X11, True)
        path = actions.DESKTOP_PARTS[desktop.BIG_WM_X11]["menu"][0]
        copy = backups.Backup(Path("/none"), "desktop", "big-wm", 0.0, [path])
        for recovery in (False, True):
            with (
                self.subTest(recovery=recovery),
                mock.patch.object(desktop, "in_recovery_session", lambda r=recovery: r),
                mock.patch.object(backups, "saved", lambda *_args: [copy]),
            ):
                self.window.nav.push(self.window.desktop_page())
                self.assertEqual(self.says("Undo the last change"), recovery)
                self.window.nav.pop_to_tag("home")

    def test_a_reset_that_fails_says_why(self):
        def broken():
            raise actions.subprocess.CalledProcessError(1, ["kwriteconfig6"])

        self.window.change_settings(broken, "done")
        self.assertTrue(self.says("kwriteconfig6"))


class FinishUpdate(WindowTest):
    def test_blocked_from_the_page_itself(self):
        # The page may be older than the lost connection or the filled disk.
        self.assertTrue(wait(lambda: not self.window.pending))
        self.window.nav.push(self.window.update_page())
        blocks = {
            "live": lambda: True,
            "package_manager_running": lambda: True,
            "disk": lambda: checks.Finding("disk", {}),
            "network": lambda: checks.Finding("network", {}),
        }
        for kind, answer in blocks.items():
            usual = self.state[kind]
            with (
                self.subTest(kind=kind),
                mock.patch.object(self.window, "run_steps") as run,
            ):
                self.state[kind] = answer
                self.window.finish_update()
                self.assertTrue(wait(lambda: self.window.dialog))
                run.assert_not_called()
                self.window.dialog.force_close()
                self.assertTrue(wait(lambda: not self.window.dialog))
            self.state[kind] = usual

    def test_two_clicks_run_one_repair(self):
        runs = []
        for _click in range(2):
            self.window.run_steps(
                "title", [lambda done, _line: runs.append(done)], "good", lambda: None
            )
        self.assertEqual(len(runs), 1)
        self.assertFalse(self.window.dock_box.get_sensitive())
        runs[0](False)
        self.assertTrue(self.window.dock_box.get_sensitive())
        self.assertTrue(self.button("Try again"))


class OpeningPrograms(WindowTest):
    """An opener such as xdg-open succeeds even when nothing opened."""

    def setUp(self):
        super().setUp()
        opener = self.bin / "pamac-manager"
        opener.write_text("#!/bin/sh\n", encoding="utf-8")
        opener.chmod(0o755)
        self.window.open_windows = mock.Mock(windows={})
        patch = mock.patch.object(tools, "START_SECONDS", 1)
        patch.start()
        self.addCleanup(patch.stop)

    def _late(self) -> bool:
        return self.window.notice.get_button_label() == "See options"

    def test_no_window_is_said(self):
        self.window.open_tool("programs")
        self.assertTrue(wait(self._late))
        with mock.patch.object(tools, "installed", return_value=False):
            self.window.notice_answered()
            self.assertTrue(wait(lambda: self.window.dialog))
        self.assertTrue(self.window.dialog.has_response("install"))
        self.window.dialog.force_close()

    def test_a_window_ends_the_wait(self):
        for active in (False, True):
            with self.subTest(already_open=active):
                shown = windows.Window("Pamac", "pamac-manager", active)
                self.window.open_tool("programs")
                self.assertTrue(self.window.notice.get_revealed())
                self.window.open_windows.windows = {9: shown}
                self.window.windows_changed()
                self.assertFalse(self.window.notice.get_revealed())
                self.window.opening.clear()
        self.assertFalse(wait(self._late, 2))

    def test_a_second_click_brings_the_hidden_window(self):
        terminal = windows.Window("Terminal", "xterm", True)
        self.window.open_windows.windows = {7: terminal}
        self.window.windows_changed()
        self.window.open_tool("programs")
        terminal.title = "~"
        self.window.windows_changed()
        self.assertTrue(self.window.notice.get_revealed())
        shown = windows.Window("Pamac", "pamac-manager")
        self.window.open_windows.windows = {7: terminal, 9: shown}
        self.window.windows_changed()
        self.window.opening.clear()
        self.window.open_tool("programs")
        activate = self.window.open_windows.activate
        self.assertTrue(wait(lambda: activate.called))
        activate.assert_called_with(9)
        self.assertFalse(wait(self._late, 2))


class Report(WindowTest):
    def setUp(self):
        super().setUp()
        self.window.nav.push(self.window.help_page())
        self.ready = [
            self.button(text)
            for text in ("Create the report link", "Only show it", "Save to a file")
        ]

    def _program(self, script: str) -> None:
        path = self.bin / "big-hardware-info"
        path.write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
        path.chmod(0o755)

    def _send(self) -> None:
        self.ready[0].emit("clicked")
        dialog = self.window.dialog
        dialog.emit("response", "send")
        dialog.force_close()

    def _usable(self) -> bool:
        return all(button.get_sensitive() for button in self.ready)

    def test_every_way_out_brings_the_buttons_back(self):
        for script, answer in (
            ("echo https://example.org/x", "example.org/x"),
            ("echo no route >&2; exit 1", "no route"),
            ("exit 0", "could not be sent"),
            ("exit 3", "report failed"),
        ):
            with self.subTest(script=script):
                self._program(script)
                self._send()
                self.assertTrue(wait(self._usable))
                self.assertTrue(self.says(answer))

    def test_cancel_ends_the_program_and_what_it_started(self):
        marker = self.bin / "child"
        self._program(f"sleep 60 & echo $! >{marker}; wait")
        self._send()
        self.assertFalse(self._usable())
        self.assertTrue(wait(lambda: marker.exists() and marker.read_text()))
        child = marker.read_text().strip()
        self.assertTrue(running(child))
        self.button("Cancel").emit("clicked")
        self.assertTrue(wait(self._usable))
        self.assertTrue(self.says("Cancelled"))
        self.assertTrue(wait(lambda: not running(child)))

    def test_a_failure_takes_the_earlier_link_away(self):
        self._program("echo https://example.org/x")
        self._send()
        self.assertTrue(wait(self._usable))
        self._program("exit 1")
        self._send()
        self.assertTrue(wait(self._usable))
        link = next(
            w
            for w in descendants(self.window)
            if isinstance(w, Gtk.Label) and w.get_label() == "example.org/x"
        )
        self.assertFalse(link.get_visible())


if __name__ == "__main__":
    unittest.main()
