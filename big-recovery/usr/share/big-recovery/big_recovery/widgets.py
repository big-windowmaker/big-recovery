"""The pieces the recovery screen is made of."""

from __future__ import annotations

import gettext
from collections.abc import Callable
from pathlib import Path

from gi.repository import Adw, Gtk, Pango

_ = gettext.gettext

ART = Path(__file__).parent.parent / "art"
QR_BYTES = 600


def label(text: str, *classes: str, wrap: bool = True, **props) -> Gtk.Label:
    return Gtk.Label(
        label=text, xalign=0, wrap=wrap, css_classes=list(classes), **props
    )


def named_button(text: str, name: str, *classes: str) -> Gtk.Button:
    """A button showing a short text whose accessible name says what it acts
    on. GTK names a button after its label property even over an accessible
    label, so the text goes in a child label."""
    button = Gtk.Button(
        child=Gtk.Label(label=text), css_classes=list(classes), valign=Gtk.Align.CENTER
    )
    button.update_property([Gtk.AccessibleProperty.LABEL], [name])
    return button


def describe(button: Gtk.Widget, name: str, text: str) -> None:
    button.set_tooltip_text(text)
    button.update_property(
        [Gtk.AccessibleProperty.LABEL, Gtk.AccessibleProperty.DESCRIPTION],
        [name, text],
    )


def symptom(art: str, title: str, text: str, run: Callable[[], None]) -> Gtk.Button:
    """A symptom the person recognizes, with its picture."""
    image = Gtk.Image.new_from_file(str(ART / f"{art}.svg"))
    image.set_pixel_size(56)
    image.props.accessible_role = Gtk.AccessibleRole.PRESENTATION
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    box.append(image)
    box.append(
        Gtk.Label(
            label=title, wrap=True, justify=Gtk.Justification.CENTER, max_width_chars=14
        )
    )
    button = Gtk.Button(child=box, css_classes=["symptom"])
    describe(button, title, text)
    button.connect("clicked", lambda *_args: run())
    return button


def module(
    icon: Gtk.Image, name: Gtk.Label, title: str, text: str, run: Callable[[], None]
) -> Gtk.Button:
    """A square Dock tile with its name inside."""
    icon.set_pixel_size(28)
    icon.props.accessible_role = Gtk.AccessibleRole.PRESENTATION
    name.set_css_classes(["module-name"])
    name.set_wrap(True)
    name.set_wrap_mode(Pango.WrapMode.WORD)
    name.set_justify(Gtk.Justification.CENTER)
    name.set_lines(2)
    name.set_ellipsize(Pango.EllipsizeMode.END)
    name.set_max_width_chars(11)
    box = Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER
    )
    box.append(icon)
    box.append(name)
    button = Gtk.Button(child=box, css_classes=["module"])
    describe(button, title, text)
    button.connect("clicked", lambda *_args: run())
    return button


def page(title: str, *children: Gtk.Widget) -> Adw.NavigationPage:
    column = Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL,
        spacing=12,
        margin_top=16,
        margin_bottom=16,
        margin_start=16,
        margin_end=16,
    )
    heading = label(title, "page-title")
    heading.props.accessible_role = Gtk.AccessibleRole.HEADING
    column.append(heading)
    for child in children:
        column.append(child)
    return Adw.NavigationPage(title=title, child=scroller(column))


def scroller(child: Gtk.Widget) -> Gtk.ScrolledWindow:
    return Gtk.ScrolledWindow(
        hscrollbar_policy=Gtk.PolicyType.NEVER,
        vexpand=True,
        overlay_scrolling=False,
        child=Adw.Clamp(maximum_size=960, tightening_threshold=960, child=child),
    )


def choice(
    title: str,
    consequence: str,
    button_label: str | None = None,
    on_click: Callable[[], None] | None = None,
    primary: bool = False,
) -> Gtk.Box:
    """One way to fix: what it is, what it does to the computer, and its
    button; without one, the panel only informs."""
    box = Gtk.Box(spacing=16, css_classes=["choice", "raised"])
    if primary:
        box.add_css_class("first")
    text = Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL,
        spacing=4,
        hexpand=True,
        valign=Gtk.Align.CENTER,
    )
    text.append(label(title, "choice-title"))
    if consequence:
        text.append(label(consequence))
    box.append(text)
    if button_label is None or on_click is None:
        return box
    button = named_button(
        button_label, f"{button_label}: {title}", *(["primary"] if primary else [])
    )
    button.update_property([Gtk.AccessibleProperty.DESCRIPTION], [consequence])
    button.connect("clicked", lambda *_args: on_click())
    box.append(button)
    return box


