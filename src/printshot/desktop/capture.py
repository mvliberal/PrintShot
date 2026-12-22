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

"""Captura de tela via XDG Desktop Portal (funciona em Wayland e X11)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from gi.repository import Gio, GLib  # noqa: E402

from printshot.desktop.portal import PortalBase  # noqa: E402

SCREENSHOT_IFACE = "org.freedesktop.portal.Screenshot"

# sem resposta do portal nesse prazo, a captura é abandonada (e o chamador
# avisado) em vez de esperar para sempre
TIMEOUT_CAPTURA_SEGUNDOS = 120


class ScreenshotPortal(PortalBase):
    """Chama org.freedesktop.portal.Screenshot de forma assíncrona.

    O portal (e não o app) captura a tela; isso é o caminho suportado no
    Wayland, onde um app não pode ler o framebuffer diretamente.
    """

    def __init__(self) -> None:
        super().__init__()
        self._interativo = False
        self._caminho_atual: str | None = None

    def capture(
        self,
        on_done: Callable[[Path], None],
        on_error: Callable[..., None],
        interactive: bool = False,
    ) -> None:
        self._interativo = interactive
        token = self._token("cap")
        caminho = self._caminho("request", token)
        self._caminho_atual = caminho

        def ao_responder(codigo: int, resultados: dict) -> None:
            self._caminho_atual = None
            self._tratar_resposta(codigo, resultados, on_done, on_error)

        def ao_expirar() -> None:
            atual, self._caminho_atual = self._caminho_atual, None
            if atual is not None:
                self._remover_inscricao(atual)
            on_error(f"o portal não respondeu em {TIMEOUT_CAPTURA_SEGUNDOS}s", False)

        # Inscreve antes de chamar, para não perder a resposta (padrão do portal).
        self._registrar_resposta(caminho, ao_responder)
        self._armar_timeout(TIMEOUT_CAPTURA_SEGUNDOS, ao_expirar)

        options = {
            "handle_token": GLib.Variant("s", token),
            "interactive": GLib.Variant("b", interactive),
            "modal": GLib.Variant("b", True),
        }
        self._chamar(
            SCREENSHOT_IFACE,
            "Screenshot",
            GLib.Variant("(sa{sv})", ("", options)),
            on_error,
            self._on_call_done,
        )

    def _on_call_done(self, conn: Gio.DBusConnection, result: Gio.AsyncResult, on_error: Callable[[str], None]) -> None:
        try:
            conn.call_finish(result)
        except GLib.Error as exc:
            self._cancelar_timeout()
            if self._caminho_atual is not None:
                self._remover_inscricao(self._caminho_atual)
                self._caminho_atual = None
            on_error(exc.message)

    def _tratar_resposta(
        self,
        code: int,
        results: dict,
        on_done: Callable[[Path], None],
        on_error: Callable[..., None],
    ) -> None:
        if code == 1 or (code == 2 and self._interativo):
            # na UI interativa do GNOME, cancelar retorna 2 ("nenhum arquivo")
            on_error("captura cancelada pelo usuário", True)
            return
        if code != 0:
            on_error(f"o portal recusou a captura (código {code})")
            return
        uri = results.get("uri")
        if not uri:
            on_error("o portal não retornou a imagem")
            return
        caminho = Gio.File.new_for_uri(uri).get_path()
        if not caminho:
            on_error(f"não consegui acessar o arquivo capturado ({uri})")
            return
        on_done(Path(caminho))
