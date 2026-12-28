"""Programs the recovery screen opens: which one runs, why one failed, and
how to install one that is missing."""

from __future__ import annotations

import gettext
import os
import re
import shutil
import subprocess
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass

from gi.repository import Gdk, Gio, GioUnix, GLib

from big_recovery import checks, desktop
from big_recovery.desktop import Command, Desktop

_ = gettext.gettext

# A program that exits with an error this soon never served the person;
# later, the exit code is its own business.
START_SECONDS = 15
LOG_BYTES = 4000


@dataclass(frozen=True)
class Tool:
    title: str
    commands: tuple[Command, ...]
    # The package that brings one of the commands, one root-helper installs.
    package: str = ""


def tool(key: str, target: Desktop) -> Tool:
    """Every program this window opens, by what it is for."""
    match key:
        case "network":
            return Tool(
                _("Network settings"),
                (*desktop.tools(target, "network"), ("nm-connection-editor",)),
                "nm-connection-editor",
            )
        case "files":
            return Tool(
                _("My files"), desktop.tools(target, "files"), "big-wm-fileviewer"
            )
        case "terminal":
            return Tool(_("Terminal"), desktop.tools(target, "terminal"), "xterm")
        case "settings":
            if target in desktop.BIG_WM:
                return Tool(_("Window Maker Preferences"), target.settings)
            own = desktop.tools(target, "settings")
            return Tool(_("Control Center"), (("bigcontrolcenter",), *own))
        case "programs":
            return Tool(_("Programs"), (("pamac-manager",),), "pamac-gtk")
        case "drivers":
            return Tool(
                _("Drivers"), (("big-driver-manager",),), "biglinux-driver-manager"
            )
        case "video-driver":
            return Tool(
                _("Drivers"),
                (("big-driver-manager", "--page", "video"),),
                "biglinux-driver-manager",
            )
        case "information":
            return Tool(
                _("Computer information"),
                (("big-hardware-info",),),
                "big-hardware-info",
            )
        case "program-settings":
            return Tool(
                _("Program settings"), (("biglinux-config",),), "biglinux-config"
            )
        case "layouts":
            return Tool(_("Desktop layouts"), target.layouts)
        case "space":
            return Tool(_("Free up space"), (("big-free-space-gtk",),))
        case "snapshots":
            return Tool(_("Restore points"), (("big-btrfs-snapshot-gtk",),))
        case "screen-reader":
            return Tool(_("Screen reader"), (("orca", "--replace"),), "orca")
    raise KeyError(key)


def resolve(commands: tuple[Command, ...]) -> tuple[Command, Command] | None:
    """The first installed command, split into its NAME=value words and its argv."""
    for command in commands:
        program = next(i for i, word in enumerate(command) if "=" not in word)
        if shutil.which(command[program]):
            return command[:program], command[program:]
    return None


Started = Callable[[int, Command], None]
Ended = Callable[[int, str | None], None]


def launch(found: tuple[Command, Command], started: Started, ended: Ended) -> None:
    """Start a resolved command with an activation token, so the compositor
    brings its window to the front. ended hears why it failed, or None. Raises
    GLib.Error when the program cannot start."""
    assignments, argv = found
    # Without a name, the file goes with the last process that writes to it.
    log = tempfile.TemporaryFile(  # noqa: SIM115 (read when the program ends)
        dir=GLib.get_user_runtime_dir()
    )
    launcher = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.STDERR_MERGE)
    launcher.take_stdout_fd(os.dup(log.fileno()))
    launcher.set_cwd(GLib.get_home_dir())
    if token := _activation_token(argv):
        launcher.setenv("XDG_ACTIVATION_TOKEN", token, True)
        launcher.setenv("DESKTOP_STARTUP_ID", token, True)
    launcher.unsetenv("PYTHONPATH")
    # Taken from this window's environment, which draws itself (__main__).
    if theme := os.environ.get("BIG_RECOVERY_GTK_THEME"):
        launcher.setenv("GTK_THEME", theme, True)
    for assignment in assignments:
        name, value = assignment.split("=", 1)
        launcher.setenv(name, value, True)
    process = launcher.spawnv(list(argv))
    pid = int(process.get_identifier())
    began = time.monotonic()

    def exited(child: Gio.Subprocess, result: Gio.AsyncResult) -> None:
        child.wait_finish(result)
        with log:
            log.seek(max(0, log.seek(0, os.SEEK_END) - LOG_BYTES))
            output = log.read().decode("utf-8", errors="replace")
        signal = child.get_term_sig() if child.get_if_signaled() else 0
        code = 0 if signal else child.get_exit_status()
        early = time.monotonic() - began < START_SECONDS
        ended(pid, failure(code, signal, output) if signal or early else None)

    # No session manager adopts our orphans, and pkexec refuses to run once
    # reparented to PID 1, so the child stays ours and is reaped here.
    process.wait_async(None, exited)
    started(pid, argv)


