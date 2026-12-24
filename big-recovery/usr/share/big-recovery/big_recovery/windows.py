"""Windows of the programs opened from the recovery screen, brought to the
front: by KWin through a script, by labwc and the other wlroots compositors
through wlr-foreign-toplevel-management. Mutter and big-compositor offer other
programs no way to do it."""

from __future__ import annotations

import os
import socket
import struct
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from gi.repository import Gio, GLib, GLibUnix

KWIN = "org.kde.KWin"
MANAGER = "zwlr_foreign_toplevel_manager_v1"
KWIN_SCRIPT = """
for (const window of workspace.windowList()) {
    if (window.pid === %d) {
        workspace.activeWindow = window;
        break;
    }
}
"""


def _call(
    name: str, path: str, interface: str, method: str, args: GLib.Variant | None
) -> GLib.Variant:
    return Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(
        name, path, interface, method, args, None, Gio.DBusCallFlags.NONE, 2000, None
    )


def kwin_running() -> bool:
    try:
        return _call(
            "org.freedesktop.DBus",
            "/org/freedesktop/DBus",
            "org.freedesktop.DBus",
            "NameHasOwner",
            GLib.Variant("(s)", (KWIN,)),
        ).unpack()[0]
    except GLib.Error:
        return False  # no session bus, and KWin needs one


def raise_kwin(pid: int) -> None:
    """Activate the window of process pid through a KWin script."""
    name = f"big-recovery-raise-{pid}"
    with tempfile.NamedTemporaryFile(
        "w", suffix=".js", delete=False, encoding="utf-8"
    ) as script:
        script.write(KWIN_SCRIPT % pid)
    try:
        number = _call(
            KWIN,
            "/Scripting",
            "org.kde.kwin.Scripting",
            "loadScript",
            GLib.Variant("(ss)", (script.name, name)),
        ).unpack()[0]
        _call(KWIN, f"/Scripting/Script{number}", "org.kde.kwin.Script", "run", None)
        _call(
            KWIN,
            "/Scripting",
            "org.kde.kwin.Scripting",
            "unloadScript",
            GLib.Variant("(s)", (name,)),
        )
    finally:
        Path(script.name).unlink(missing_ok=True)


@dataclass
class Window:
    title: str = ""
    app_id: str = ""
    active: bool = False


class OpenWindows:
    """The compositor's windows, kept up to date over a Wayland connection of
    its own: GTK does not hand its own connection to Python. changed hears of
    every new list; without the protocol the list stays empty."""

    DISPLAY, REGISTRY = 1, 2

    def __init__(self, changed: Callable[[], None]) -> None:
        self.windows: dict[int, Window] = {}
        self.changed = changed
        self.unread = b""
        # The objects bound below by interface; the protocol takes this
        # client's ids only in sequence.
        self.bound: dict[str, int] = {}
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        # An absolute WAYLAND_DISPLAY replaces the folder.
        path = Path(GLib.get_user_runtime_dir()) / os.environ["WAYLAND_DISPLAY"]
        self.socket.connect(str(path))
        self._send(self.DISPLAY, 1, struct.pack("=I", self.REGISTRY))
        GLibUnix.fd_add_full(
            GLib.PRIORITY_DEFAULT,
            self.socket.fileno(),
            GLib.IOCondition.IN | GLib.IOCondition.HUP,
            self._readable,
        )

    def activate(self, window: int) -> None:
        self._send(window, 4, struct.pack("=I", self.bound["wl_seat"]))

    def _send(self, target: int, opcode: int, body: bytes) -> None:
        self.socket.sendall(
            struct.pack("=II", target, (len(body) + 8) << 16 | opcode) + body
        )

    def _bind(self, interface: str, name: int) -> None:
        self.bound[interface] = self.REGISTRY + 1 + len(self.bound)
        text = interface.encode() + b"\0"
        text += bytes(-len(text) % 4)
        self._send(
            self.REGISTRY,
            0,
            struct.pack("=II", name, len(interface) + 1)
            + text
            + struct.pack("=II", 1, self.bound[interface]),
        )

    def _readable(self, *_args) -> bool:
        try:
            data = self.socket.recv(65536)
        except ConnectionResetError:
            data = b""  # the compositor ended with messages of ours unread
        if not data:
            self.socket.close()
            self.windows.clear()
            self.changed()
            return GLib.SOURCE_REMOVE
        self.unread += data
        changed = False
        while len(self.unread) >= 8:
            sender, word = struct.unpack_from("=II", self.unread)
            size = word >> 16
            if len(self.unread) < size:
                break
            body, self.unread = self.unread[8:size], self.unread[size:]
            changed |= self._event(sender, word & 0xFFFF, body)
        if changed:
            self.changed()
        return GLib.SOURCE_CONTINUE

    def _event(self, sender: int, opcode: int, body: bytes) -> bool:
        """One message; True when it completes a change to the list."""
        if sender == self.REGISTRY and opcode == 0:
            interface = _string(body, 4)
            if interface in ("wl_seat", MANAGER) and interface not in self.bound:
                self._bind(interface, struct.unpack_from("=I", body)[0])
        elif sender == self.bound.get(MANAGER) and opcode == 0:
            self.windows[struct.unpack("=I", body)[0]] = Window()
        elif window := self.windows.get(sender):
            if opcode == 0:
                window.title = _string(body)
            elif opcode == 1:
                window.app_id = _string(body)
            elif opcode == 4:  # an array of states, its size first; 2 is active
                states = struct.unpack(f"={len(body) // 4}I", body)[1:]
                window.active = 2 in states
            elif opcode == 6:  # closed
                del self.windows[sender]
                self._send(sender, 7, b"")
                return True
            return opcode == 5  # done
        return False


def _string(body: bytes, at: int = 0) -> str:
    size = struct.unpack_from("=I", body, at)[0]
    return body[at + 4 : at + 3 + size].decode("utf-8", errors="replace")
