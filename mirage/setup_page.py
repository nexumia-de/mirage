"""The host setup page: why it is needed, the command to run once in a
terminal with a copy button, Check Again, and how to undo it."""
from gi.repository import Adw, Gdk, Gtk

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
                        "only an administrator can change. While it is set "
                        "up, the phone's own GPS is not used.")
        page.add(intro)

        steps = Adw.PreferencesGroup(
            title="Set Up Once",
            description="Run this in a terminal on this phone, then restart "
                        "the phone. On postmarketOS without sudo, use doas.")
        steps.add(self._command_row(host_setup.install_command()))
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
            description="To use the phone's GPS again, remove the setting "
                        "and restart the phone.")
        undo.add(self._command_row(host_setup.remove_command()))
        page.add(undo)

        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)
        self.refresh()

    def _command_row(self, command):
        row = Adw.ActionRow(title=command, title_selectable=True,
                            use_markup=False,
                            css_classes=["monospace"])
        copy = Gtk.Button(icon_name="edit-copy-symbolic",
                          tooltip_text="Copy", valign=Gtk.Align.CENTER,
                          css_classes=["flat"])
        copy.update_property([Gtk.AccessibleProperty.LABEL], ["Copy"])
        copy.connect("clicked", self._on_copy, command)
        row.add_suffix(copy)
        return row

    def _on_copy(self, _button, command):
        Gdk.Display.get_default().get_clipboard().set(command)
        self.window.toast("Copied")

    def refresh(self):
        state = self.window.map_page.check_setup()
        self.state_row.set_title(STATE_TEXT[state])