def result_mark(good: bool) -> Gtk.Box:
    box = Gtk.Box(
        css_classes=["result-mark", "good" if good else "bad"], halign=Gtk.Align.START
    )
    box.append(
        Gtk.Image(
            icon_name="object-select-symbolic" if good else "dialog-warning-symbolic",
            pixel_size=20,
            hexpand=True,
            valign=Gtk.Align.CENTER,
            accessible_role=Gtk.AccessibleRole.PRESENTATION,
        )
    )
    return box


def details(text: Gtk.TextBuffer, expanded: bool = False) -> Gtk.Expander:
    view = Gtk.TextView(
        buffer=text,
        editable=False,
        monospace=True,
        wrap_mode=Gtk.WrapMode.WORD_CHAR,
        css_classes=["log"],
    )
    return Gtk.Expander(
        label=_("Show details"),
        expanded=expanded,
        child=Gtk.ScrolledWindow(child=view, min_content_height=200),
    )


def qr_code(text: str) -> Gtk.Widget | None:
    """The text as a QR code for a phone camera, drawn from its module matrix;
    None without python-qrcode, and the text beside it still serves."""
    try:
        import qrcode
    except ImportError:
        return None
    code = qrcode.QRCode(border=4, error_correction=qrcode.constants.ERROR_CORRECT_L)
    code.add_data(text.encode("utf-8")[:QR_BYTES])
    code.make(fit=True)
    matrix = code.get_matrix()
    module_size = 4

    def draw(_area: Gtk.DrawingArea, cr, _width: int, _height: int) -> None:
        cr.set_source_rgb(1, 1, 1)
        cr.paint()
        cr.set_source_rgb(0, 0, 0)
        for y, row in enumerate(matrix):
            for x, dark in enumerate(row):
                if dark:
                    cr.rectangle(
                        x * module_size, y * module_size, module_size, module_size
                    )
        cr.fill()

    side = len(matrix) * module_size
    area = Gtk.DrawingArea(
        content_width=side,
        content_height=side,
        halign=Gtk.Align.START,
        valign=Gtk.Align.START,
        accessible_role=Gtk.AccessibleRole.IMG,
    )
    area.set_draw_func(draw)
    area.update_property(
        [Gtk.AccessibleProperty.LABEL],
        [_("Square code with the address, for a phone camera")],
    )
    return area


class CheckRow(Gtk.Box):
    """One check of the computer: its mark, name, result and, when it is not
    the first thing to fix, its action."""

    def __init__(self, name: str) -> None:
        super().__init__(spacing=10, css_classes=["check"])
        # Not wider than its mark, which expands to its middle.
        self.mark = Gtk.Box(
            css_classes=["check-mark"], valign=Gtk.Align.CENTER, hexpand=False
        )
        self.result = label("", hexpand=True)
        self.action = Gtk.Box()
        self.append(self.mark)
        self.append(label(name, "check-name", wrap=False, width_chars=14))
        self.append(self.result)
        self.append(self.action)

    def fill(
        self, state: str, mark: str | int, text: str, action: Gtk.Widget | None = None
    ) -> None:
        """mark is an icon's name, or a problem's number in the order to fix."""
        self.set_css_classes(["check", state])
        if isinstance(mark, int):
            shown = Gtk.Label(label=str(mark), hexpand=True)
        else:
            shown = Gtk.Image(
                icon_name=mark,
                hexpand=True,
                accessible_role=Gtk.AccessibleRole.PRESENTATION,
            )
        set_only_child(self.mark, shown)
        self.result.set_label(text)
        set_only_child(self.action, action)


def set_only_child(box: Gtk.Box, child: Gtk.Widget | None) -> None:
    while old := box.get_first_child():
        box.remove(old)
    if child:
        box.append(child)
