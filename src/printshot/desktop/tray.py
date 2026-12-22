# Copyright (C) 2026 Marcus
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""Ícone da bandeja do sistema (StatusNotifierItem + DBusMenu).

O GNOME Shell mostra esses ícones pela extensão AppIndicator. Implementamos
o protocolo direto em D-Bus para não depender de bibliotecas externas.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, Gio, GLib  # noqa: E402

from printshot.core import i18n  # noqa: E402
from printshot.core.logger import logger  # noqa: E402
from printshot.desktop.bus import obter_conexao  # noqa: E402

SNI_IFACE = "org.kde.StatusNotifierItem"
SNI_PATH = "/StatusNotifierItem"
MENU_IFACE = "com.canonical.dbusmenu"
MENU_PATH = "/MenuBar"
WATCHER_BUS = "org.kde.StatusNotifierWatcher"
WATCHER_PATH = "/StatusNotifierWatcher"

SNI_XML = """
<node>
  <interface name="org.kde.StatusNotifierItem">
    <property name="Category" type="s" access="read"/>
    <property name="Id" type="s" access="read"/>
    <property name="Title" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="WindowId" type="i" access="read"/>
    <property name="IconName" type="s" access="read"/>
    <property name="IconPixmap" type="a(iiay)" access="read"/>
    <property name="OverlayIconName" type="s" access="read"/>
    <property name="OverlayIconPixmap" type="a(iiay)" access="read"/>
    <property name="AttentionIconName" type="s" access="read"/>
    <property name="AttentionIconPixmap" type="a(iiay)" access="read"/>
    <property name="AttentionMovieName" type="s" access="read"/>
    <property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
    <property name="ItemIsMenu" type="b" access="read"/>
    <property name="Menu" type="o" access="read"/>
    <method name="ContextMenu">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="Activate">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="SecondaryActivate">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="Scroll">
      <arg name="delta" type="i" direction="in"/>
      <arg name="orientation" type="s" direction="in"/>
    </method>
    <signal name="NewTitle"/>
    <signal name="NewIcon"/>
    <signal name="NewAttentionIcon"/>
    <signal name="NewOverlayIcon"/>
    <signal name="NewToolTip"/>
    <signal name="NewStatus">
      <arg name="status" type="s"/>
    </signal>
  </interface>
</node>
"""

MENU_XML = """
<node>
  <interface name="com.canonical.dbusmenu">
    <property name="Version" type="u" access="read"/>
    <property name="TextDirection" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="IconThemePath" type="as" access="read"/>
    <method name="GetLayout">
      <arg name="parentId" type="i" direction="in"/>
      <arg name="recursionDepth" type="i" direction="in"/>
      <arg name="propertyNames" type="as" direction="in"/>
      <arg name="revision" type="u" direction="out"/>
      <arg name="layout" type="(ia{sv}av)" direction="out"/>
    </method>
    <method name="GetGroupProperties">
      <arg name="ids" type="ai" direction="in"/>
      <arg name="propertyNames" type="as" direction="in"/>
      <arg name="properties" type="a(ia{sv})" direction="out"/>
    </method>
    <method name="GetProperty">
      <arg name="id" type="i" direction="in"/>
      <arg name="name" type="s" direction="in"/>
      <arg name="value" type="v" direction="out"/>
    </method>
    <method name="Event">
      <arg name="id" type="i" direction="in"/>
      <arg name="eventId" type="s" direction="in"/>
      <arg name="data" type="v" direction="in"/>
      <arg name="timestamp" type="u" direction="in"/>
    </method>
    <method name="EventGroup">
      <arg name="events" type="a(isvu)" direction="in"/>
      <arg name="idErrors" type="ai" direction="out"/>
    </method>
    <method name="AboutToShow">
      <arg name="id" type="i" direction="in"/>
      <arg name="needUpdate" type="b" direction="out"/>
    </method>
    <method name="AboutToShowGroup">
      <arg name="ids" type="ai" direction="in"/>
      <arg name="updatesNeeded" type="ai" direction="out"/>
      <arg name="idErrors" type="ai" direction="out"/>
    </method>
    <method name="AboutToClose"/>
    <signal name="ItemsPropertiesUpdated">
      <arg name="updatedProps" type="a(ia{sv})"/>
      <arg name="removedProps" type="a(ias)"/>
    </signal>
    <signal name="LayoutUpdated">
      <arg name="revision" type="u"/>
      <arg name="parent" type="i"/>
    </signal>
  </interface>
</node>
"""

