"""The Window Maker look shared by System Recovery, Free Up Space and Restore
Points: gray relief drawn by CSS over libadwaita's widgets."""

from __future__ import annotations

from pathlib import Path

from gi.repository import Adw, Gdk, Gtk

SHARED = Path(__file__).with_name("openstep.css")


def install(*own: Path) -> None:
    """Load the shared sheet, then the program's own, above the person's
    gtk.css: one that broke the desktop must not reach the repair."""
    manager = Adw.StyleManager.get_default()
    for sheet in (SHARED, *own):
        provider = Gtk.CssProvider()

        def follow(*_args, provider: Gtk.CssProvider = provider) -> None:
            provider.props.prefers_color_scheme = (
                Gtk.InterfaceColorScheme.DARK
                if manager.get_dark()
                else Gtk.InterfaceColorScheme.LIGHT
            )
            provider.props.prefers_contrast = (
                Gtk.InterfaceContrast.MORE
                if manager.get_high_contrast()
                else Gtk.InterfaceContrast.NO_PREFERENCE
            )

        follow()
        manager.connect("notify::dark", follow)
        manager.connect("notify::high-contrast", follow)
        provider.load_from_path(str(sheet))
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1
        )
