"""Menu de reserva para hosts que solicitam ContextMenu ao aplicativo."""

from __future__ import annotations

from collections.abc import Callable

from printshot._gi import Adw, Gdk, Gtk
from printshot.core.i18n import _


class TrayMenuWindow(Adw.ApplicationWindow):
    """Exibe as ações da bandeja quando o host não renderiza o DBusMenu."""

    def __init__(
        self,
        app: Adw.Application,
        actions: tuple[tuple[str, Callable[[], None]], ...],
    ) -> None:
        super().__init__(application=app)
        self.set_title("PrintShot")
        self.set_resizable(False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        for side in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{side}")(12)
        for label, action in actions:
            button = Gtk.Button(label=_(label))
            button.add_css_class("flat")
            button.connect("clicked", self._activate, action)
            box.append(button)
        self.set_content(box)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key_pressed)
        self.add_controller(keys)

    def _activate(self, _button: Gtk.Button, action: Callable[[], None]) -> None:
        self.close()
        action()

    def _key_pressed(self, _keys, keyval: int, _keycode: int, _state: Gdk.ModifierType) -> bool:
        if keyval == Gdk.KEY_Escape:
            self.close()
            return True
        return False
