"""What the recovery screen changes, and the facts it shows before it does."""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

from gi.repository import Gio, GLib

from big_recovery import backups
from big_recovery.desktop import (
    BIG_WM_WAYLAND,
    BIG_WM_X11,
    BIGDESKTOP,
    GNOME,
    KDE,
    Desktop,
)

ROOT_HELPER = "/usr/lib/big-recovery/root-helper"
MODULES = Path("/usr/lib/modules")
HOME = Path.home()
CONFIG = Path(GLib.get_user_config_dir())
BIG_WM_DISPLAY = CONFIG / "big-wm" / "display-resolution"

# pkexec's own exit statuses: the person closed the password dialog, or the
# password was not an administrator's.
PKEXEC_DISMISSED = 126
PKEXEC_NOT_AUTHORIZED = 127


def run_root(
    args: list[str], on_line: Callable[[str], None], on_done: Callable[[int], None]
) -> None:
    """Run the root helper through pkexec, line by line, without blocking the
    UI. on_done always gets the exit status, -1 when it could not start."""
    try:
        process = Gio.Subprocess.new(
            ["pkexec", ROOT_HELPER, *args],
            Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE,
        )
    except GLib.Error as error:
        on_line(error.message)
        on_done(-1)
        return
    stream = Gio.DataInputStream.new(process.get_stdout_pipe())

    def finished(proc: Gio.Subprocess, result: Gio.AsyncResult) -> None:
        proc.wait_finish(result)
        on_done(proc.get_exit_status())

    def read(source: Gio.DataInputStream, result: Gio.AsyncResult) -> None:
        # Package scripts may print anything: a line that is not UTF-8 is
        # skipped, never the end of reading, or pacman would block on a full
        # pipe while holding its lock. None is the end of the output.
        try:
            line, _length = source.read_line_finish_utf8(result)
        except GLib.Error:
            line = ""
        if line is None:
            process.wait_async(None, finished)
            return
        on_line(line)
        source.read_line_async(GLib.PRIORITY_DEFAULT, None, read)

    stream.read_line_async(GLib.PRIORITY_DEFAULT, None, read)


class PackageProgress:
    """How far a pacman run is, from its own lines: "Packages (12)" before the
    changes, then one line per package changed."""

    def __init__(self) -> None:
        self.total = 0
        self.changed = 0

    def feed(self, line: str) -> float | None:
        """The fraction of the packages changed, None before the changes start."""
        if match := re.match(r"Packages? \((\d+)\)", line):
            self.total = int(match[1])
            self.changed = 0
        elif re.match(
            r"(installing|upgrading|reinstalling|downgrading|removing) ", line
        ):
            self.changed += 1
        if not self.total or not self.changed:
            return None
        return min(self.changed / self.total, 1.0)


def kernels(modules: Path = MODULES) -> list[tuple[str, bool]]:
    """(release, running) of each installed kernel, newest release first; the
    root helper finds its GRUB entry."""
    running = os.uname().release
    releases = sorted((p.parent.name for p in modules.glob("*/vmlinuz")), reverse=True)
    return [(release, release == running) for release in releases]


# Files that hold other settings too: the reset takes its own keys out of them.
# KDE writes through a link to one, so the real file is what is saved.
KDE_SHARED = ((CONFIG / "kdeglobals").resolve(), (CONFIG / "kwinrc").resolve())
# The settings GNOME keeps outside its monitor file, in dconf.
GNOME_ZOOM = (
    ("org.gnome.desktop.a11y.applications", "screen-magnifier-enabled"),
    ("org.gnome.desktop.interface", "text-scaling-factor"),
)


def display_settings(desktop: Desktop) -> list[Path]:
    """The files that hold the desktop's saved monitor layout, scale and zoom."""
    candidates = {
        KDE: [
            CONFIG / "kwinoutputconfig.json",
            Path(GLib.get_user_data_dir()) / "kscreen",
            *KDE_SHARED,
        ],
        GNOME: [CONFIG / "monitors.xml"],
        BIGDESKTOP: [CONFIG / "big-screens"],
        # The old ARandR scripts, and wlmaker's own record, would come back as
        # profiles at the next login.
        BIG_WM_X11: [
            *_display_profiles("x11"),
            CONFIG / "big-wm" / "monitors",
            HOME / ".screenlayout",
        ],
        BIG_WM_WAYLAND: [
            *_display_profiles("wayland"),
            CONFIG / "wlmaker" / "OutputState.plist",
        ],
    }[desktop]
    return [path for path in candidates if path.exists() or path.is_symlink()]