# ids fixos dos itens do menu
ITEM_CAPTURAR = 5
ITEM_IDIOMA = 1
ITEM_CONFIGURACOES = 2
ITEM_SOBRE = 3
ITEM_SAIR = 4
ITEM_IDIOMA_BASE = 10


def _caminho_icone() -> Path | None:
    candidatos = [
        Path("/app/share/icons/hicolor/512x512/apps/io.github.marcus.PrintShot.png"),
        Path(__file__).resolve().parents[3] / "data/icons/hicolor/512x512/apps/io.github.marcus.PrintShot.png",
    ]
    for candidato in candidatos:
        if candidato.exists():
            return candidato
    return None


def _gerar_pixmaps() -> list[tuple[int, int, bytes]]:
    """Converte o ícone do app para ARGB32 (formato do StatusNotifierItem)."""
    caminho = _caminho_icone()
    if caminho is None:
        return []
    try:
        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(caminho), 32, 32, True)
    except GLib.Error:
        return []
    if pixbuf is None:
        return []
    largura, altura = pixbuf.get_width(), pixbuf.get_height()
    canais = pixbuf.get_n_channels()
    stride = pixbuf.get_rowstride()
    pixels = pixbuf.get_pixels()
    dados = bytearray()
    for y in range(altura):
        for x in range(largura):
            i = y * stride + x * canais
            r, g, b = pixels[i], pixels[i + 1], pixels[i + 2]
            a = pixels[i + 3] if canais == 4 else 255
            dados += bytes((a, r, g, b))
    return [(largura, altura, bytes(dados))]


