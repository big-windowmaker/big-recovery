"""The recovery screen: what was found, in order, and one page per fix."""

from __future__ import annotations

import gettext
import os
import shutil
import signal
import subprocess
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango
from gi.repository import Gtk4LayerShell as LayerShell

from big_recovery import actions, backups, checks, desktop, tools, wifi_agent, windows
from big_recovery.widgets import (
    CheckRow,
    choice,
    describe,
    details,
    label,
    module,
    named_button,
    page,
    qr_code,
    result_mark,
    scroller,
    set_only_child,
    symptom,
)

_ = gettext.gettext
ngettext = gettext.ngettext

APP_ID = "br.com.biglinux.Recovery"
# The checks in the order their fixes come: an update needs room and a
# connection; the video driver comes last.
FIX_ORDER = ("disk", "network", "update", "video")
# A second click while a program opens is the same click, not a second copy.
OPENING_SECONDS = 4
Step = Callable[[Callable[[bool | None], None], Callable[[str], None]], None]


def headline(findings: list[checks.Finding], unknown: int, live: bool) -> str:
    """What to do next, named by what it lets the person do after."""
    kinds = {finding.kind: finding.detail for finding in findings}
    update = kinds.get("update")
    if update and update["running"]:
        return _("Another program is changing the system. Wait for it to finish.")
    if "disk" in kinds:
        if update:
            return _("Free up space to finish the update")
        return _("Free up space: the disk is almost full")
    if update:
        if "network" in kinds:
            return _("Connect to the internet to finish the update")
        return _("Finish the update that stopped halfway")
    if "network" in kinds:
        return _("This computer is not connected to the internet")
    if "video" in kinds:
        return _("The video card is not being used")
    if unknown:
        return _("Some checks could not be made")
    if live:
        return _("Started from the install media: the installed system was not checked")
    return _("The check found no problems.")


def program_image(icon: Gio.Icon | None) -> Gtk.Image:
    """The icon of an open program, or the theme's generic one."""
    # The icon theme draws no XPM, which WPrefs' menu entry names by its path.
    if isinstance(icon, Gio.FileIcon):
        try:
            return Gtk.Image(paintable=Gdk.Texture.new_from_file(icon.get_file()))
        except GLib.Error:
            icon = None
    theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
    if icon is None or not theme.has_gicon(icon):
        icon = Gio.ThemedIcon.new("application-x-executable")
    return Gtk.Image(gicon=icon)


def stop_report(process: Gio.Subprocess) -> None:
    """End the report program and the programs it started: setsid gave them a
    process group of their own, and curl would go on sending without it."""
    pid = process.get_identifier()
    if pid is None:
        return
    try:
        os.killpg(int(pid), signal.SIGKILL)
    except ProcessLookupError:
        process.force_exit()  # before setsid ran


def reason(error: Exception) -> str:
    """The error's own words, without the domain and code GLib puts around them."""
    text = error.message if isinstance(error, GLib.Error) else str(error)
    return tools.printable(text)[:160]


def part_names() -> dict[str, str]:
    """What the person calls each of actions.DESKTOP_PARTS."""
    return {
        "dock": _("Dock, Clip, drawers and workspaces"),
        "menu": _("Desktop menu"),
        "preferences": _("Preferences and keyboard shortcuts"),
        "windows": _("Window rules and their icons"),
    }


@dataclass(eq=False)
class Click:
    """One click whose window has not appeared yet."""

    program: str
    active: set[int]  # the windows already in front


class RecoveryWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application) -> None:
        super().__init__(
            application=app,
            title=_("System Recovery"),
            width_request=360,
            height_request=360,
            default_width=1000,
            default_height=600,
        )
        self.target = desktop.current_target()
        self.workers = ThreadPoolExecutor(max_workers=4)
        self.busy = False
        self.leaving = False
        self.dialog: Adw.AlertDialog | None = None
        self.opening: dict[str, float] = {}
        self.notice_options: Callable[[], None] | None = None
        # The last program opened, while its window has not appeared.
        self.waited: Click | None = None
        # The open windows that came with a click, and the program clicked.
        self.came_from: dict[int, str] = {}
        self.nav = Adw.NavigationView(vexpand=True)
        self.notice = Adw.Banner()
        self.notice.connect("button-clicked", lambda *_args: self.notice_answered())
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        root.append(self.title_bar())
        root.append(self.notice)
        root.append(self.nav)
        self.dock_box = self.dock()
        # A panel of its own keeps maximized windows above it; Mutter offers
        # no such panels, and there the dock stays at the bottom of the window.
        self.panel = (
            self.panel_window(app)
            if desktop.in_recovery_session() and LayerShell.is_supported()
            else None
        )
        if self.panel is None:
            root.append(self.dock_box)
        self.set_content(root)
        self.kwin = windows.kwin_running()
        self.open_windows = None if self.kwin else self.watch_windows()
        self.connect("close-request", self.on_close_request)
        self.network_changed = False
        self.nav.connect("popped", lambda *_args: self.refresh_if_home())
        self.nav.connect("notify::visible-page", self.page_shown)
        self.refresh()
        self.system_bus: Gio.DBusConnection | None = None
        Gio.bus_get(Gio.BusType.SYSTEM, None, self.system_bus_ready)

    def in_background(
        self, work: Callable, done: Callable[[object, Exception | None], None]
    ) -> None:
        """Run work off the main loop; done gets its result or its error, always."""

        def hand_over(future: Future) -> None:
            error = future.exception()
            result = None if error else future.result()
            GLib.idle_add(lambda: done(result, error))

        self.workers.submit(work).add_done_callback(hand_over)

    def system_bus_ready(self, _source: object, result: Gio.AsyncResult) -> None:
        try:
            # GIO keeps the shared connection only while someone holds it;
            # losing it would drop the subscription.
            self.system_bus = Gio.bus_get_finish(result)
        except GLib.Error as error:
            self.say(
                _("The system services do not answer: %s") % error.message, lasting=True
            )
            return
        # The home page and the dock show the connection, so they follow
        # NetworkManager: the person may connect from the network window.
        self.system_bus.signal_subscribe(
            "org.freedesktop.NetworkManager",
            "org.freedesktop.NetworkManager",
            "StateChanged",
            "/org/freedesktop/NetworkManager",
            None,
            Gio.DBusSignalFlags.NONE,
            self.on_network_state,
        )
        self.wifi_agent_watch = wifi_agent.register(self.system_bus, self)

    # Frame -----------------------------------------------------------------

    def title_bar(self) -> Gtk.Widget:
        self.back = Gtk.Button(
            child=Adw.ButtonContent(icon_name="go-previous-symbolic", label=_("Back")),
            visible=False,
        )
        self.back.connect("clicked", lambda *_args: self.nav.pop())
        self.target_label = Gtk.Label(css_classes=["target"])
        self.target_button = Gtk.MenuButton(
            child=self.target_label, valign=Gtk.Align.CENTER
        )
        self.show_target()
        self.recheck = Gtk.Button(icon_name="view-refresh-symbolic")
        describe(
            self.recheck,
            _("Check again"),
            _("Looks for problems in the computer again."),
        )
        self.recheck.connect("clicked", lambda *_args: self.refresh())
        end = Gtk.Box(spacing=6)
        end.append(self.target_button)
        end.append(self.recheck)
        if not desktop.in_recovery_session():
            end.append(Gtk.WindowControls(side=Gtk.PackType.END))
        bar = Gtk.CenterBox(
            css_classes=["titlebar-graphite"],
            start_widget=self.back,
            center_widget=Gtk.Label(
                label=_("System Recovery"),
                css_classes=["title"],
                margin_start=8,
                margin_end=8,
                ellipsize=Pango.EllipsizeMode.END,
            ),
            end_widget=end,
            height_request=36,
        )
        return Gtk.WindowHandle(child=bar)

    def show_target(self) -> None:
        name = self.target.desktop.title
        if not self.target.certain:
            name = _("%s (not confirmed)") % name
        self.target_label.set_label(name)
        describe(
            self.target_button,
            _("Desktop to repair: %s") % name,
            _("The desktop these repairs are for. Click to choose another."),
        )
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        popover = Gtk.Popover(child=box)
        box.append(label(_("Desktop to repair"), "heading"))
        first = None
        for option in desktop.installed_desktops() or [self.target.desktop]:
            radio = Gtk.CheckButton(
                label=option.title, active=option == self.target.desktop, group=first
            )
            first = first or radio
            radio.connect("toggled", self.target_chosen, option, popover)
            box.append(radio)
        self.target_button.set_popover(popover)

    def target_chosen(
        self, radio: Gtk.CheckButton, option: desktop.Desktop, popover: Gtk.Popover
    ) -> None:
        if radio.get_active():
            popover.popdown()
            self.target = desktop.Target(option, True)
            self.show_target()
            self.refresh()

    def with_target(self, run: Callable[[], None]) -> None:
        """Before a change to a desktop's settings: when no record says which
        desktop it was, the person does."""
        options = desktop.installed_desktops()
        if self.target.certain or not options:
            run()
            return
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        radios = []
        for option in options:
            radio = Gtk.CheckButton(
                label=option.title, group=radios[0] if radios else None
            )
            radios.append(radio)
            box.append(radio)
        dialog = Adw.AlertDialog(
            heading=_("Which desktop is having the problem?"),
            body=_("No record of the last login was found on this computer."),
            extra_child=box,
        )
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("go", _("Continue"))
        dialog.set_response_enabled("go", False)
        dialog.set_close_response("cancel")
        for radio in radios:
            radio.connect(
                "toggled", lambda *_args: dialog.set_response_enabled("go", True)
            )

        def answered(response: str) -> None:
            if response != "go":
                return
            chosen = next(i for i, radio in enumerate(radios) if radio.get_active())
            self.target = desktop.Target(options[chosen], True)
            self.show_target()
            run()

        self.ask(dialog, answered)

    def page_shown(self, *_args) -> None:
        shown = self.nav.get_visible_page()
        previous = shown and self.nav.get_previous_page(shown)
        self.back.set_visible(bool(previous) and shown.get_can_pop())

    def say(
        self,
        text: str,
        lasting: bool = False,
        options: Callable[[], None] | None = None,
    ) -> None:
        """A message that stays until closed, or until what it waits for ends.
        options: what its button shows, instead of closing it."""
        self.notice.set_title(GLib.markup_escape_text(text))
        button = _("See options") if options else _("Close")
        self.notice.set_button_label(button if lasting or options else None)
        self.notice_options = options
        self.notice.set_revealed(True)
        self.announce(text, Gtk.AccessibleAnnouncementPriority.MEDIUM)

    def notice_answered(self) -> None:
        self.notice.set_revealed(False)
        if self.notice_options:
            self.notice_options()

    def ask(self, dialog: Adw.AlertDialog, answered: Callable[[str], None]) -> None:
        """Show one question at a time: a repeated click asks nothing new."""
        if self.dialog is not None:
            return
        self.dialog = dialog

        def response(_dialog: Adw.AlertDialog, chosen: str) -> None:
            self.dialog = None
            answered(chosen)

        dialog.connect("response", response)
        dialog.present(self)

    # Home ------------------------------------------------------------------

    def refresh(self) -> None:
        """Run the checks again and show the home page with what they found."""
        if self.busy:
            return
        self.home = self.home_page()
        self.nav.replace([self.home])
        self.run_checks()

    def on_network_state(self, *_args) -> None:
        self.network_changed = True
        self.refresh_if_home()
        self.in_background(checks.connection_type, self.show_connection)

    def refresh_if_home(self) -> None:
        if (
            self.network_changed
            and not self.busy
            and self.nav.get_visible_page() is self.home
        ):
            self.network_changed = False
            self.run_checks()

    def home_page(self) -> Adw.NavigationPage:
        """The diagnosis as rows that fill in as each check finishes, the four
        symptoms, and the tools; everything usable at once."""
        column = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10,
            margin_top=12,
            margin_bottom=12,
            margin_start=16,
            margin_end=16,
            valign=Gtk.Align.CENTER,
        )
        column.append(self.diagnosis())
        column.append(label(_("What is happening?"), "heading"))
        symptoms = Gtk.FlowBox(
            selection_mode=Gtk.SelectionMode.NONE,
            homogeneous=True,
            min_children_per_line=2,
            max_children_per_line=4,
            column_spacing=8,
            row_spacing=8,
        )
        for art, title, text, run in (
            (
                "screen",
                _("Screen problem"),
                _("Black, too big or too small, rotated or zoomed in."),
                lambda: self.nav.push(self.screen_page()),
            ),
            (
                "desktop",
                _("Desktop problem"),
                _("It freezes, or the panel and the icons are gone or out of place."),
                lambda: self.with_target(lambda: self.nav.push(self.desktop_page())),
            ),
            (
                "restore",
                _("Go back to an earlier day"),
                _("Undoes changes made to the system after that day."),
                lambda: self.nav.push(self.restore_page()),
            ),
            (
                "help",
                _("Ask for help"),
                _("Forum and Telegram, from your phone."),
                lambda: self.nav.push(self.help_page()),
            ),
        ):
            symptoms.append(symptom(art, title, text, run))
        column.append(symptoms)
        column.append(label(_("Tools"), "heading"))
        column.append(self.tool_modules())
        for box in (symptoms, column.get_last_child()):
            child = box.get_first_child()
            while child:
                # The button inside is what takes the keyboard.
                child.set_focusable(False)
                child = child.get_next_sibling()
        return Adw.NavigationPage(
            title=_("System Recovery"), child=scroller(column), tag="home"
        )

    def diagnosis(self) -> Gtk.Box:
        box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=4,
            css_classes=["sunken", "diagnosis"],
        )
        top = Gtk.Box(spacing=12, margin_bottom=6)
        self.headline = label(_("Checking the computer…"), "headline", hexpand=True)
        self.headline.props.accessible_role = Gtk.AccessibleRole.HEADING
        self.next_action = Gtk.Box(valign=Gtk.Align.CENTER)
        top.append(self.headline)
        top.append(self.next_action)
        box.append(top)
        self.check_rows = {
            "disk": CheckRow(_("Disk space")),
            "network": CheckRow(_("Internet")),
            "update": CheckRow(_("Update")),
            "video": CheckRow(_("Video card")),
        }
        for row in self.check_rows.values():
            box.append(row)
        return box

    def run_checks(self) -> None:
        """Each check in the background; the rows fill in as they finish and
        the findings stay in fix order. Results of an earlier round, or of a
        home page since rebuilt, are dropped."""
        work = {
            "disk": lambda: (checks.disk(), shutil.disk_usage("/")),
            "update": lambda: (checks.update(), None),
            "network": lambda: (checks.network(), checks.connection_type()),
            "video": lambda: (checks.video(), checks.video_driver()),
        }
        self.findings: list[checks.Finding] = []
        self.unknown: dict[str, Exception] = {}
        self.pending = set(work)
        self.round = current = object()
        self.headline.set_label(_("Checking the computer…"))
        for kind, measure in work.items():
            self.check_rows[kind].fill(
                "waiting", "content-loading-symbolic", _("Checking…")
            )
            self.in_background(
                measure,
                lambda result, error, k=kind: self.check_done(
                    current, k, result, error
                ),
            )

    def check_done(
        self, current: object, kind: str, result: tuple | None, error: Exception | None
    ) -> None:
        if current is not self.round:
            return
        self.pending.discard(kind)
        if error is not None:
            self.unknown[kind] = error
            self.check_rows[kind].fill(
                "unknown",
                "dialog-question-symbolic",
                _("Could not check: %s") % reason(error),
            )
        else:
            finding, fact = result
            if finding is None:
                skipped = kind in ("disk", "update") and checks.live()
                self.check_rows[kind].fill(
                    "unknown" if skipped else "good",
                    "dialog-question-symbolic" if skipped else "object-select-symbolic",
                    self.check_fact(kind, fact),
                )
            else:
                self.findings.append(finding)
                self.findings.sort(key=lambda f: FIX_ORDER.index(f.kind))
        if kind == "network":
            self.show_connection(result and result[1], error)
        # Problem numbers and what waits for what change with each finding.
        for number, finding in enumerate(self.findings, start=1):
            self.fill_problem(number, finding)
        if self.pending:
            return
        self.headline.set_label(
            headline(self.findings, len(self.unknown), checks.live())
        )
        if self.findings:
            _text, action_text, run = self.check_problem(self.findings[0])
            action = named_button(action_text, action_text, "primary")
            action.connect("clicked", lambda *_args: run())
        elif self.unknown:
            action = named_button(_("Check again"), _("Check again"))
            action.connect("clicked", lambda *_args: self.refresh())
        else:
            action = None
        set_only_child(self.next_action, action)
        self.announce(
            self.headline.get_label(), Gtk.AccessibleAnnouncementPriority.MEDIUM
        )

    def fill_problem(self, number: int, finding: checks.Finding) -> None:
        text, action_text, run = self.check_problem(finding)
        if finding.kind == "update" and not finding.detail["running"]:
            if self.has("disk"):
                text += "\n" + _("Free space before continuing.")
            elif self.has("network"):
                text += "\n" + _("Connect to the internet first.")
        action = None
        # The first one's action is the button beside the headline.
        if number > 1:
            action = named_button(action_text, f"{action_text}: {text}")
            action.connect("clicked", lambda *_args: run())
        self.check_rows[finding.kind].fill("found", number, text, action)

    def check_fact(self, kind: str, fact) -> str:
        if kind in ("disk", "update") and checks.live():
            return _("Not checked: started from the install media")
        if kind == "disk":
            return _("%(free)s free of %(total)s") % {
                "free": GLib.format_size(fact.free),
                "total": GLib.format_size(fact.total),
            }
        if kind == "update":
            return _("The last one finished")
        if kind == "network":
            return {
                "802-3-ethernet": _("Connected by cable"),
                "802-11-wireless": _("Connected to Wi-Fi"),
            }.get(fact, _("Connected"))
        if kind == "video" and checks.video_off_by_choice():
            return _("Without its driver in this start, as chosen")
        if kind == "video" and fact:
            return _("Driver in use: %s") % fact
        return _("No problem seen")

    def check_problem(
        self, finding: checks.Finding
    ) -> tuple[str, str, Callable[[], None]]:
        detail = finding.detail
        if finding.kind == "disk":
            return (
                _("Only %(free)s free of %(total)s")
                % {
                    "free": GLib.format_size(detail["free"]),
                    "total": GLib.format_size(detail["total"]),
                },
                _("Free space"),
                lambda: self.open_tool("space"),
            )
        if finding.kind == "network":
            return _("No connection"), _("Connect"), lambda: self.open_tool("network")
        if finding.kind == "update":
            if detail["running"]:
                return (
                    _("Another program is installing or updating."),
                    _("Check again"),
                    self.refresh,
                )
            started = detail["started"]
            text = (
                _("Stopped halfway on %s") % started.to_local().format("%x %H:%M")
                if detail["interrupted"] and started
                else _("Stopped halfway")
            )
            return (
                text,
                _("Continue the update"),
                lambda: self.nav.push(self.update_page()),
            )
        if detail["safe_video"]:
            text = _("Drawn without the video card driver (safe mode)")
        else:
            text = _("The video card driver did not start")
        return text, _("See options"), lambda: self.nav.push(self.video_page())

    def has(self, kind: str) -> bool:
        return any(finding.kind == kind for finding in self.findings)

    def tool_modules(self) -> Gtk.FlowBox:
        box = Gtk.FlowBox(
            selection_mode=Gtk.SelectionMode.NONE,
            homogeneous=True,
            min_children_per_line=3,
            max_children_per_line=8,
            column_spacing=4,
            row_spacing=4,
        )
        settings = tools.tool("settings", self.target.desktop).title
        for icon, title, text, key in (
            (
                "folder-symbolic",
                _("My files"),
                _("Copy, view or delete files."),
                "files",
            ),
            (
                "drive-harddisk-symbolic",
                _("Free up space"),
                _("See what takes the disk."),
                "space",
            ),
            (
                "system-software-install-symbolic",
                _("Programs"),
                _("Install or remove programs."),
                "programs",
            ),
            (
                "video-display-symbolic",
                _("Drivers"),
                _("Video, Wi-Fi and printer."),
                "drivers",
            ),
            (
                "computer-symbolic",
                _("Computer information"),
                _("To show whoever is helping."),
                "information",
            ),
            (
                "preferences-system-symbolic",
                settings,
                _("All the settings."),
                "settings",
            ),
            (
                "utilities-terminal-symbolic",
                _("Terminal"),
                _("For those who use commands."),
                "terminal",
            ),
            (
                "preferences-desktop-accessibility-symbolic",
                _("Screen reader"),
                _("Turns the screen reader on or off."),
                "screen-reader",
            ),
        ):
            run = (
                self.toggle_screen_reader
                if key == "screen-reader"
                else lambda k=key: self.open_tool(k)
            )
            box.append(
                module(
                    Gtk.Image(icon_name=icon), Gtk.Label(label=title), title, text, run
                )
            )
        return box

    # Dock ------------------------------------------------------------------

    def dock(self) -> Gtk.Box:
        dock = Gtk.Box(spacing=2, css_classes=["dock"])

        def add(
            icon: Gtk.Image, name: Gtk.Label, text: str, run: Callable[[], None]
        ) -> Gtk.Button:
            def clicked() -> None:
                # Its dialogs open on the window, which needs the keyboard back.
                self.leave_panel()
                run()

            button = module(icon, name, name.get_label(), text, clicked)
            dock.append(button)
            return button

        # BigLinux's logo; distributions built on it without that icon get a home.
        logo = Gtk.Image(
            gicon=Gio.ThemedIcon.new_from_names(["big-logo", "go-home-symbolic"])
        )
        add(
            logo,
            Gtk.Label(label=_("Recovery")),
            _("Goes back to the recovery screen."),
            self.go_home,
        )
        self.network_icon = Gtk.Image(icon_name="network-idle-symbolic")
        self.network_label = Gtk.Label(label=_("Network"))
        self.network_button = add(
            self.network_icon,
            self.network_label,
            _("Opens the network settings."),
            lambda: self.open_tool("network"),
        )
        # Programs opened from this screen, to bring them back to the front.
        self.running = Gtk.Box(spacing=2)
        self.running_buttons: dict[int, tuple[Gtk.Button, Gtk.Label]] = {}
        dock.append(
            Gtk.ScrolledWindow(
                child=self.running,
                hexpand=True,
                vscrollbar_policy=Gtk.PolicyType.NEVER,
            )
        )
        leave = (
            _("Back to login") if desktop.in_recovery_session() else _("Close Recovery")
        )
        for index, (icon, name, question, run) in enumerate(
            (
                (
                    "system-log-out-symbolic",
                    leave,
                    _("Go back to the login screen?"),
                    self.leave,
                ),
                (
                    "system-reboot-symbolic",
                    _("Restart"),
                    _("Restart the computer?"),
                    lambda: self.power("Reboot"),
                ),
                (
                    "system-shutdown-symbolic",
                    _("Shut down"),
                    _("Shut down the computer?"),
                    lambda: self.power("PowerOff"),
                ),
            )
        ):
            if index == 1:
                dock.append(
                    Gtk.Separator(
                        orientation=Gtk.Orientation.VERTICAL,
                        margin_start=6,
                        margin_end=6,
                    )
                )
            add(
                Gtk.Image(icon_name=icon),
                Gtk.Label(label=name),
                question,
                (lambda q=question, n=name, r=run: self.confirm(q, n, r))
                if index > 0
                else self.close,
            )
        return dock

    def watch_windows(self) -> windows.OpenWindows | None:
        if not desktop.in_recovery_session() or "WAYLAND_DISPLAY" not in os.environ:
            return None
        try:
            return windows.OpenWindows(self.windows_changed)
        except OSError:
            return None  # the dock stays without the open programs

    def windows_changed(self) -> None:
        others = {
            number: window
            for number, window in self.open_windows.windows.items()
            if window.app_id != APP_ID
        }
        if waited := self.waited:
            new = set(others) - set(self.running_buttons)
            self.came_from.update(dict.fromkeys(new, waited.program))
            # A program already open brings its window forward instead of a new
            # one.
            front = self.in_front()
            if new or front - waited.active:
                self.end_wait()
            waited.active &= front
        for number in set(self.running_buttons) - set(others):
            self.running.remove(self.running_buttons.pop(number)[0])
            self.came_from.pop(number, None)
        for number, window in others.items():
            if number in self.running_buttons:
                button, name = self.running_buttons[number]
                name.set_label(window.title or window.app_id)
                describe(button, window.title, window.title)
                continue
            # Thunar's window says "Thunar" and its entry is thunar.desktop.
            wanted = f"{window.app_id}.desktop".casefold()
            info = Gio.AppInfo.get_all()
            entry = next((i for i in info if i.get_id().casefold() == wanted), None)
            self.add_running(
                number,
                window.title or window.app_id,
                entry and entry.get_icon(),
                lambda n=number: self.open_windows.activate(n),
            )

    def in_front(self) -> set[int]:
        return {
            number
            for number, window in self.open_windows.windows.items()
            if window.active and window.app_id != APP_ID
        }

    def end_wait(self) -> None:
        self.waited = None
        self.notice.set_revealed(False)

    def add_running(
        self, number: int, name: str, icon: Gio.Icon | None, run: Callable[[], None]
    ) -> None:
        image = program_image(icon)
        text = Gtk.Label(label=name)
        button = module(image, text, name, name, run)
        self.running_buttons[number] = button, text
        self.running.append(button)

    def program_started(self, pid: int, argv: desktop.Command) -> None:
        if not self.kwin:
            return
        info = tools.app_info(argv)

        def bring() -> None:
            LayerShell.set_keyboard_mode(self.panel, LayerShell.KeyboardMode.ON_DEMAND)
            windows.raise_kwin(pid)

        self.add_running(
            pid,
            info.get_name() if info else argv[0].rsplit("/", 1)[-1],
            info and info.get_icon(),
            bring,
        )

    def go_home(self) -> None:
        self.nav.pop_to_tag("home")

    def show_connection(self, kind: str | None, error: Exception | None) -> None:
        icon, text = {
            "802-3-ethernet": ("network-wired-symbolic", _("Internet by cable")),
            "802-11-wireless": ("network-wireless-symbolic", _("Wi-Fi")),
            "": ("network-offline-symbolic", _("No internet")),
        }.get(kind or "", ("network-transmit-receive-symbolic", _("Connected")))
        if error is not None:
            icon, text = "network-error-symbolic", _("Network")
        self.network_icon.set_from_icon_name(icon)
        self.network_label.set_label(text)
        self.network_button.update_property([Gtk.AccessibleProperty.LABEL], [text])

    def confirm(self, heading: str, action: str, run: Callable[[], None]) -> None:
        """Ask before leaving: programs opened here close with the session,
        and one of them may be changing the system (Pamac, a terminal)."""
        dialog = Adw.AlertDialog(
            heading=heading,
            body=_("The programs opened from this screen will be closed."),
        )
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("go", action)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")
        self.ask(dialog, lambda response: response == "go" and run())

    def power(self, method: str) -> None:
        def called(bus: Gio.DBusConnection, result: Gio.AsyncResult) -> None:
            try:
                bus.call_finish(result)
            except GLib.Error as error:
                self.say(
                    _("The computer refused: %s") % tools.printable(error.message),
                    lasting=True,
                )

        if self.system_bus is None:
            self.say(_("The system services do not answer."), lasting=True)
            return
        self.system_bus.call(
            "org.freedesktop.login1",
            "/org/freedesktop/login1",
            "org.freedesktop.login1.Manager",
            method,
            GLib.Variant("(b)", (True,)),
            None,
            Gio.DBusCallFlags.NONE,
            -1,
            None,
            called,
        )

    # Programs --------------------------------------------------------------

    def open_tool(self, key: str, skip: int = 0) -> None:
        """Open the first installed command after the skipped ones, and tell
        why when none works."""
        if time.monotonic() - self.opening.get(key, -OPENING_SECONDS) < OPENING_SECONDS:
            return
        tool = tools.tool(key, self.target.desktop)
        found = tools.resolve(tool.commands[skip:])
        if found is None:
            self.explain_missing(key, tool, lambda: self.open_tool(key))
            return
        used = tool.commands.index((*found[0], *found[1])) + 1

        def ended(pid: int, reason: str | None) -> None:
            self.opening.pop(key, None)
            if self.kwin and pid in self.running_buttons:
                self.running.remove(self.running_buttons.pop(pid)[0])
            if reason:
                self.explain_failure(key, tool, reason, used)
            elif self.open_windows is None and not self.notice.get_button_label():
                self.notice.set_revealed(False)
            elif waited and waited is self.waited:
                # It handed the click to its copy already open, which may have
                # left its window behind this one.
                for number, program in self.came_from.items():
                    if program == waited.program:
                        self.open_windows.activate(number)
                        self.end_wait()

        # Orca has no window.
        has_window = self.open_windows and key != "screen-reader"
        waited = Click(found[1][0], self.in_front()) if has_window else None
        try:
            tools.launch(found, self.program_started, ended)
        except GLib.Error as error:
            self.explain_failure(key, tool, error.message, used)
            return
        self.opening[key] = time.monotonic()
        self.say(_("Opening: %s…") % tool.title)
        self.waited = waited

        def late() -> bool:
            if waited and waited is self.waited:
                self.say(
                    _("No window appeared yet: %s") % tool.title,
                    options=lambda: self.explain_failure(
                        key,
                        tool,
                        _("It showed no window after %d seconds.")
                        % tools.START_SECONDS,
                        used,
                    ),
                )
            elif not self.waited and not self.notice.get_button_label():
                self.notice.set_revealed(False)
            return GLib.SOURCE_REMOVE

        GLib.timeout_add_seconds(tools.START_SECONDS, late)

    def explain_failure(
        self, key: str, tool: tools.Tool, reason: str, used: int
    ) -> None:
        self.waited = None
        self.notice.set_revealed(False)
        dialog = Adw.AlertDialog(heading=_("%s did not open") % tool.title, body=reason)
        dialog.add_response("close", _("Close"))
        dialog.add_response("again", _("Try again"))
        if tools.resolve(tool.commands[used:]):
            dialog.add_response("other", _("Open another program"))
            dialog.set_default_response("other")
        dialog.set_close_response("close")

        def answered(response: str) -> None:
            if response == "again":
                self.open_tool(key)
            elif response == "other":
                self.open_tool(key, used)
            elif response == "install":
                self.prepare_install(key, tool)

        def checked(present: bool | None, _error: Exception | None) -> None:
            # A desktop's own opener is there even when what it opens is not.
            if present is False:
                dialog.add_response("install", _("Install…"))
            self.ask(dialog, answered)

        self.in_background(
            lambda: not tool.package or tools.installed(tool.package), checked
        )

    def explain_missing(
        self, key: str, tool: tools.Tool, again: Callable[[], None]
    ) -> None:
        if tool.package:
            body = _(
                "The program for this is not installed. It can be installed now, "
                "from this computer's repositories."
            )
        else:
            body = _(
                "The program for this is not installed. It comes with the system: "
                "finish the update, or go back to an earlier day."
            )
        dialog = Adw.AlertDialog(heading=_("Not installed: %s") % tool.title, body=body)
        dialog.add_response("close", _("Close"))
        dialog.add_response("again", _("Check again"))
        if tool.package:
            dialog.add_response("install", _("Install…"))
            dialog.set_default_response("install")
        dialog.set_close_response("close")

        def answered(response: str) -> None:
            if response == "again":
                again()
            elif response == "install":
                self.prepare_install(key, tool)

        self.ask(dialog, answered)

    def prepare_install(self, key: str, tool: tools.Tool, failed: bool = False) -> None:
        """failed: the last try did not work. The package lists may name a
        version the repositories dropped, which only an update renews."""
        self.say(_("Checking what the installation needs…"))

        def answered(response: str) -> None:
            match response:
                case "again":
                    self.prepare_install(key, tool, failed)
                case "update":
                    self.finish_update()
                case "install":
                    self.run_steps(
                        _("Installing: %s") % tool.package,
                        [self.root_step(["install-package", tool.package])],
                        _("Installed. It is ready to open."),
                        lambda: self.prepare_install(key, tool, failed=True),
                        then=(_("Open"), lambda: self.open_tool(key)),
                    )

        def planned(plan: tools.InstallPlan | None, error: Exception | None) -> None:
            self.notice.set_revealed(False)
            if error is not None:
                dialog = Adw.AlertDialog(
                    heading=_("It cannot be installed now"),
                    body=str(error)
                    if isinstance(error, tools.InstallBlocked)
                    else reason(error),
                )
                dialog.add_response("close", _("Close"))
                dialog.add_response("again", _("Check again"))
                if isinstance(error, tools.UpdateFirst):
                    dialog.add_response("update", _("Update the system"))
                dialog.set_close_response("close")
                self.ask(dialog, answered)
                return
            count = len(plan.packages)
            dialog = Adw.AlertDialog(
                heading=_("Install %s?") % tool.package,
                body=ngettext(
                    "%(count)d package from %(source)s, %(size)s to download. "
                    "Nothing is removed.",
                    "%(count)d packages from %(source)s, %(size)s to download. "
                    "Nothing is removed.",
                    count,
                )
                % {
                    "count": count,
                    "source": ", ".join(plan.repositories),
                    "size": GLib.format_size(plan.size),
                },
                extra_child=label(", ".join(plan.packages[:40])),
            )
            dialog.add_response("cancel", _("Cancel"))
            if failed:
                dialog.add_response("update", _("Update the system"))
            dialog.add_response("install", _("Install"))
            dialog.set_default_response("cancel")
            dialog.set_close_response("cancel")
            self.ask(dialog, answered)

        self.in_background(lambda: tools.install_plan(tool.package), planned)

    def toggle_screen_reader(self) -> None:
        source = Gio.SettingsSchemaSource.get_default()
        schema = "org.gnome.desktop.a11y.applications"
        # Gio.Settings ends the program over a schema that is not installed.
        settings = (
            Gio.Settings.new(schema) if source and source.lookup(schema, True) else None
        )

        def start() -> None:
            self.open_tool("screen-reader")
            if settings and shutil.which("orca"):
                settings.set_boolean("screen-reader-enabled", True)

        if not (settings and settings.get_boolean("screen-reader-enabled")):
            start()
            return
        settings.set_boolean("screen-reader-enabled", False)

        def stopped(bus: Gio.DBusConnection, result: Gio.AsyncResult) -> None:
            try:
                bus.call_finish(result)
            except GLib.Error as error:
                # The key was on without Orca running: the person hears nothing,
                # so the click asks for it to speak.
                if error.matches(
                    Gio.DBusError.quark(), Gio.DBusError.SERVICE_UNKNOWN
                ) or error.matches(
                    Gio.DBusError.quark(), Gio.DBusError.NAME_HAS_NO_OWNER
                ):
                    start()
                    return
                self.say(
                    _("The screen reader did not stop: %s") % error.message,
                    lasting=True,
                )

        # Nothing watches the key outside GNOME Shell, so Orca is asked to quit.
        self.get_application().get_dbus_connection().call(
            "org.gnome.Orca1.Service",
            "/org/gnome/Orca1/Service",
            "org.gnome.Orca1.Service",
            "Quit",
            None,
            None,
            Gio.DBusCallFlags.NO_AUTO_START,
            -1,
            None,
            stopped,
        )

    # Progress and result ---------------------------------------------------

    def run_steps(
        self,
        title: str,
        steps: list[Step],
        success: str,
        again: Callable[[], None],
        then: tuple[str, Callable[[], None]] | None = None,
    ) -> None:
        """Run the steps one after the other on a page that cannot be left,
        with the dock and the window's closing held, then show the result, with
        again as the way to try once more. A step reports True, False when it
        failed, or None when the person cancelled the password dialog."""
        if self.busy:
            return
        self.set_busy(True)
        bar = Gtk.ProgressBar()
        current = label(_("Starting…"), ellipsize=Pango.EllipsizeMode.END, wrap=False)
        log = Gtk.TextBuffer()
        progress = page(
            title,
            bar,
            current,
            label(_("Do not turn off the computer."), "choice-title"),
            details(log),
        )
        progress.set_can_pop(False)
        self.nav.push(progress)
        packages = actions.PackageProgress()
        pulse = GLib.timeout_add(500, lambda: bar.pulse() or GLib.SOURCE_CONTINUE)

        def add(line: str) -> None:
            nonlocal pulse
            line = tools.printable(line)
            log.insert(log.get_end_iter(), line + "\n")
            current.set_label(line)
            fraction = packages.feed(line)
            if fraction is not None:
                if pulse:
                    GLib.source_remove(pulse)
                    pulse = 0
                bar.set_fraction(fraction)

        def run(index: int, ok: bool | None) -> None:
            if ok and index < len(steps):
                steps[index](lambda result: run(index + 1, result), add)
                return
            if pulse:
                GLib.source_remove(pulse)
            self.set_busy(False)
            if ok is None:
                progress.set_can_pop(True)
                self.nav.pop()
                self.say(_("Cancelled. Nothing was changed."), lasting=True)
                return
            if ok:
                self.show_result(success, then)
            else:
                self.show_failure(log, again)

        run(0, True)

    def set_busy(self, busy: bool) -> None:
        self.busy = busy
        for widget in (self.dock_box, self.recheck, self.target_button):
            widget.set_sensitive(not busy)

    def show_result(
        self, text: str, then: tuple[str, Callable[[], None]] | None = None
    ) -> None:
        action, run = then or (_("Back to start"), self.go_home)
        self.end_with(
            page(
                _("Done"),
                result_mark(True),
                choice(text, "", action, run, primary=True),
            )
        )

    def show_failure(self, log: Gtk.TextBuffer, again: Callable[[], None]) -> None:
        self.end_with(
            page(
                _("It did not work"),
                result_mark(False),
                choice(
                    _("What the system answered"),
                    tools.error_line(log.props.text),
                    _("Try again"),
                    again,
                    primary=True,
                ),
                choice(
                    _("Show this screen to someone who can help"),
                    _("The details below say what was tried."),
                    _("Ask for help"),
                    lambda: self.nav.push(self.help_page()),
                ),
                details(log, expanded=True),
            )
        )

    def end_with(self, result: Adw.NavigationPage) -> None:
        self.home = self.home_page()
        self.nav.replace([self.home, result])
        self.page_shown()
        self.run_checks()

    def root_step(self, args: list[str]) -> Step:
        def step(
            done: Callable[[bool | None], None], line: Callable[[str], None]
        ) -> None:
            def finished(status: int) -> None:
                if status == actions.PKEXEC_DISMISSED:
                    done(None)
                    return
                if status == actions.PKEXEC_NOT_AUTHORIZED:
                    line(
                        _(
                            "This needs the password of an administrator of this computer."
                        )
                    )
                done(status == 0)

            actions.run_root(args, line, finished)

        return step

    def restart_after(self) -> tuple[str, Callable[[], None]]:
        def restart() -> None:
            if self.running_buttons:
                self.confirm(
                    _("Restart now?"), _("Restart"), lambda: self.power("Reboot")
                )
            else:
                self.power("Reboot")

        return _("Restart now"), restart

    # Panel -----------------------------------------------------------------

    def panel_window(self, app: Adw.Application) -> Gtk.Window:
        """The dock as a panel along the bottom edge that windows leave free.
        F6 moves the keyboard to it and back, as on the desktop's own panel."""
        panel = Gtk.Window(application=app, title=_("Recovery panel"))
        panel.set_child(self.dock_box)
        LayerShell.init_for_window(panel)
        LayerShell.set_namespace(panel, "big-recovery-panel")
        LayerShell.set_layer(panel, LayerShell.Layer.TOP)
        for edge in (
            LayerShell.Edge.BOTTOM,
            LayerShell.Edge.LEFT,
            LayerShell.Edge.RIGHT,
        ):
            LayerShell.set_anchor(panel, edge, True)
        LayerShell.auto_exclusive_zone_enable(panel)
        LayerShell.set_keyboard_mode(panel, LayerShell.KeyboardMode.ON_DEMAND)
        for window, keys, run in (
            (self, "F6", self.focus_panel),
            (panel, "F6|Escape", self.leave_panel),
        ):
            controller = Gtk.ShortcutController(scope=Gtk.ShortcutScope.GLOBAL)
            controller.add_shortcut(
                Gtk.Shortcut(
                    trigger=Gtk.ShortcutTrigger.parse_string(keys),
                    action=Gtk.CallbackAction.new(run),
                )
            )
            window.add_controller(controller)
        panel.present()
        return panel

    def leave(self) -> None:
        self.leaving = True
        self.close()

    def on_close_request(self, *_args) -> bool:
        # Leaving now would end the session in the middle of a change.
        if self.busy:
            return True
        # Closing the window, a key press away, also ends the session.
        if desktop.in_recovery_session() and not self.leaving:
            self.confirm(
                _("Go back to the login screen?"), _("Back to login"), self.leave
            )
            return True
        # The application, and with it the session, ends with its last window.
        if self.panel is not None:
            self.panel.destroy()
        self.workers.shutdown(wait=False, cancel_futures=True)
        return False

    def focus_panel(self, *_args) -> bool:
        # Exclusive until the person leaves it. KWin and big-compositor read a
        # panel's keyboard mode when it maps, so the panel maps again.
        LayerShell.set_keyboard_mode(self.panel, LayerShell.KeyboardMode.EXCLUSIVE)
        self.panel.set_visible(False)
        self.panel.set_visible(True)
        self.dock_box.child_focus(Gtk.DirectionType.TAB_FORWARD)
        return True

    def leave_panel(self, *_args) -> bool:
        """Give the keyboard back to the window and bring the window up."""
        if self.panel is not None:
            # The token is asked for while the panel still holds the keyboard,
            # so the compositor hands the keyboard to the window.
            context = self.panel.get_display().get_app_launch_context()
            self.set_startup_id(context.get_startup_notify_id(None, []))
            LayerShell.set_keyboard_mode(self.panel, LayerShell.KeyboardMode.ON_DEMAND)
        self.present()
        if self.open_windows is not None:
            for number, window in self.open_windows.windows.items():
                if window.app_id == APP_ID:
                    self.open_windows.activate(number)
        return True

    # Pages -----------------------------------------------------------------

    def update_page(self) -> Adw.NavigationPage:
        return page(
            _("The update stopped halfway"),
            label(
                _(
                    "When an update stops in the middle, some programs are left half "
                    "replaced and the computer may not start the desktop."
                )
            ),
            choice(
                _("Finish the update"),
                _(
                    "Downloads and installs what is missing. Takes several minutes and needs "
                    "internet."
                ),
                _("Finish update"),
                self.finish_update,
                primary=True,
            ),
        )

    def finish_update(self) -> None:
        """Check again what the update needs: the home page's answer is as old
        as the page."""
        if self.busy or self.dialog:
            return
        self.say(_("Checking space and connection…"))

        def needs() -> tuple[str, str, str] | None:
            if checks.live():
                return (
                    _("This is the live system"),
                    _(
                        "It runs from the installation media and is not updated. "
                        "Start the installed system to finish its update."
                    ),
                    "",
                )
            if checks.package_manager_running():
                return (
                    _("Another program is changing the system"),
                    _("Wait for it to finish, then try again."),
                    "",
                )
            if checks.disk() is not None:
                return (
                    _("Free up space first"),
                    _("Without free space, the update cannot finish."),
                    "space",
                )
            if checks.network() is not None:
                return (
                    _("Connect to the internet first"),
                    _("Wi-Fi, a network cable or a phone over USB."),
                    "network",
                )
            return None

        def checked(missing: tuple | None, error: Exception | None) -> None:
            self.notice.set_revealed(False)
            if error is not None:
                missing = (
                    _("The computer could not be checked"),
                    tools.printable(str(error)),
                    "",
                )
            if missing is None:
                self.run_steps(
                    _("Finishing the update"),
                    [self.root_step(["finish-update"])],
                    _("The update is finished. Restart the computer to use it."),
                    self.finish_update,
                    then=self.restart_after(),
                )
                return
            heading, body, key = missing
            dialog = Adw.AlertDialog(heading=heading, body=body)
            dialog.add_response("close", _("Close"))
            dialog.set_close_response("close")
            if key:
                dialog.add_response(
                    "fix", _("Free space") if key == "space" else _("Connect")
                )
                dialog.set_default_response("fix")
            self.ask(dialog, lambda response: response == "fix" and self.open_tool(key))

        self.in_background(needs, checked)

    def video_page(self) -> Adw.NavigationPage:
        children = [
            label(
                _(
                    "When the screen goes black, the program that makes the video card "
                    "show the image may have failed. Try these in order."
                )
            ),
            choice(
                _("Install the video card program again"),
                _(
                    "Opens the Driver Manager, which installs the recommended driver. "
                    "Needs internet."
                ),
                _("Open"),
                lambda: self.open_tool("video-driver"),
                primary=True,
            ),
        ]
        live, grub = checks.live(), shutil.which("grub-reboot") is not None
        safe = _("Start once without the video card")
        if grub and not live:
            children.append(
                choice(
                    safe,
                    _(
                        "The image is slower, for this one start only. Restarts the computer."
                    )
                    + " "
                    + _("If the start menu has no such entry, one is added to %s.")
                    % "/boot/grub/custom.cfg",
                    _("Prepare"),
                    lambda: self.run_steps(
                        _("Preparing the next start"),
                        [self.root_step(["next-boot-safe-graphics"])],
                        _("The next start uses the screen without the video card."),
                        lambda: self.nav.push(self.video_page()),
                        then=self.restart_after(),
                    ),
                )
            )
        else:
            children.append(choice(safe, self.no_next_boot(live, grub)))
        earlier = _("Start with an earlier version of the system")
        others = [name for name, running in actions.kernels() if not running]
        if others and grub and not live:
            children.append(
                choice(
                    earlier,
                    _("Uses the system core from before the update, for one start."),
                    _("Choose"),
                    lambda: self.nav.push(self.kernel_page()),
                )
            )
        else:
            children.append(
                choice(
                    earlier,
                    self.no_next_boot(live, grub)
                    or _(
                        "Only one system core is installed. Going back to an earlier day "
                        "also brings the earlier core."
                    ),
                    _("Go back to an earlier day"),
                    lambda: self.nav.push(self.restore_page()),
                )
            )
        return page(_("Video card"), *children)

    @staticmethod
    def no_next_boot(live: bool, grub: bool) -> str:
        """Why the next start cannot be chosen from here; "" when it can."""
        if live:
            return _(
                "This is the live system: choose it in the menu of its next start."
            )
        if not grub:
            return _("This computer does not start through GRUB.")
        return ""

    def kernel_page(self) -> Adw.NavigationPage:
        children = []
        for name, running in actions.kernels():
            if running:
                children.append(
                    choice(_("System core %s") % name, _("The version in use now."))
                )
                continue
            children.append(
                choice(
                    _("System core %s") % name,
                    _("Used for the next start only. Restarts the computer."),
                    _("Use"),
                    lambda k=name: self.run_steps(
                        _("Preparing the next start"),
                        [self.root_step(["next-boot-kernel", k])],
                        _("The next start uses this version."),
                        lambda: self.nav.push(self.kernel_page()),
                        then=self.restart_after(),
                    ),
                )
            )
        return page(_("Earlier versions of the system"), *children)

    def change_settings(
        self, change: Callable[[], backups.Backup | bool | None], success: str
    ) -> None:
        try:
            backup = change()
        except (OSError, subprocess.SubprocessError) as error:
            log = Gtk.TextBuffer()
            log.set_text(str(error))
            self.show_failure(log, lambda: self.change_settings(change, success))
            return
        if backup is None:
            self.show_result(
                _("There was nothing to change: the settings are the original ones.")
            )
            return
        self.show_result(success)

    def undo_choice(self, kind: str) -> list[Gtk.Widget]:
        """The ways back from the changes of this kind, the last one first."""
        target = self.target.desktop
        names = part_names()

        def undo(backup: backups.Backup) -> backups.Backup:
            backups.restore(backup)
            return backup

        choices = []
        for backup in backups.saved(kind, target.name):
            when = GLib.DateTime.new_from_unix_local(int(backup.when))
            effect = _("Puts back the settings saved on %s.") % when.format("%x %H:%M")
            if kind == "desktop":
                held = [
                    names[part]
                    for part, paths in actions.DESKTOP_PARTS[target].items()
                    if set(paths) & set(backup.paths)
                ]
                effect += "\n" + "\n".join(held)
            choices.append(
                choice(
                    _("Undo an earlier change")
                    if choices
                    else _("Undo the last change"),
                    effect,
                    _("Undo"),
                    lambda backup=backup: self.change_settings(
                        lambda: undo(backup),
                        _("The saved settings are back at the next login."),
                    ),
                )
            )
        return choices

    def display_page(self) -> Adw.NavigationPage:
        target = self.target.desktop
        # GNOME keeps the zoom in dconf, which only the reset reads, and which
        # the undo does not bring back.
        gnome = target is desktop.GNOME
        saved = gnome or actions.display_settings(target)
        if saved:
            effect = (
                _(
                    "Removes the saved resolution, scale, rotation and zoom of %s. "
                    "The rest of the desktop stays."
                )
                % target.title
            )
            if not gnome:
                effect += " " + _("A copy is kept, and this page can undo it.")
        else:
            effect = (
                _(
                    "%s has no saved screen settings: it already uses the recommended size."
                )
                % target.title
            )
        return page(
            _("The image is too big, too small or turned"),
            choice(
                _("Return the screen to the recommended size"),
                effect,
                _("Return to recommended") if saved else None,
                lambda: self.change_settings(
                    lambda: actions.reset_display(target),
                    _("The screen returns to the recommended size at the next login."),
                ),
                primary=bool(saved),
            ),
            *self.undo_choice("display"),
        )

    def desktop_page(self) -> Adw.NavigationPage:
        target = self.target.desktop
        children = []
        if tools.resolve(target.layouts):
            children.append(
                choice(
                    _("Choose a desktop layout"),
                    _("One click puts the panel, the menu and the icons in place."),
                    _("Choose"),
                    lambda: self.open_tool("layouts"),
                    primary=True,
                )
            )
        elif target in actions.DESKTOP_PARTS:
            children.append(self.desktop_parts())
        children.append(
            choice(
                _("Restore a program's settings"),
                _("Returns the settings of the programs you choose to the original."),
                _("Open"),
                lambda: self.open_tool("program-settings"),
                primary=not children,
            )
        )
        # A desktop in use would write over what the undo brings back.
        if desktop.in_recovery_session():
            children += self.undo_choice("desktop")
        return page(_("The desktop freezes or looks messy"), *children)

    def desktop_parts(self) -> Gtk.Box:
        """Which parts of Big WindowMaker's desktop start over."""
        target = self.target.desktop
        names = part_names()
        box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=6,
            css_classes=["choice", "raised", "first"],
        )
        box.append(label(_("Return the desktop to the original"), "choice-title"))
        if not desktop.in_recovery_session():
            box.append(
                label(
                    _(
                        "Log out and open System Recovery from the login screen: a "
                        "desktop in use writes its settings again when it closes."
                    )
                )
            )
            return box
        box.append(
            label(
                _("Only what you choose changes, at the next login.")
                + " "
                + _("A copy is kept, and this page can undo it.")
            )
        )
        chosen = {
            part: Gtk.CheckButton(label=names[part])
            for part in actions.DESKTOP_PARTS[target]
        }
        restore = named_button(
            _("Restore"),
            f"{_('Restore')}: {_('Return the desktop to the original')}",
            "primary",
        )
        restore.set_halign(Gtk.Align.END)
        restore.set_sensitive(False)

        def picked() -> list[str]:
            return [part for part, check in chosen.items() if check.get_active()]

        for check in chosen.values():
            check.connect(
                "toggled", lambda *_args: restore.set_sensitive(bool(picked()))
            )
            box.append(check)
        restore.connect(
            "clicked",
            lambda *_args: self.change_settings(
                lambda: actions.reset_desktop(target, picked()),
                _("The chosen parts are the original ones at the next login."),
            ),
        )
        box.append(restore)
        return box

    def screen_page(self) -> Adw.NavigationPage:
        return page(
            _("The screen looks wrong"),
            choice(
                _("The screen goes black"),
                _(
                    "Options for the video card: a start without its driver, an earlier system core, the Driver Manager."
                ),
                _("See options"),
                lambda: self.nav.push(self.video_page()),
                primary=True,
            ),
            choice(
                _("Too big, too small, rotated or zoomed in"),
                _("Puts resolution, scale, zoom and rotation back to the defaults."),
                _("See options"),
                lambda: self.with_target(lambda: self.nav.push(self.display_page())),
            ),
        )

    def restore_page(self) -> Adw.NavigationPage:
        return page(
            _("Go back to an earlier day"),
            label(
                _(
                    "A restore point brings the system back to how it was on that day. "
                    "Programs and updates installed after it are undone."
                )
            ),
            choice(
                _("Choose a restore point"),
                _("Opens the restore points of this computer."),
                _("Open"),
                lambda: self.open_tool("snapshots"),
                primary=True,
            ),
            label(
                _(
                    "Restore points also appear in the menu shown when the "
                    "computer starts."
                )
            ),
        )

    # Help ------------------------------------------------------------------

    def help_page(self) -> Adw.NavigationPage:
        """The forum and the Telegram group as codes for a phone, which works
        when this computer's browser and password wallet do not, and the
        computer's report as a link to send them."""
        cards = Gtk.FlowBox(
            selection_mode=Gtk.SelectionMode.NONE,
            homogeneous=True,
            max_children_per_line=2,
            column_spacing=8,
            row_spacing=8,
        )
        for title, url, note in (
            (
                _("BigLinux forum"),
                "https://forum.biglinux.com.br",
                _("Create a topic telling what happened. The answers stay saved."),
            ),
            (
                _("Telegram group"),
                "https://t.me/biglinux",
                _("Talk with the community in real time. Good for quick questions."),
            ),
        ):
            cards.append(
                Gtk.FlowBoxChild(
                    child=self.help_card(title, url, note), focusable=False
                )
            )
        tell = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=4,
            css_classes=["choice", "raised"],
        )
        tell.append(label(_("What to tell"), "choice-title"))
        for line in (
            _(
                "1. What you did before the problem (for example: updated and turned off)."
            ),
            _("2. What appears on the screen after you log in."),
            _("3. The link to the computer's report."),
        ):
            tell.append(label(line))
        return page(
            _("Ask for help"),
            label(
                _(
                    "Use your phone: it does not depend on this computer and works even if this one has no internet."
                )
            ),
            cards,
            tell,
            self.report_panel(),
        )

    def help_card(self, title: str, url: str, note: str) -> Gtk.Box:
        card = Gtk.Box(spacing=12, css_classes=["choice", "raised"])
        qr = qr_code(url)
        if qr:
            card.append(qr)
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, hexpand=True)
        texts.append(label(title, "choice-title"))
        texts.append(label(_("Point the phone's camera, or type:")))
        texts.append(label(url.removeprefix("https://"), "help-url", wrap=False))
        texts.append(label(note))
        browser = named_button(
            _("Open in this computer's browser"),
            f"{_("Open in this computer's browser")}: {title}",
        )
        browser.set_halign(Gtk.Align.START)
        browser.connect(
            "clicked", lambda *_args: self.open_with(Gtk.UriLauncher.new(url))
        )
        texts.append(browser)
        card.append(texts)
        return card

    def open_with(self, launcher: Gtk.UriLauncher | Gtk.FileLauncher) -> None:
        def opened(source, result: Gio.AsyncResult) -> None:
            try:
                source.launch_finish(result)
            except GLib.Error as error:
                if not error.matches(
                    Gtk.DialogError.quark(), Gtk.DialogError.DISMISSED
                ):
                    self.say(
                        _("The browser did not open: %s")
                        % tools.printable(error.message),
                        lasting=True,
                    )

        launcher.launch(self, None, opened)

    def report_panel(self) -> Gtk.Box:
        box = Gtk.Box(spacing=16, css_classes=["choice", "raised"])
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, hexpand=True)
        texts.append(label(_("Computer report"), "choice-title"))
        texts.append(label(_("Without serial numbers, MAC or IP addresses.")))
        status = label("", visible=False)
        link = label("", "help-url", wrap=False, visible=False)
        link.set_selectable(True)
        texts.append(status)
        texts.append(link)
        buttons = Gtk.Box(spacing=8)
        create = named_button(
            _("Create the report link"), _("Create the report link"), "primary"
        )
        show = named_button(_("Only show it"), _("Only show it"))
        save = named_button(_("Save to a file"), _("Save the report to a file"))
        cancel = named_button(_("Cancel"), _("Cancel"))
        cancel.set_visible(False)
        for button in (create, show, save, cancel):
            buttons.append(button)
        texts.append(buttons)
        box.append(texts)
        code = Gtk.Box(valign=Gtk.Align.CENTER)
        box.append(code)
        running: list[Gio.Subprocess] = []
        program = tools.tool("information", self.target.desktop)

        def tell(text: str) -> None:
            status.set_label(text)
            status.set_visible(bool(text))
            if text:
                self.announce(text, Gtk.AccessibleAnnouncementPriority.MEDIUM)

        def make(args: list[str], waiting: str, done: Callable[[str], None]) -> None:
            """Run the report program; every way out brings the buttons back."""

            def finished(output: str, problem: str) -> None:
                running.clear()
                for button in (create, show, save):
                    button.set_sensitive(True)
                cancel.set_visible(False)
                tell(problem)
                if not problem:
                    done(output)

            link.set_visible(False)
            set_only_child(code, None)
            if tools.resolve(program.commands) is None:
                tell("")
                self.explain_missing(
                    "information", program, lambda: make(args, waiting, done)
                )
                return
            for button in (create, show, save):
                button.set_sensitive(False)
            cancel.set_visible(True)
            tell(waiting)
            running.extend(self.run_report(args, finished))

        def sent(output: str) -> None:
            url = output.strip()
            link.set_label(url.removeprefix("https://"))
            link.set_visible(True)
            set_only_child(code, qr_code(url))
            tell(_("The report was sent. This is its address:"))

        def show_it() -> None:
            folder = Path(GLib.get_user_cache_dir()) / "big-recovery"
            folder.mkdir(parents=True, exist_ok=True)
            path = str(folder / "big-hardware-info.html")
            make(
                ["--save-report", path],
                _("Preparing the report…"),
                lambda _output: self.open_with(
                    Gtk.FileLauncher.new(Gio.File.new_for_path(path))
                ),
            )

        def ask_to_send() -> None:
            # The report goes to a service on the internet: only once the
            # person knows where and for how long.
            dialog = Adw.AlertDialog(
                heading=_("Send the report to filebin.net?"),
                body=_(
                    "filebin.net is a public service on the internet: anyone with "
                    "the link can open the report, and the service deletes it after "
                    "6 days."
                ),
            )
            dialog.add_response("cancel", _("Cancel"))
            dialog.add_response("send", _("Send"))
            dialog.set_default_response("cancel")
            dialog.set_close_response("cancel")
            self.ask(
                dialog,
                lambda response: (
                    response == "send"
                    and make(["--upload-report"], _("Sending the report…"), sent)
                ),
            )

        def save_file() -> None:
            def chosen(dialog: Gtk.FileDialog, result: Gio.AsyncResult) -> None:
                try:
                    path = dialog.save_finish(result).get_path()
                except GLib.Error as error:
                    if not error.matches(
                        Gtk.DialogError.quark(), Gtk.DialogError.DISMISSED
                    ):
                        tell(tools.printable(error.message))
                    return
                make(
                    ["--save-report", path],
                    _("Preparing the report…"),
                    lambda _output: tell(_("Report saved: %s") % path),
                )

            Gtk.FileDialog(initial_name="big-hardware-info.html").save(
                self, None, chosen
            )

        create.connect("clicked", lambda *_args: ask_to_send())
        show.connect("clicked", lambda *_args: show_it())
        save.connect("clicked", lambda *_args: save_file())
        cancel.connect("clicked", lambda *_args: [stop_report(p) for p in running])
        return box

    def run_report(
        self, args: list[str], finished: Callable[[str, str], None]
    ) -> list[Gio.Subprocess]:
        """Run big-hardware-info; finished gets its output and "" or what went
        wrong, exactly once. Returns the running process, for stop_report."""
        sending = "--upload-report" in args
        try:
            process = Gio.Subprocess.new(
                ["setsid", "--wait", "big-hardware-info", *args],
                Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE,
            )
        except GLib.Error as error:
            finished("", _("The report failed: %s") % error.message)
            return []

        def communicated(child: Gio.Subprocess, result: Gio.AsyncResult) -> None:
            try:
                _ok, output, errors = child.communicate_utf8_finish(result)
            except GLib.Error as error:
                finished("", _("The report failed: %s") % error.message)
                return
            if child.get_if_signaled():
                finished(
                    "",
                    _(
                        "Cancelled. If part of the report had been sent, "
                        "filebin.net deletes it after 6 days."
                    )
                    if sending
                    else _("Cancelled. Nothing was saved."),
                )
            elif not child.get_successful():
                lines = tools.printable(errors).strip().splitlines()
                finished("", _("The report failed: %s") % (lines or ["?"])[-1])
            elif sending and not output.strip():
                finished("", _("The report could not be sent."))
            else:
                finished(output, "")

        process.communicate_utf8_async(None, None, communicated)
        return [process]