def reset_display(desktop: Desktop) -> backups.Backup | bool | None:
    """Return the screen to its recommended size at the next login: remove
    display_settings, keeping what else those files hold. Returns the backup
    that undoes it, True when only GNOME's dconf keys were reset, None when
    nothing was saved."""
    paths = display_settings(desktop)
    backup = backups.save("display", desktop.name, paths) if paths else None
    for path in paths:
        if path.parent == BIG_WM_DISPLAY:
            _forget_profiles(path, desktop.sessions[0].split("/")[0])
        elif path not in KDE_SHARED:
            backups.remove(path)
    if desktop is KDE:
        for file, group, key in (
            ("kdeglobals", "KScreen", "ScaleFactor"),
            ("kdeglobals", "KScreen", "ScreenScaleFactors"),
            ("kwinrc", "Plugins", "zoomEnabled"),
            ("kwinrc", "Effect-zoom", "InitialZoom"),
        ):
            words = ["--file", file, "--group", group, "--key", key, "--delete"]
            subprocess.run(["kwriteconfig6", *words], check=True, timeout=10)
    elif desktop is GNOME:
        for name in GNOME_ZOOM:
            subprocess.run(["gsettings", "reset", *name], check=True, timeout=10)
        return backup or True
    return backup


def _display_profiles(session: str) -> list[Path]:
    """The profile files (the second is read when the first is damaged) with
    something of this session, "x11" or "wayland"."""
    found = []
    for path in (
        BIG_WM_DISPLAY / "profiles.json",
        BIG_WM_DISPLAY / "profiles.json.bak",
    ):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            mine = any(p.get("session") == session for p in data["profiles"])
        except FileNotFoundError:
            continue
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            # Damaged: its owner ignores it, and so may go. One that cannot
            # be read fails in the reset, which says why.
            mine = True
        if mine:
            found.append(path)
    return found


def _forget_profiles(path: Path, session: str) -> None:
    """Drop one session's profiles; the other session's stay."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        data["profiles"] = [p for p in data["profiles"] if p.get("session") != session]
        data["last_applied"] = {
            key: value
            for key, value in data.get("last_applied", {}).items()
            if not key.startswith(f"{session}\n")
        }
    except (ValueError, KeyError, TypeError, AttributeError):
        path.unlink()
        return
    with tempfile.NamedTemporaryFile(
        "w", dir=path.parent, prefix=".profiles-", delete=False, encoding="utf-8"
    ) as new:
        json.dump(data, new, ensure_ascii=False, indent=2)
    os.replace(new.name, path)


# The parts of Big WindowMaker's desktop that start over from the edition's
# defaults at the next login once their file is gone (big-wm-firstrun).
_GNUSTEP = HOME / "GNUstep" / "Defaults"
_WLMAKER = CONFIG / "wlmaker"
DESKTOP_PARTS = {
    BIG_WM_X11: {
        "dock": (_GNUSTEP / "WMState",),
        "menu": (_GNUSTEP / "WMRootMenu",),
        "preferences": (_GNUSTEP / "WindowMaker", _GNUSTEP / "WMGLOBAL"),
        "windows": (_GNUSTEP / "WMWindowAttributes",),
    },
    BIG_WM_WAYLAND: {
        "dock": (_WLMAKER / "State.plist",),
        "menu": (_WLMAKER / "RootMenu.plist",),
        "preferences": (_WLMAKER / "Config.plist",),
    },
}


def reset_desktop(desktop: Desktop, parts: list[str]) -> backups.Backup | None:
    """Return the chosen parts of the desktop to the edition's defaults."""
    paths = [
        path
        for part in parts
        for path in DESKTOP_PARTS[desktop][part]
        if path.exists() or path.is_symlink()
    ]
    if not paths:
        return None
    backup = backups.save("desktop", desktop.name, paths)
    for path in paths:
        backups.remove(path)
    return backup
