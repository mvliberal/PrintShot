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

"""Base comum das chamadas aos portais XDG (Screenshot, GlobalShortcuts).

Centraliza o que era duplicado: caminho do objeto Request a partir do
nome único da conexão, assinatura da resposta *antes* da chamada (para
não perder o sinal), limpeza da inscrição e um timeout opcional — sem
timeout, um portal que nunca responde deixaria o chamador esperando
para sempre (ex.: o ``_busy`` do aplicativo nunca liberaria).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable

from gi.repository import Gio, GLib  # noqa: E402

from printshot.desktop.bus import obter_conexao  # noqa: E402

PORTAL_BUS = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
REQUEST_IFACE = "org.freedesktop.portal.Request"

CallbackResposta = Callable[[int, dict], None]


class PortalBase:
    def __init__(self) -> None:
        self._conn: Gio.DBusConnection = obter_conexao()
        self._subs: dict[str, int] = {}
        self._timeout_id: int | None = None

    # ---------------------------------------------------------- caminhos/tokens

    def _token(self, prefixo: str) -> str:
        return f"printshot_{prefixo}_{uuid.uuid4().hex}"

    def _caminho(self, tipo: str, token: str) -> str:
        nome = self._conn.get_unique_name()
        if nome is None:
            raise RuntimeError("A conexão D-Bus não possui nome único.")
        remetente = nome[1:].replace(".", "_")
        return f"{PORTAL_PATH}/{tipo}/{remetente}/{token}"

    # ---------------------------------------------------------- resposta/timeout

    def _registrar_resposta(self, caminho: str, callback: CallbackResposta) -> None:
        self._subs[caminho] = self._conn.signal_subscribe(
            PORTAL_BUS,
            REQUEST_IFACE,
            "Response",
            caminho,
            None,
            Gio.DBusSignalFlags.NONE,
            self._on_response,
            callback,
        )

    def _remover_inscricao(self, caminho: str) -> None:
        sub = self._subs.pop(caminho, None)
        if sub is not None:
            self._conn.signal_unsubscribe(sub)

    def _on_response(self, conn, _sender, caminho, _iface, _sinal, params, callback) -> None:
        self._remover_inscricao(caminho)
        self._cancelar_timeout()
        codigo, resultados = params.unpack()
        callback(codigo, resultados)

    def _armar_timeout(self, segundos: int, ao_expirar: Callable[[], None]) -> None:
        self._cancelar_timeout()
        self._timeout_id = GLib.timeout_add_seconds(segundos, self._expirar_timeout, ao_expirar)

    def _expirar_timeout(self, ao_expirar: Callable[[], None]) -> bool:
        self._timeout_id = None
        ao_expirar()
        return GLib.SOURCE_REMOVE

    def _cancelar_timeout(self) -> None:
        if self._timeout_id is not None:
            GLib.source_remove(self._timeout_id)
            self._timeout_id = None

    # ---------------------------------------------------------- chamada

    def _chamar(self, interface: str, metodo: str, params: GLib.Variant, dados, ao_concluir) -> None:
        self._conn.call(
            PORTAL_BUS,
            PORTAL_PATH,
            interface,
            metodo,
            params,
            GLib.VariantType.new("(o)"),
            Gio.DBusCallFlags.NONE,
            -1,
            None,
            ao_concluir,
            dados,
        )
