"""The playback bar at the bottom of the map page (thumb reach) while a
track is selected: name and Close, progress with seek and time, speed,
loop, Play/Pause and Stop."""
from gi.repository import GLib, Gtk, Pango
from phosh_toolkit.widgets import weakly

from mirage import host_setup
from mirage import playback as pb


def _icon_button(icon, label, **props):
    button = Gtk.Button(icon_name=icon, tooltip_text=label,
                        valign=Gtk.Align.CENTER, **props)
    button.update_property([Gtk.AccessibleProperty.LABEL], [label])
    button.set_size_request(48, 48)
    return button


class PlaybackBar(Gtk.Box):
    """Its own widgets call it with weakly(), or it would hold itself and
    the closed window (phosh-toolkit docs/closed-pages.md)."""

    def __init__(self, page):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                         margin_top=8, margin_bottom=12, margin_start=12,
                         margin_end=12)
        self.page = page
        self.window = page.window
        self.simulation = page.simulation
        self.track = None
        self.track_id = None
        self.playback = None
        self._updating = False

        self.name = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END,
                              css_classes=["heading"])
        close = _icon_button("window-close-symbolic", "Close Track",
                             css_classes=["flat", "circular"])
        close.connect("clicked", weakly(self._on_close))
        top = Gtk.Box(spacing=6)
        top.append(self.name)
        top.append(close)

        self.scale = Gtk.Scale(hexpand=True, draw_value=False,
                               adjustment=Gtk.Adjustment(upper=1,
                                                         step_increment=0.01,
                                                         page_increment=0.1))
        self.scale.update_property([Gtk.AccessibleProperty.LABEL],
                                   ["Position on the track"])
        self.scale.connect("value-changed", weakly(self._on_seek))
        self.time = Gtk.Label(css_classes=["caption", "numeric", "dimmed"])
        middle = Gtk.Box(spacing=6)
        middle.append(self.scale)
        middle.append(self.time)

        self.speed = Gtk.DropDown(valign=Gtk.Align.CENTER,
                                  tooltip_text="Speed")
        self.speed.update_property([Gtk.AccessibleProperty.LABEL], ["Speed"])
        self.speed.connect("notify::selected", weakly(self._on_speed))
        self.loop = Gtk.ToggleButton(icon_name="media-playlist-repeat-symbolic",
                                     tooltip_text="Loop",
                                     valign=Gtk.Align.CENTER,
                                     active=self.window.settings.loop)
        self.loop.update_property([Gtk.AccessibleProperty.LABEL], ["Loop"])
        self.loop.set_size_request(48, 48)
        self._loop_handler = self.loop.connect("toggled",
                                               weakly(self._on_loop))
        self.play = Gtk.Button(css_classes=["suggested-action", "mirage-bar-button"],
                               hexpand=True)
        self.play.connect("clicked", weakly(self._on_play))
        self.stop = _icon_button("media-playback-stop-symbolic", "Stop",
                                 css_classes=["circular", "destructive-action"])
        self.stop.connect("clicked", weakly(self._on_stop))
        bottom = Gtk.Box(spacing=8)
        for widget in (self.speed, self.loop, self.play, self.stop):
            bottom.append(widget)

        for row in (top, middle, bottom):
            self.append(row)
        self._handlers = [
            self.simulation.connect(name, lambda *_: self.refresh())
            for name in ("tick", "changed")]

    def adopt(self, playback):
        """Shows a playback that already runs (a window reopened during
        a background simulation) with its own speed and loop, not the
        saved choices."""
        self.playback = playback
        self._updating = True
        for position, index in enumerate(self._choices):
            _, speed, multiplier = pb.SPEEDS[index]
            same = (speed is None and playback.speed is None) or (
                speed is not None and playback.speed is not None
                and abs(speed - playback.speed) < 1e-6)
            if same and multiplier == playback.multiplier:
                self.speed.set_selected(position)
                break
        self._updating = False
        self.loop.handler_block(self._loop_handler)
        self.loop.set_active(playback.loop)
        self.loop.handler_unblock(self._loop_handler)
        self.refresh()

    def detach(self):
        for handler in self._handlers:
            self.simulation.disconnect(handler)
        self._handlers = []

    # Track and choices

    def set_track(self, track_id, track):
        if self.mine():
            self.simulation.stop()
        self.track_id, self.track, self.playback = track_id, track, None
        self.name.set_label(track.name)
        self._choices = pb.speeds_for(track)
        self._updating = True
        self.speed.set_model(Gtk.StringList.new(
            [pb.SPEEDS[i][0] for i in self._choices]))
        saved = self.window.settings.speed
        if saved not in self._choices:
            saved = self._choices[0] if track.timed else pb.DEFAULT_SPEED
        self.speed.set_selected(self._choices.index(saved))
        self.scale.set_value(0)
        self._updating = False
        self.refresh()

    def _choice(self):
        index = self._choices[self.speed.get_selected()]
        _, speed, multiplier = pb.SPEEDS[index]
        return index, speed, multiplier

    def new_playback(self):
        settings = self.window.settings
        _, speed, multiplier = self._choice()
        playback = pb.Playback(
            self.track, speed=speed, multiplier=multiplier,
            loop=self.loop.get_active(),
            realism=pb.realism(settings.noise, settings.tunnel,
                               settings.recorded))
        playback.seek(self.scale.get_value())
        return playback

    def mine(self):
        return (self.playback is not None
                and self.simulation.playback is self.playback)

    # Controls

    def _on_close(self, _button):
        self.page.close_track()

    def _on_stop(self, _button):
        self.simulation.stop()

    def _on_play(self, _button):
        if self.mine():
            self.playback.paused = not self.playback.paused
            self.refresh()
            return
        self.playback = self.new_playback()
        if self.playback.finished:
            self.playback.seek(0)
        try:
            self.simulation.play(self.playback)
        except (GLib.Error, OSError) as error:   # OSError: #42
            self.playback = None
            self.page.check_setup()
            self.window.toast(host_setup.explain(error))
        self.page.watch_reported()

    def _on_seek(self, scale):
        if self._updating:
            return
        if self.mine():
            self.playback.seek(scale.get_value())
        self.refresh()

    def _on_speed(self, *_):
        if self._updating or self.track is None:
            return
        index, speed, multiplier = self._choice()
        self.window.settings.speed = index
        self.window.save_settings()
        if self.mine():
            progress = self.playback.progress
            if speed is None and not self.track.timed:
                return
            self.playback.speed = speed
            self.playback.multiplier = multiplier
            self.playback.seek(progress)
        self.refresh()

    def _on_loop(self, button):
        self.window.settings.loop = button.get_active()
        self.window.save_settings()
        if self.playback is not None:
            self.playback.loop = button.get_active()

    # State

    def refresh(self):
        if self.track is None:
            return
        playing = self.mine()
        paused = playing and self.playback.paused
        self.play.set_label("Pause" if playing and not paused else
                            "Resume" if paused else "Play")
        self.stop.set_sensitive(playing)
        current = self.playback if playing else None
        if current is None:
            try:
                current = self.new_playback()
            except ValueError:
                return
        self._updating = True
        self.scale.set_value(current.progress)
        self._updating = False
        self.time.set_label(f"{pb.clock(current.position / current.multiplier)}"
                            f" / {pb.clock(current.duration / current.multiplier)}")
        fix = self.simulation.last_fix if playing else None
        if playing and fix is not None:
            self.page.map.show_point(fix.latitude, fix.longitude)
        elif not playing:
            latitude, longitude, *_ = current.where()
            self.page.map.show_point(latitude, longitude)
        self.page.status.set_label(self.status_text(playing, current))

    def status_text(self, playing, current):
        if not playing:
            return f"{pb.clock(current.duration / current.multiplier)} · " \
                   f"{current.length / 1000:.1f} km · not simulated" \
                   + self.page.open_apps_note()
        if current.in_tunnel():
            return "Signal lost (tunnel) · apps receive no position"
        if current.in_recorded_loss():
            return "Signal lost (as recorded) · apps receive no position"
        if current.finished:
            return "End of the track · standing still"
        fix = self.simulation.last_fix
        speed = 0 if fix is None or fix.speed is None else fix.speed * 3.6
        return f"{speed:.0f} km/h · " + self.page.reported_text()
