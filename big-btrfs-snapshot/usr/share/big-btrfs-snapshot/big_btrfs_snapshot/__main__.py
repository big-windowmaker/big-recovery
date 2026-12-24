"""The restore points window, over big-btrfs-snapshot."""

import gettext
import os
import sys

import gi

# GTK_THEME replaces libadwaita's whole stylesheet as GTK loads.
os.environ.pop("GTK_THEME", None)

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw

gettext.textdomain("big-btrfs-snapshot")

from big_btrfs_snapshot.window import SnapshotsWindow


def main() -> int:
    app = Adw.Application(application_id="br.com.biglinux.BtrfsSnapshot")

    def activate(application: Adw.Application) -> None:
        window = application.get_active_window() or SnapshotsWindow(application)
        window.present()

    app.connect("activate", activate)
    return app.run(sys.argv)


sys.exit(main())
