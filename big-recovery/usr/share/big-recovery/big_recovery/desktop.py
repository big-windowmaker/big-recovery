"""The desktop to repair: the one the person logged in to last.

WDM keeps each account's last session in a file, and the user's journal keeps
a line from each desktop's session; the newest record names the desktop. It
is a guess when neither has any.
"""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

DATA_DIRS = (Path("/usr/share"),)
WDM_SESSIONS = Path("/var/lib/wdm/sessions")
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
# Seconds between a desktop's start and its line in the journal.
LOGIN_SECONDS = 120

Command = tuple[str, ...]


@dataclass(frozen=True)
class Desktop:
    name: str
    title: str
    # Its session files, "wayland/NAME" or "x11/NAME"; the first installed one
    # is the session to log in to after the repair.
    sessions: tuple[str, ...]
    # The fields of a journal line that only this desktop's login leaves.
    journal: tuple[str, str]
    # Commands, in order of preference; NAME=value words come before the program.
    network: tuple[Command, ...]
    files: tuple[Command, ...]
    terminal: tuple[Command, ...]
    settings: tuple[Command, ...]
    # The desktop's ready-made layouts, chosen with one click.
    layouts: tuple[Command, ...] = ()


# GNOME's settings exit at once unless the session names itself GNOME.
GNOME_SETTINGS = "XDG_CURRENT_DESKTOP=GNOME"

KDE = Desktop(
    name="kde",
    title="KDE Plasma",
    sessions=("wayland/plasma", "x11/plasmax11", "x11/plasma"),
    journal=("_SYSTEMD_USER_UNIT", "plasma-plasmashell.service"),
    network=(("kcmshell6", "kcm_networkmanagement"),),
    files=(("dolphin",),),
    terminal=(("konsole",),),
    settings=(("systemsettings",),),
    layouts=(("XDG_CURRENT_DESKTOP=KDE", "big-theme-gui"),),
)
GNOME = Desktop(
    name="gnome",
    title="GNOME",
    sessions=("wayland/gnome", "x11/gnome-xorg", "x11/gnome"),
    journal=("SYSLOG_IDENTIFIER", "gnome-shell"),
    network=((GNOME_SETTINGS, "gnome-control-center", "wifi"),),
    files=(("nautilus",),),
    terminal=(("ptyxis",), ("kgx",), ("gnome-terminal",)),
    settings=((GNOME_SETTINGS, "gnome-control-center"),),
    # Without GNOME Shell, Big GNOME Center keeps the layout for the next login.
    layouts=(("big-gnome-center",),),
)
BIGDESKTOP = Desktop(
    name="bigdesktop",
    title="BigDesktop",
    sessions=("wayland/biglinux",),
    # bigshell-session logs to the journal only from a terminal (greetd), so
    # the user manager's own line for starting the shell marks the login.
    journal=("USER_UNIT", "bigshell-hosted.service"),
    # bigshell-settings opens only inside a running BigDesktop shell, which
    # the recovery session does not start. Without another desktop's window,
    # NetworkManager's own nmtui lists the Wi-Fi networks to join.
    network=(
        ("kcmshell6", "kcm_networkmanagement"),
        (GNOME_SETTINGS, "gnome-control-center", "wifi"),
        ("bigterminal", "--close-after-execute", "-e", "nmtui", "connect"),
    ),
    files=(("bigfiles",), ("nautilus",), ("dolphin",)),
    terminal=(("bigterminal",), ("kgx",), ("konsole",)),
    settings=((GNOME_SETTINGS, "gnome-control-center"), ("systemsettings",)),
)
# big-wm-open and big-wm-terminal open the programs the person chose, and the
# edition's own when none was. nm-connection-editor only edits connections:
# nmtui, in a terminal, is what lists the Wi-Fi networks in range.
_BIG_WM_TOOLS = {
    "network": (
        ("big-wm-terminal", "--", "nmtui", "connect"),
        ("nm-connection-editor",),
    ),
    "files": (("big-wm-open", "files"), ("big-wm-fileviewer",)),
    "terminal": (("big-wm-terminal",), ("ashyterm",), ("xterm",)),
}
BIG_WM_X11 = Desktop(
    name="big-wm",
    title="Big WindowMaker (X11)",
    sessions=("x11/big-wm",),
    journal=("USER_UNIT", "big-wm-session.target"),
    settings=(("WPrefs",),),
    **_BIG_WM_TOOLS,
)
BIG_WM_WAYLAND = Desktop(
    name="big-wm-wayland",
    title="Big WindowMaker (Wayland)",
    sessions=("wayland/big-wm-wayland",),
    journal=("USER_UNIT", "big-wm-session.target"),
    settings=(("WPrefs",),),
    **_BIG_WM_TOOLS,
)
BIG_WM = (BIG_WM_X11, BIG_WM_WAYLAND)
DESKTOPS = (*BIG_WM, KDE, GNOME, BIGDESKTOP)