def _activation_token(argv: Command) -> str | None:
    context = Gdk.Display.get_default().get_app_launch_context()
    return context.get_startup_notify_id(app_info(argv), [])


# What a program prints when it could not start, in the C and translated
# locales alike: these words come from the libraries, not from catalogs.
_REASONS = (
    (
        r"not authorized|polkit.*(denied|dismissed)",
        lambda: _("It needs the password of an administrator of this computer."),
    ),
    (
        (
            r"ModuleNotFoundError|ImportError|Namespace \S+ not available"
            r"|error while loading shared libraries"
        ),
        lambda: _(
            "One of its own components is missing. Finish the update, or install "
            "the program again."
        ),
    ),
    (
        r"DBus\.Error\.(ServiceUnknown|Spawn|NameHasNoOwner)|Failed to connect to .*bus",
        lambda: _("A service it depends on is not running. Restart the computer."),
    ),
    (
        r"(cannot|can't|could not|unable to) (open|connect to) .*display",
        lambda: _("It only works in a graphical mode this screen does not offer."),
    ),
    (
        r"unrecogni[sz]ed (option|argument)|unknown option|invalid option",
        lambda: _("The installed version is too old for this. Update the system."),
    ),
)


def failure(code: int, signal: int, output: str) -> str | None:
    """Why a program that just ended did not work, in the person's words."""
    # The person, or this session, closed it.
    if (code == 0 and signal == 0) or signal in (1, 2, 9, 15):
        return None
    if signal:
        return _("The program stopped by an error of its own (signal %d).") % signal
    for pattern, reason in _REASONS:
        if re.search(pattern, output, re.IGNORECASE):
            return reason()
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    if lines:
        return printable(lines[-1])[:300]
    return _("The program closed right away with error %d.") % code


def error_line(output: str) -> str:
    """The line of a failed command's output that says why: its last error, or
    its last words."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    errors = [
        line for line in lines if re.match(r"(==> )?error\b", line, re.IGNORECASE)
    ]
    return (errors or lines or [_("It ended without saying why.")])[-1][:300]


def printable(text: str) -> str:
    """Another program's output without its control characters."""
    text = re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]", "", text)
    return "".join(c for c in text if c.isprintable() or c == "\n")


def app_info(argv: Command) -> Gio.AppInfo | None:
    """The menu entry that runs exactly argv, for its name and icon. KDE names
    a settings module's entry after the module kcmshell6 is given."""
    if argv[0] == "kcmshell6" and len(argv) == 2:
        try:
            return GioUnix.DesktopAppInfo.new(f"{argv[1]}.desktop")
        except TypeError:
            return None  # no such entry
    for info in Gio.AppInfo.get_all():
        try:
            ok, words = GLib.shell_parse_argv(info.get_commandline() or "")
        except GLib.Error:
            continue
        if ok and tuple(w for w in words if not w.startswith("%")) == argv:
            return info
    return None


class InstallBlocked(Exception):
    """Why a missing program cannot be installed now, in the person's words."""


class UpdateFirst(InstallBlocked):
    """Installing now would be a partial upgrade."""


@dataclass(frozen=True)
class InstallPlan:
    packages: list[str]
    size: int  # bytes to download
    repositories: list[str]


def install_plan(package: str) -> InstallPlan:
    """What installing the package brings, or InstallBlocked. Changes nothing;
    slow enough for a thread."""
    if checks.package_manager_running():
        raise InstallBlocked(
            _("Another program is installing or updating. Wait for it to finish.")
        )
    if checks.update() is not None:
        raise InstallBlocked(_("Finish the interrupted update first."))
    if checks.disk() is not None:
        raise InstallBlocked(_("Free up space first."))
    if checks.network() is not None:
        raise InstallBlocked(_("Connect to the internet first."))
    # A package from a newer list than the installed system's would replace
    # some of its libraries and leave the others: a partial upgrade.
    waiting = _pacman("-Qu").stdout.splitlines()
    if any("[ignored]" not in line for line in waiting):
        raise UpdateFirst(
            _("The system has updates waiting. Update it first; then install this.")
        )
    result = _pacman("-S", "--print", "--print-format", "%r\t%n\t%s", package)
    rows = [line.split("\t") for line in result.stdout.splitlines() if "\t" in line]
    if result.returncode != 0 or not rows:
        raise InstallBlocked(
            _("The program was not found in this computer's repositories.")
            + "\n"
            + printable(result.stderr.strip())[:300]
        )
    return InstallPlan(
        [name for _repository, name, _size in rows],
        sum(int(size) for _repository, _name, size in rows),
        sorted({repository for repository, _name, _size in rows}),
    )


def installed(package: str) -> bool:
    """The package, or another that provides it."""
    return _pacman("-T", package).returncode == 0


def _pacman(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["pacman", *args],
        capture_output=True,
        check=False,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "LC_ALL": "C"},
        timeout=30,
    )
