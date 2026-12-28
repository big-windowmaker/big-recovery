"""The list of open windows, against a compositor of a few lines that speaks
Wayland's wire format as wayland.xml and wlr-foreign-toplevel define it."""

import os
import socket
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TREE = Path(__file__).resolve().parent.parent / "big-recovery/usr/share/big-recovery"
sys.path.insert(0, str(TREE))

from big_recovery import windows
from gi.repository import GLib

REGISTRY, SEAT, MANAGER = 2, 3, 4
WINDOW = 0xFF000001


def message(sender: int, opcode: int, body: bytes = b"") -> bytes:
    return struct.pack("=II", sender, (len(body) + 8) << 16 | opcode) + body


def text(value: str) -> bytes:
    data = value.encode() + b"\0"
    return struct.pack("=I", len(data)) + data + bytes(-len(data) % 4)


def offer(name: int, interface: str) -> bytes:
    body = struct.pack("=I", name) + text(interface) + struct.pack("=I", 1)
    return message(REGISTRY, 0, body)


class OpenWindows(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.addCleanup(server.close)
        path = str(Path(folder.name) / "wayland")
        server.bind(path)
        server.listen()
        self.heard = []
        with mock.patch.dict(os.environ, {"WAYLAND_DISPLAY": path}):
            self.list = windows.OpenWindows(lambda: self.heard.append(self._titles()))
        self.addCleanup(self._handle_events)
        self.peer, _address = server.accept()
        self.addCleanup(self.peer.close)

    def _titles(self) -> list[tuple[str, str]]:
        return [(w.title, w.app_id) for w in self.list.windows.values()]

    def _handle_events(self) -> None:
        while GLib.MainContext.default().iteration(False):
            pass

    def _send(self, data: bytes) -> None:
        self.peer.sendall(data)
        self._handle_events()

    def _open(self) -> None:
        self._send(offer(7, "wl_seat") + offer(9, windows.MANAGER))
        self._send(
            message(MANAGER, 0, struct.pack("=I", WINDOW))
            + message(WINDOW, 0, text("Arquivos: ação"))
            + message(WINDOW, 1, text("big-wm-fileviewer"))
            + message(WINDOW, 5)
        )

    def test_opens_and_closes(self):
        self._open()
        self.assertEqual(self.heard, [[("Arquivos: ação", "big-wm-fileviewer")]])
        self._send(message(WINDOW, 6))
        self.assertEqual(self.heard[-1], [])

    def test_knows_the_active_window(self):
        self._open()
        for states, active in (((0, 2), True), ((), False)):
            size = struct.pack("=I", 4 * len(states))
            body = size + struct.pack(f"={len(states)}I", *states)
            self._send(message(WINDOW, 4, body) + message(WINDOW, 5))
            self.assertEqual(self.list.windows[WINDOW].active, active)

    def test_messages_cut_anywhere(self):
        data = (
            offer(7, "wl_seat")
            + offer(9, windows.MANAGER)
            + message(MANAGER, 0, struct.pack("=I", WINDOW))
            + message(WINDOW, 0, text("Title"))
            + message(WINDOW, 5)
        )
        for byte in data:
            self._send(bytes([byte]))
        self.assertEqual(self.heard, [[("Title", "")]])

    def test_activate_names_the_window_and_the_seat(self):
        self._open()
        self.peer.recv(65536)
        self.list.activate(WINDOW)
        self.assertEqual(
            self.peer.recv(65536), message(WINDOW, 4, struct.pack("=I", SEAT))
        )

    def test_compositor_without_the_protocol(self):
        self._send(offer(7, "wl_seat") + offer(8, "wl_shm"))
        self.assertEqual((self.heard, self.list.windows), ([], {}))

    def test_lost_connection_empties_the_list(self):
        self._open()
        self.peer.close()
        self._handle_events()
        self.assertEqual(self.heard[-1], [])


if __name__ == "__main__":
    unittest.main()
