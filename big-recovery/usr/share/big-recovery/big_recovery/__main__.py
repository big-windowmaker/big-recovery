"""big-recovery: the recovery screen started from the login screen."""

import gettext
import os
import sys
from ctypes import CDLL
from pathlib import Path

if sys.argv[1:] == ["--desktop"]:
    # For the session script: the desktop to repair, how sure that is, and its
    # session's name for the next login. Before GTK, which needs a display.
    from big_recovery.desktop import last_desktop, session

    target = last_desktop()
    print(
        target.desktop.name,
        "certain" if target.certain else "guess",
        (session(target.desktop) or "/").split("/")[1],
    )
    sys.exit(0)

import gi

# GTK_THEME, which Big WindowMaker's Wayland session sets, replaces libadwaita's
# whole stylesheet as GTK loads. Programs opened from here still get it.
if theme := os.environ.pop("GTK_THEME", None):
    os.environ["BIG_RECOVERY_GTK_THEME"] = theme
# gtk4-layer-shell has to be loaded before GTK opens the Wayland display.
CDLL("libgtk4-layer-shell.so.0")
gi.require_version("Gtk4LayerShell", "1.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
gi.require_version("GioUnix", "2.0")
from gi.repository import Adw

gettext.textdomain("big-recovery")

from big_recovery import style
from big_recovery.desktop import in_recovery_session
from big_recovery.window import RecoveryWindow


def main() -> int:
    app = Adw.Application(application_id="br.com.biglinux.Recovery")

    def activate(application: Adw.Application) -> None:
        window = next(
            (w for w in application.get_windows() if isinstance(w, RecoveryWindow)),
            None,
        ) or RecoveryWindow(application)
        # Fullscreen would cover the panel; without one the window fills the
        # screen. Inside a desktop it is a window among the others.
        if window.panel is not None:
            window.maximize()
        elif in_recovery_session():
            window.fullscreen()
        window.present()

    app.connect(
        "startup",
        lambda _app: style.install(Path(style.__file__).with_name("style.css")),
    )
    app.connect("activate", activate)
    return app.run([sys.argv[0]])


sys.exit(main())
