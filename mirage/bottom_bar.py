"""The bottom bar at its full height on libadwaita before 1.7, whose
AdwToolbarView allocates the bar the height it would have without a
width limit: a status line that wraps gets no height and the buttons are
cut off at the bottom (issue #58, docs/design.md). From 1.7 on it passes
the width, so nothing is wrapped there; the GNOME runtime of the Flatpak
is newer. Delete this file once no supported host is older."""
from gi.repository import Adw, GLib, Gtk


class KnownWidthLayout(Gtk.LayoutManager):
    """One child; a height asked for without a width is the height at
    the width the child has."""

    def __init__(self):
        super().__init__()
        self._width = -1

    def do_get_request_mode(self, _widget):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_measure(self, widget, orientation, for_size):
        child = widget.get_first_child()
        if orientation == Gtk.Orientation.VERTICAL and for_size < 0:
            for_size = self._width
            if for_size >= 0:
                # The theme or the text may need more than the last width.
                least = child.measure(Gtk.Orientation.HORIZONTAL, -1)[0]
                for_size = max(for_size, least)
        return child.measure(orientation, for_size)

    def do_allocate(self, widget, width, height, baseline):
        widget.get_first_child().allocate(width, height, baseline, None)
        if width != self._width:
            self._width = width
            # A resize asked for during an allocation is lost; this runs
            # before the next frame.
            GLib.idle_add(self._measure_again,
                          priority=GLib.PRIORITY_HIGH_IDLE)

    def _measure_again(self):
        self.layout_changed()
        return GLib.SOURCE_REMOVE


def needs_known_width():
    return (Adw.get_major_version(), Adw.get_minor_version()) < (1, 7)


def bottom_bar(child):
    """`child` as it goes into AdwToolbarView.add_bottom_bar()."""
    if not needs_known_width():
        return child
    bar = Adw.Bin(child=child)
    bar.set_layout_manager(KnownWidthLayout())
    return bar
