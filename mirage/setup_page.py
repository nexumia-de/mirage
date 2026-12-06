"""The host setup page: why it is needed, a setup file to save and run
with one short command (long lines are hard to type on a phone), the
same as one line to copy, Check Again, and how to undo it."""
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from mirage import host_setup

STATE_TEXT = {
    host_setup.State.MISSING: "Not set up yet.",
    host_setup.State.NOT_WRITABLE:
        f"{host_setup.SOCKET_DIR} belongs to another user. Run the command "
        "again as yourself.",
    host_setup.State.READY: "Set up. Location Simulator can serve GeoClue.",
}


class SetupPage(Adw.NavigationPage):
    def __init__(self, window):
        super().__init__(title="Host Setup", tag="setup")
        self.window = window
        page = Adw.PreferencesPage()

        intro = Adw.PreferencesGroup(
            description="Apps get their position from GeoClue. To take it "
                        "from Location Simulator, GeoClue needs a setting "
                        "only an administrator can change. With systemd, "
                        "GeoClue then takes the simulated position while "
                        "Location Simulator is open and the phone's own GPS "
                        "again when you quit it; elsewhere the phone's GPS "
                        "stays off until you undo the setup.")
        page.add(intro)

        steps = Adw.PreferencesGroup(
            title="Set Up Once",
            description="Save the setup file in your home folder, run it in "
                        "a terminal with the command below, then restart "
                        "Location Simulator. Use doas instead of sudo if "
                        "there is no sudo. Set up with an older version? "
                        "Run the new file once.")
        self.exclusive = Adw.SwitchRow(
            title="Only the Simulated Position",
            subtitle="Also turn off IP, Wi-Fi and cell positions, which can "
                     "show your real area before the first simulated one. "
                     "Then the phone has no position while not simulating.")
        steps.add(self.exclusive)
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

        check = Adw.PreferencesGroup(title="State")
        self.state_row = Adw.ActionRow(title="Checking…")
        again = Gtk.Button(label="Check Again", valign=Gtk.Align.CENTER)
        again.connect("clicked", lambda *_: self.refresh())
        self.state_row.add_suffix(again)
        check.add(self.state_row)
        page.add(check)

        undo = Adw.PreferencesGroup(
            title="Undo",
            description="To remove the setup and its helper, run the undo "
                        "file the same way.")
        undo.add(self._save_row(
            "Save Undo File…", host_setup.REMOVE_FILE,
            host_setup.remove_script))
        undo.add(self._command_row(f"sudo sh ~/{host_setup.REMOVE_FILE}"))
        page.add(undo)

        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)
        self.refresh()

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
        self.state_row.set_title(STATE_TEXT[state])