@dataclass(frozen=True)
class Target:
    desktop: Desktop
    # False when no record names it: the person is asked before a change.
    certain: bool


def session(desktop: Desktop, data_dirs: tuple[Path, ...] = DATA_DIRS) -> str | None:
    """The desktop's first installed session, as "wayland/NAME" or "x11/NAME"."""
    for name in desktop.sessions:
        kind, file = name.split("/")
        folder = "wayland-sessions" if kind == "wayland" else "xsessions"
        if any((data / folder / f"{file}.desktop").exists() for data in data_dirs):
            return name
    return None


def installed_desktops() -> list[Desktop]:
    return [desktop for desktop in DESKTOPS if session(desktop)]


def by_name(name: str) -> Desktop | None:
    return next((d for d in DESKTOPS if d.name == name), None)


def _wdm_record(
    user: str, sessions: Path = WDM_SESSIONS
) -> tuple[float, Desktop | None]:
    """When WDM last started a session for the account, and its desktop."""
    path = sessions / user
    try:
        name = path.read_text(encoding="utf-8", errors="replace").strip()
        when = path.stat().st_mtime
    except OSError:
        return 0.0, None  # another login manager, or a first login
    return when, next((d for d in DESKTOPS if name in d.sessions), None)


def _journal_record() -> tuple[float, dict]:
    """The newest journal line a desktop's login left, with one query for all
    of them: journalctl walks back from the end and stops at the first."""
    words = []
    for field, value in dict.fromkeys(d.journal for d in DESKTOPS):
        # The user manager also writes a line when it stops the unit.
        start = ("JOB_TYPE=start",) if field == "USER_UNIT" else ()
        words += [f"{field}={value}", *start, "+"]
    words.pop()
    fields = ",".join(dict.fromkeys(d.journal[0] for d in DESKTOPS))
    try:
        result = subprocess.run(
            ["journalctl", "--user", "-n", "1", "-o", "json"]
            + [f"--output-fields={fields}", *words],
            capture_output=True,
            check=False,
            encoding="utf-8",
            timeout=5,
        )
        line = json.loads(result.stdout)
        return int(line["__REALTIME_TIMESTAMP"]) / 1e6, line
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError):
        return 0.0, {}  # no journal, or none of these desktops in it


def _big_wm_variant(when: float, wdm: Desktop | None, cache: Path = CACHE) -> Desktop:
    """Both Big WindowMaker sessions start the same target. WDM's record tells
    them apart; without it, wlmaker's log, which each Wayland login rewrites."""
    if wdm in BIG_WM:
        return wdm
    try:
        wayland = (cache / "wlmaker.log").stat().st_mtime >= when - LOGIN_SECONDS
    except OSError:
        wayland = False
    return BIG_WM_WAYLAND if wayland else BIG_WM_X11


def last_desktop() -> Target:
    """Reads the disk and the journal: for the session script, before any window."""
    wdm_when, wdm = _wdm_record(os.environ.get("USER", ""))
    seen, line = _journal_record()
    found = next((d for d in DESKTOPS if line.get(d.journal[0]) == d.journal[1]), None)
    if found in BIG_WM:
        found = _big_wm_variant(seen, wdm)
    if wdm and wdm_when >= seen:
        found = wdm
    if found and session(found):
        return Target(found, True)
    return _guess()


def _guess() -> Target:
    installed = installed_desktops()
    return Target(installed[0] if installed else KDE, len(installed) == 1)


def current_target() -> Target:
    """The desktop named by the recovery session, or the one this program was
    opened in."""
    name, _, certainty = os.environ.get("BIG_RECOVERY_DESKTOP", "").partition(" ")
    if named := by_name(name):
        return Target(named, certainty == "certain")
    running = {
        "WindowMaker": BIG_WM_X11,
        "wlmaker": BIG_WM_WAYLAND,
        "KDE": KDE,
        "GNOME": GNOME,
    }
    for word in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":"):
        if word in running:
            return Target(running[word], True)
    return _guess()


def in_recovery_session() -> bool:
    return "BIG_RECOVERY_DESKTOP" in os.environ


def tools(desktop: Desktop, kind: str) -> tuple[Command, ...]:
    """The desktop's own commands of a kind ("network", "files", "terminal",
    "settings"), then those of the other desktops, which may be installed too."""
    commands = dict.fromkeys(getattr(desktop, kind))
    for other in DESKTOPS:
        commands.update(dict.fromkeys(getattr(other, kind)))
    return tuple(commands)