class TrayIcon:
    """Ícone da bandeja com menu (idioma, atalhos, sobre, sair)."""

    def __init__(
        self,
        on_capture: Callable[[], None],
        on_preferences: Callable[[], None],
        on_about: Callable[[], None],
        on_language: Callable[[str], None],
        on_quit: Callable[[], None],
        on_context_menu: Callable[[], None],
    ) -> None:
        self._on_capture = on_capture
        self._on_preferences = on_preferences
        self._on_about = on_about
        self._on_language = on_language
        self._on_quit = on_quit
        self._on_context_menu = on_context_menu
        self._conn: Gio.DBusConnection = obter_conexao()
        self._revisao = 1
        self._watch_id = 0
        self._fechado = False
        self._pixmaps = _gerar_pixmaps()

        self._sni_id = self._conn.register_object(
            SNI_PATH,
            Gio.DBusNodeInfo.new_for_xml(SNI_XML).interfaces[0],
            self._sni_method,
            self._sni_property,
            None,
        )
        self._menu_id = self._conn.register_object(
            MENU_PATH,
            Gio.DBusNodeInfo.new_for_xml(MENU_XML).interfaces[0],
            self._menu_method,
            self._menu_property,
            None,
        )
        self._publicar()

    # ------------------------------------------------------------------ D-Bus

    def _publicar(self) -> None:
        self._watch_id = self._conn.signal_subscribe(
            "org.freedesktop.DBus",
            "org.freedesktop.DBus",
            "NameOwnerChanged",
            "/org/freedesktop/DBus",
            WATCHER_BUS,
            Gio.DBusSignalFlags.NONE,
            self._watcher_changed,
        )
        self._registrar()

    def _watcher_changed(self, _conn, _sender, _path, _iface, _signal, params) -> None:
        _nome, _anterior, atual = params.unpack()
        if atual and not self._fechado:
            self._registrar()

    def _registrar(self) -> None:
        if self._fechado:
            return
        # O host pode consultar o item durante o registro. Não bloqueie a main loop.
        # O caminho associa o item à conexão remetente, inclusive através do proxy Flatpak.
        self._conn.call(
            WATCHER_BUS,
            WATCHER_PATH,
            WATCHER_BUS,
            "RegisterStatusNotifierItem",
            GLib.Variant("(s)", (SNI_PATH,)),
            None,
            Gio.DBusCallFlags.NONE,
            5000,
            None,
            self._registro_concluido,
            None,
        )

    @staticmethod
    def _registro_concluido(conn, result, _data) -> None:
        try:
            conn.call_finish(result)
        except GLib.Error as exc:
            logger.warning("não consegui registrar o ícone na bandeja: %s", exc.message)

    def fechar(self) -> None:
        if self._fechado:
            return
        self._fechado = True
        if self._watch_id:
            self._conn.signal_unsubscribe(self._watch_id)
            self._watch_id = 0
        self._conn.unregister_object(self._menu_id)
        self._conn.unregister_object(self._sni_id)

    # ------------------------------------------------------------------ SNI

    def _sni_property(self, _conn, _sender, _path, _iface, prop):
        if prop == "Category":
            return GLib.Variant("s", "ApplicationStatus")
        if prop == "Id":
            return GLib.Variant("s", "printshot")
        if prop == "Title":
            return GLib.Variant("s", "PrintShot")
        if prop == "Status":
            return GLib.Variant("s", "Active")
        if prop == "WindowId":
            return GLib.Variant("i", 0)
        if prop == "IconName":
            return GLib.Variant("s", "")
        if prop == "IconPixmap":
            return GLib.Variant("a(iiay)", self._pixmaps)
        if prop in ("OverlayIconName", "AttentionIconName", "AttentionMovieName"):
            return GLib.Variant("s", "")
        if prop in ("OverlayIconPixmap", "AttentionIconPixmap"):
            return GLib.Variant("a(iiay)", [])
        if prop == "ToolTip":
            return GLib.Variant("(sa(iiay)ss)", ("", [], "PrintShot", ""))
        if prop == "ItemIsMenu":
            return GLib.Variant("b", False)
        if prop == "Menu":
            return GLib.Variant("o", MENU_PATH)
        return None

    def _sni_method(self, _conn, _sender, _path, _iface, method, _params, invocation):
        if method == "Activate":
            self._on_capture()
        elif method == "ContextMenu":
            self._on_context_menu()
        invocation.return_value(None)

    # ------------------------------------------------------------------ menu

    def _menu_property(self, _conn, _sender, _path, _iface, prop):
        if prop == "Version":
            return GLib.Variant("u", 3)
        if prop == "TextDirection":
            return GLib.Variant("s", "ltr")
        if prop == "Status":
            return GLib.Variant("s", "normal")
        if prop == "IconThemePath":
            return GLib.Variant("as", [])
        return None

    @staticmethod
    def _item(item_id: int, props: dict, filhos: list | None = None) -> GLib.Variant:
        propriedades = {}
        for chave, valor in props.items():
            propriedades[chave] = valor
        # O construtor de GLib.Variant já encapsula cada filho do tipo av em v.
        return GLib.Variant("(ia{sv}av)", (item_id, propriedades, filhos or []))

    def _itens(self) -> dict[int, dict[str, GLib.Variant]]:
        """Mapa id -> propriedades, usado tanto pelo layout quanto por GetGroupProperties."""
        itens: dict[int, dict[str, GLib.Variant]] = {
            0: {"children-display": GLib.Variant("s", "submenu")},
            ITEM_CAPTURAR: {
                "label": GLib.Variant("s", i18n._("Capturar agora")),
                "icon-name": GLib.Variant("s", "camera-photo-symbolic"),
                "enabled": GLib.Variant("b", True),
                "visible": GLib.Variant("b", True),
                "type": GLib.Variant("s", "standard"),
            },
            ITEM_IDIOMA: {
                "label": GLib.Variant("s", i18n._("Idioma")),
                "icon-name": GLib.Variant("s", "preferences-desktop-locale-symbolic"),
                "enabled": GLib.Variant("b", True),
                "visible": GLib.Variant("b", True),
                "children-display": GLib.Variant("s", "submenu"),
            },
            ITEM_CONFIGURACOES: {
                "label": GLib.Variant("s", i18n._("Configurações")),
                "icon-name": GLib.Variant("s", "preferences-system-symbolic"),
                "enabled": GLib.Variant("b", True),
                "visible": GLib.Variant("b", True),
                "type": GLib.Variant("s", "standard"),
            },
            ITEM_SOBRE: {
                "label": GLib.Variant("s", i18n._("Sobre")),
                "icon-name": GLib.Variant("s", "help-about-symbolic"),
                "enabled": GLib.Variant("b", True),
                "visible": GLib.Variant("b", True),
                "type": GLib.Variant("s", "standard"),
            },
            ITEM_SAIR: {
                "label": GLib.Variant("s", i18n._("Sair")),
                "icon-name": GLib.Variant("s", "application-exit-symbolic"),
                "enabled": GLib.Variant("b", True),
                "visible": GLib.Variant("b", True),
                "type": GLib.Variant("s", "standard"),
            },
        }
        for indice, (codigo, nome) in enumerate(i18n.IDIOMAS.items()):
            ativo = codigo == i18n.idioma()
            itens[ITEM_IDIOMA_BASE + indice] = {
                "label": GLib.Variant("s", nome),
                "enabled": GLib.Variant("b", True),
                "visible": GLib.Variant("b", True),
                "type": GLib.Variant("s", "standard"),
                "toggle-type": GLib.Variant("s", "radio"),
                "toggle-state": GLib.Variant("i", 1 if ativo else 0),
            }
        return itens

    def _menu(self, parent: int = 0, depth: int = -1, names: tuple[str, ...] = ()) -> GLib.Variant:
        itens = self._itens()
        children = {
            0: [ITEM_CAPTURAR, ITEM_IDIOMA, ITEM_CONFIGURACOES, ITEM_SOBRE, ITEM_SAIR],
            ITEM_IDIOMA: list(range(ITEM_IDIOMA_BASE, ITEM_IDIOMA_BASE + len(i18n.IDIOMAS))),
        }

        def layout(item_id: int, remaining: int) -> GLib.Variant:
            props = itens[item_id]
            if names:
                props = {key: value for key, value in props.items() if key in names}
            nested = children.get(item_id, []) if remaining != 0 else []
            return self._item(item_id, props, [layout(child, remaining - 1) for child in nested])

        return layout(parent, depth)

    def _menu_method(self, _conn, _sender, _path, _iface, method, params, invocation):
        if method == "GetLayout":
            parent, depth, names = params.unpack()
            if parent not in self._itens():
                invocation.return_dbus_error("org.freedesktop.DBus.Error.InvalidArgs", "Item inexistente")
                return
            invocation.return_value(
                GLib.Variant.new_tuple(GLib.Variant("u", self._revisao), self._menu(parent, depth, tuple(names)))
            )
        elif method == "GetGroupProperties":
            ids, nomes = params.unpack()
            itens = self._itens()
            resultado = []
            for item_id in ids:
                props = itens.get(item_id)
                if props is None:
                    continue
                if nomes:
                    props = {chave: valor for chave, valor in props.items() if chave in nomes}
                resultado.append((item_id, props))
            invocation.return_value(GLib.Variant("(a(ia{sv}))", (resultado,)))
        elif method == "GetProperty":
            item_id, nome = params.unpack()
            valor = self._itens().get(item_id, {}).get(nome)
            if valor is None:
                invocation.return_dbus_error(
                    "org.freedesktop.DBus.Error.InvalidArgs", f"propriedade inexistente: {nome}"
                )
            else:
                invocation.return_value(GLib.Variant("(v)", (valor,)))
        elif method == "Event":
            item, evento, _dados, _timestamp = params.unpack()
            if evento == "clicked":
                self._on_menu_click(item)
            invocation.return_value(None)
        elif method == "EventGroup":
            for item, evento, _dados, _timestamp in params.unpack()[0]:
                if evento == "clicked":
                    self._on_menu_click(item)
            invocation.return_value(GLib.Variant("(ai)", ([],)))
        elif method == "AboutToShow":
            invocation.return_value(GLib.Variant("(b)", (False,)))
        elif method == "AboutToShowGroup":
            ids = params.unpack()[0]
            errors = [item for item in ids if item not in self._itens()]
            invocation.return_value(GLib.Variant("(aiai)", ([], errors)))
        elif method == "AboutToClose":
            invocation.return_value(None)
        else:
            invocation.return_value(None)

    def _on_menu_click(self, item: int) -> None:
        if item == ITEM_CAPTURAR:
            self._on_capture()
        elif item == ITEM_CONFIGURACOES:
            self._on_preferences()
        elif item == ITEM_SOBRE:
            self._on_about()
        elif item == ITEM_SAIR:
            self._on_quit()
        elif ITEM_IDIOMA_BASE <= item < ITEM_IDIOMA_BASE + len(i18n.IDIOMAS):
            codigo = list(i18n.IDIOMAS)[item - ITEM_IDIOMA_BASE]
            i18n.definir_idioma(codigo)
            i18n.salvar_idioma(codigo)
            self._on_language(codigo)

    def atualizar_idioma(self) -> None:
        """Reemite o menu traduzido (usado quando o idioma muda fora do menu)."""
        self._revisao += 1
        self._atualizar_labels()
        self._conn.emit_signal(
            None,
            MENU_PATH,
            MENU_IFACE,
            "LayoutUpdated",
            GLib.Variant("(ui)", (self._revisao, 0)),
        )

    def _atualizar_labels(self) -> None:
        """Avisa o host que os rótulos mudaram (atualiza o menu já aberto)."""
        atualizados = []
        for item_id, props in self._itens().items():
            if item_id == 0:
                continue
            mudancas = {}
            if "label" in props:
                mudancas["label"] = props["label"]
            if "toggle-state" in props:
                mudancas["toggle-state"] = props["toggle-state"]
            if mudancas:
                atualizados.append((item_id, mudancas))
        self._conn.emit_signal(
            None,
            MENU_PATH,
            MENU_IFACE,
            "ItemsPropertiesUpdated",
            GLib.Variant("(a(ia{sv})a(ias))", (atualizados, [])),
        )
