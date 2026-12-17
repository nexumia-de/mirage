"""The host setup page: the state as a headline with Check Again, why
the setup is needed, a setup file to save and run with one short command
(long lines are hard to type on a phone), the same as one line to copy,
and how to undo it. Once set up, the steps fold away behind Set Up
Again (issue #51)."""
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from mirage import host_setup

# State -> icon, its style class, heading, line.
STATE_LOOKS = {
    host_setup.State.MISSING: (
        "dialog-warning-symbolic", "warning", "Not Set Up",
        "Apps cannot receive the simulated position until the steps below "
        "are done once"),
    host_setup.State.NOT_WRITABLE: (
        "dialog-warning-symbolic", "warning",
        "Folder Belongs to Another User",
        f"{host_setup.SOCKET_DIR} belongs to another user. Run the setup "
        "again as yourself."),
    host_setup.State.READY: (
        "emblem-ok-symbolic", "success", "Ready",
        "Apps receive the simulated position while you simulate one"),
}


class SetupPage(Adw.NavigationPage):
    def __init__(self, window):
        super().__init__(title="Host Setup", tag="setup")
        self.window = window
        page = Adw.PreferencesPage()
        page.add(self._headline())

        # Setup steps: folded away behind Set Up Again once ready.
        self.again_group = Adw.PreferencesGroup()
        again = Adw.ButtonRow(title="Set Up Again") \
            if hasattr(Adw, "ButtonRow") \
            else Adw.ActionRow(title="Set Up Again", activatable=True)
        again.connect("activated", lambda *_: self._show_steps(True))
        self.again_group.add(again)
        page.add(self.again_group)

        intro = Adw.PreferencesGroup(
            description="Apps get their position from GeoClue. To take it "
                        "from Location Simulator, GeoClue needs a setting "
                        "only an administrator can change. With systemd, "
                        "GeoClue then takes the simulated position while "
                        "Location Simulator is open and the phone's own GPS "
                        "again when you quit it; elsewhere the phone's GPS "
                        "stays off until you undo the setup.")
        page.add(intro)

        # The setting on its own, the steps hold actions and commands
        # only (one kind of row per list).
        options = Adw.PreferencesGroup()
        self.exclusive = Adw.SwitchRow(
            title="Only the Simulated Position",
            subtitle="Also turn off IP, Wi-Fi and cell positions, which can "
                     "show your real area before the first simulated one. "
                     "Then the phone has no position while not simulating.")
        options.add(self.exclusive)
        page.add(options)

        steps = Adw.PreferencesGroup(
            title="Set Up Once",
            description="Save the setup file in your home folder, run it in "
                        "a terminal with the command below, then restart "
                        "Location Simulator. Use doas instead of sudo if "
                        "there is no sudo. Set up with an older version? "
                        "Run the new file once.")
        steps.add(self._save_row(
            "Save Setup File…", host_setup.INSTALL_FILE,
            lambda: host_setup.install_script(
                exclusive=self.exclusive.get_active())))
        steps.add(self._command_row(f"sudo sh ~/{host_setup.INSTALL_FILE}"))
        line = Adw.ExpanderRow(
            title="As One Line",
            subtitle="For a terminal you can paste into. Shorter: the "
                     "phone's GPS stays off until you undo it")
        self.line_row = self._command_row(
            lambda: host_setup.install_command(self.exclusive.get_active()))
        line.add_row(self.line_row)
        self.exclusive.connect(
            "notify::active", lambda *_: self.line_row.set_title(
                host_setup.install_command(self.exclusive.get_active())))
        steps.add(line)
        page.add(steps)
        self.step_groups = (intro, options, steps)
        self._steps_shown = False

        undo = Adw.PreferencesGroup(
            title="Undo",
            description="To remove the setup and its helper, run the undo "
                        "file the same way")
        undo.add(self._save_row(
            "Save Undo File…", host_setup.REMOVE_FILE,
            host_setup.remove_script))
        undo.add(self._command_row(f"sudo sh ~/{host_setup.REMOVE_FILE}"))
        page.add(undo)

        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)
        self.refresh()

    def _headline(self):
        """Icon, `title-1` heading, one dimmed line and Check Again."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.state_icon = Gtk.Image(
            pixel_size=64, margin_bottom=6,
            accessible_role=Gtk.AccessibleRole.PRESENTATION)
        self.state_title = Gtk.Label(
            label="Checking…", wrap=True, justify=Gtk.Justification.CENTER,
            accessible_role=Gtk.AccessibleRole.HEADING,
            css_classes=["title-1"])
        self.state_line = Gtk.Label(wrap=True,
                                    justify=Gtk.Justification.CENTER,
                                    css_classes=["dimmed"])
        again = Gtk.Button(label="Check Again", halign=Gtk.Align.CENTER,
                           css_classes=["pill"], margin_top=6)
        again.connect("clicked", lambda *_: self.refresh())
        for widget in (self.state_icon, self.state_title, self.state_line,
                       again):
            box.append(widget)
        group = Adw.PreferencesGroup()
        group.add(box)
        return group

    def _show_steps(self, shown):
        self._steps_shown = shown
        for group in self.step_groups:
            group.set_visible(shown)
        self.again_group.set_visible(not shown)

    def _command_row(self, command):
        """`command`: the text, or a callable giving the current text."""
        text = command() if callable(command) else command
        row = Adw.ActionRow(title=text, title_selectable=True,
                            use_markup=False,
                            css_classes=["monospace"])
        copy = Gtk.Button(icon_name="edit-copy-symbolic",
                          tooltip_text="Copy", valign=Gtk.Align.CENTER,
                          css_classes=["flat"])
        copy.update_property([Gtk.AccessibleProperty.LABEL], ["Copy"])
        copy.connect("clicked", self._on_copy, command)
        row.add_suffix(copy)
        return row

    def _save_row(self, title, name, script):
        row = Adw.ButtonRow(title=title) if hasattr(Adw, "ButtonRow") \
            else Adw.ActionRow(title=title, activatable=True)
        row.connect("activated", lambda *_: self.save(name, script()))
        return row

    def save(self, name, text):
        """Through the file chooser portal; the sandbox has no home."""
        dialog = Gtk.FileDialog(initial_name=name)
        dialog.save(self.window, None, self._on_saved, text)

    def _on_saved(self, dialog, result, text):
        try:
            file = dialog.save_finish(result)
        except GLib.Error:
            return              # cancelled
        try:
            file.replace_contents(text.encode(), None, False,
                                  Gio.FileCreateFlags.REPLACE_DESTINATION,
                                  None)
        except GLib.Error as error:
            self.window.toast(f"Could not save: {error.message}")
            return
        self.window.toast(f"Saved {file.get_basename()}")

    def _on_copy(self, _button, command):
        text = command() if callable(command) else command
        Gdk.Display.get_default().get_clipboard().set(text)
        self.window.toast("Copied")

    def refresh(self):
        state = self.window.map_page.check_setup()
        icon, css, title, line = STATE_LOOKS[state]
        for _, other, _, _ in STATE_LOOKS.values():
            self.state_icon.remove_css_class(other)
        self.state_icon.set_from_icon_name(icon)
        self.state_icon.add_css_class(css)
        self.state_title.set_label(title)
        self.state_line.set_label(line)
        self._show_steps(self._steps_shown
                         or state is not host_setup.State.READY)
