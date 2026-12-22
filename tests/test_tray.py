"""Testa o protocolo da bandeja em uma conexão D-Bus privada."""

from __future__ import annotations

import threading
from unittest.mock import Mock

import pytest

pytest.importorskip("gi")

from gi.repository import Gio, GLib  # noqa: E402

from printshot.desktop import tray  # noqa: E402


def test_registro_por_caminho_e_reconexao():
    icon = tray.TrayIcon.__new__(tray.TrayIcon)
    icon._conn = Mock()
    icon._fechado = False
    icon._publicar()
    args = icon._conn.call.call_args.args
    assert args[3] == "RegisterStatusNotifierItem"
    assert args[4].unpack() == (tray.SNI_PATH,)
    icon._watcher_changed(None, None, None, None, None, GLib.Variant("(sss)", (tray.WATCHER_BUS, ":1.2", "")))
    assert icon._conn.call.call_count == 1
    icon._watcher_changed(None, None, None, None, None, GLib.Variant("(sss)", (tray.WATCHER_BUS, "", ":1.3")))
    assert icon._conn.call.call_count == 2
    icon._fechado = True
    icon._registrar()
    assert icon._conn.call.call_count == 2


def test_menu_dbus_privado():
    loop = GLib.MainLoop()
    server = Gio.DBusServer.new_sync("unix:tmpdir=/tmp", Gio.DBusServerFlags.NONE, Gio.dbus_generate_guid(), None, None)
    icon = tray.TrayIcon.__new__(tray.TrayIcon)
    icon._revisao = 1
    icon._pixmaps = []
    actions: list[str] = []
    icon._on_capture = lambda: actions.append("capture")
    icon._on_preferences = lambda: actions.append("settings")
    icon._on_about = lambda: actions.append("about")
    icon._on_quit = lambda: actions.append("quit")
    icon._on_context_menu = lambda: actions.append("context")
    connections = []

    def connect(_server, conn):
        connections.append(conn)
        conn.register_object(
            tray.SNI_PATH,
            Gio.DBusNodeInfo.new_for_xml(tray.SNI_XML).interfaces[0],
            icon._sni_method,
            icon._sni_property,
            None,
        )
        conn.register_object(
            tray.MENU_PATH,
            Gio.DBusNodeInfo.new_for_xml(tray.MENU_XML).interfaces[0],
            icon._menu_method,
            icon._menu_property,
            None,
        )
        return True

    server.connect("new-connection", connect)
    server.start()
    errors: list[BaseException] = []

    def client():
        try:
            conn = Gio.DBusConnection.new_for_address_sync(
                server.get_client_address(), Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT, None, None
            )

            def call(path, iface, method, params):
                return conn.call_sync(None, path, iface, method, params, None, Gio.DBusCallFlags.NONE, 3000, None)

            menu_path = call(
                tray.SNI_PATH,
                "org.freedesktop.DBus.Properties",
                "Get",
                GLib.Variant("(ss)", (tray.SNI_IFACE, "Menu")),
            )
            assert menu_path.unpack()[0] == tray.MENU_PATH
            layout = call(tray.MENU_PATH, tray.MENU_IFACE, "GetLayout", GLib.Variant("(iias)", (0, -1, [])))
            assert layout.get_type_string() == "(u(ia{sv}av))"
            assert len(layout.unpack()[1][2]) == 5
            # unpack() sozinho também remove variantes extras. Verifique o formato D-Bus.
            children = layout.get_child_value(1).get_child_value(2)
            for index in range(children.n_children()):
                child = children.get_child_value(index).get_variant()
                assert child.get_type_string() == "(ia{sv}av)"
            language = children.get_child_value(1).get_variant().get_child_value(2)
            assert language.get_child_value(0).get_variant().get_type_string() == "(ia{sv}av)"
            gnomo = call(
                tray.MENU_PATH,
                tray.MENU_IFACE,
                "GetLayout",
                GLib.Variant("(iias)", (0, -1, ["type", "children-display"])),
            )
            first = gnomo.get_child_value(1).get_child_value(2).get_child_value(0).get_variant()
            assert first.get_type_string() == "(ia{sv}av)"
            properties = call(
                tray.MENU_PATH,
                tray.MENU_IFACE,
                "GetGroupProperties",
                GLib.Variant("(aias)", ([tray.ITEM_CONFIGURACOES, tray.ITEM_SOBRE, tray.ITEM_SAIR], [])),
            )
            assert [item[1]["label"] for item in properties.unpack()[0]] == ["Configurações", "Sobre", "Sair"]
            for item in (tray.ITEM_CONFIGURACOES, tray.ITEM_SOBRE, tray.ITEM_SAIR):
                call(
                    tray.MENU_PATH,
                    tray.MENU_IFACE,
                    "Event",
                    GLib.Variant("(isvu)", (item, "clicked", GLib.Variant("s", ""), 0)),
                )
            call(tray.SNI_PATH, tray.SNI_IFACE, "ContextMenu", GLib.Variant("(ii)", (0, 0)))
            conn.close_sync(None)
        except BaseException as exc:
            errors.append(exc)
        finally:
            GLib.idle_add(loop.quit)

    thread = threading.Thread(target=client, daemon=True)
    thread.start()
    timeout = GLib.timeout_add_seconds(8, lambda: (loop.quit(), GLib.SOURCE_REMOVE)[1])
    loop.run()
    GLib.source_remove(timeout)
    server.stop()
    thread.join(timeout=1)
    assert not thread.is_alive()
    assert not errors
    assert actions == ["settings", "about", "quit", "context"]
