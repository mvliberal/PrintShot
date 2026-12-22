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

"""Atalhos globais via portal GlobalShortcuts.

No Wayland (e dentro do sandbox Flatpak) um app não pode capturar teclas
globais por conta própria. O portal GlobalShortcuts resolve isso: o desktop
mostra o diálogo de configuração e entrega os eventos "Activated" ao app.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

from gi.repository import Gio, GLib  # noqa: E402

from printshot.core import settings
from printshot.core.i18n import _
from printshot.core.logger import logger
from printshot.desktop.portal import PORTAL_BUS, PORTAL_PATH, PortalBase

ATALHOS_IFACE = "org.freedesktop.portal.GlobalShortcuts"

# id -> (descrição, gatilho preferido)
ATALHOS = {
    "captura-1": ("PrintShot – captura", "Home"),
    "captura-2": ("PrintShot – captura (alternativa)", "Print"),
}


def _caminho_legado() -> Path:
    """Arquivo antigo dos atalhos (migrado para o config.json na 1ª gravação)."""
    return Path(GLib.get_user_config_dir()) / "printshot" / "atalhos.json"


def _ler_legado() -> dict:
    try:
        dados = json.loads(_caminho_legado().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return dados if isinstance(dados, dict) else {}


def carregar_preferidos() -> dict[str, str]:
    atuais = settings.ler("atalhos")
    atuais = atuais if isinstance(atuais, dict) else {}
    legado = _ler_legado()
    return {chave: str(atuais.get(chave) or legado.get(chave) or padrao[1]) for chave, padrao in ATALHOS.items()}


def salvar_preferidos(gatilhos: dict[str, str]) -> None:
    settings.gravar({"atalhos": dict(gatilhos)})
    # a migração concluiu: o arquivo legado não é mais lido
    with suppress(OSError):
        _caminho_legado().unlink(missing_ok=True)


class AtalhosGlobais(PortalBase):
    """Dono da sessão do portal GlobalShortcuts com os atalhos do PrintShot."""

    def __init__(self, on_activated: Callable[[str, str | None], None]) -> None:
        super().__init__()
        self._on_activated = on_activated
        self._session: str | None = None
        self._iniciado = False
        self._gatilhos = carregar_preferidos()
        self._descricoes: dict[str, str] = {}
        self.on_atualizado: Callable[[], None] | None = None
        self._conn.signal_subscribe(
            PORTAL_BUS,
            ATALHOS_IFACE,
            "Activated",
            PORTAL_PATH,
            None,
            Gio.DBusSignalFlags.NONE,
            self._on_activated_signal,
        )

    # ------------------------------------------------------------------ estado

    @property
    def gatilhos(self) -> dict[str, str]:
        return dict(self._gatilhos)

    @property
    def descricoes(self) -> dict[str, str]:
        return dict(self._descricoes)

    # ------------------------------------------------------------------ D-Bus

    def iniciar(self) -> None:
        """Cria a sessão do portal (idempotente)."""
        if self._iniciado:
            return
        self._iniciado = True
        token_pedido = self._token("req")
        token_sessao = self._token("ses")
        caminho = self._caminho("request", token_pedido)
        self._registrar_resposta(caminho, self._on_sessao)
        opcoes = {
            "handle_token": GLib.Variant("s", token_pedido),
            "session_handle_token": GLib.Variant("s", token_sessao),
        }
        self._chamar(
            ATALHOS_IFACE,
            "CreateSession",
            GLib.Variant("(a{sv})", (opcoes,)),
            ("CreateSession", caminho),
            self._on_call_done,
        )

    def vincular(self) -> None:
        """Pede ao desktop para (re)configurar os atalhos."""
        if self._session is None:
            self.iniciar()
            return
        token = self._token("bind")
        caminho = self._caminho("request", token)
        self._registrar_resposta(caminho, self._on_vinculado)
        lista = []
        for chave, (descricao, padrao) in ATALHOS.items():
            info = {
                "description": GLib.Variant("s", _(descricao)),
                "preferred_trigger": GLib.Variant("s", self._gatilhos.get(chave, padrao)),
            }
            lista.append((chave, info))
        opcoes = {"handle_token": GLib.Variant("s", token)}
        self._chamar(
            ATALHOS_IFACE,
            "BindShortcuts",
            GLib.Variant("(oa(sa{sv})sa{sv})", (self._session, lista, "", opcoes)),
            ("BindShortcuts", caminho),
            self._on_call_done,
        )

    def _on_call_done(self, conn, result, data) -> None:
        try:
            conn.call_finish(result)
        except GLib.Error as exc:
            metodo, caminho = data
            sub = self._subs.pop(caminho, None)
            if sub is not None:
                conn.signal_unsubscribe(sub)
            if metodo == "CreateSession":
                self._iniciado = False
            logger.warning("portal de atalhos: %s", exc.message)

    # ------------------------------------------------------------------ respostas

    def _on_sessao(self, codigo: int, resultados: dict) -> None:
        if codigo != 0:
            self._iniciado = False
            logger.warning("não consegui criar a sessão de atalhos (código %s)", codigo)
            return
        self._session = resultados.get("session_handle")
        if not self._session:
            self._iniciado = False
            logger.warning("o portal não retornou a sessão de atalhos")
            return
        self.vincular()

    def configurar(self) -> None:
        """Abre o diálogo do GNOME para editar os atalhos já vinculados."""
        if self._session is None:
            self.iniciar()
            return
        self._conn.call(
            PORTAL_BUS,
            PORTAL_PATH,
            ATALHOS_IFACE,
            "ConfigureShortcuts",
            GLib.Variant("(osa{sv})", (self._session, "", {})),
            None,
            Gio.DBusCallFlags.NONE,
            -1,
            None,
            self._on_configurado,
            None,
        )

    def _on_configurado(self, conn, result, _data) -> None:
        try:
            conn.call_finish(result)
        except GLib.Error as exc:
            logger.warning("não consegui abrir a configuração de atalhos: %s", exc.message)
            return
        self.listar()

    def listar(self) -> None:
        """Relê os atalhos vinculados (as descrições podem ter mudado)."""
        if self._session is None:
            return
        self._conn.call(
            PORTAL_BUS,
            PORTAL_PATH,
            ATALHOS_IFACE,
            "ListShortcuts",
            GLib.Variant("(o)", (self._session,)),
            GLib.VariantType.new("(a(sa{sv}))"),
            Gio.DBusCallFlags.NONE,
            -1,
            None,
            self._on_listadas,
            None,
        )

    def _on_listadas(self, conn, result, _data) -> None:
        try:
            retorno = conn.call_finish(result)
        except GLib.Error as exc:
            logger.warning("não consegui listar os atalhos: %s", exc.message)
            return
        atalhos = retorno.unpack()[0]
        self._descricoes = {chave: info.get("trigger_description", "") for chave, info in atalhos}
        if self.on_atualizado is not None:
            self.on_atualizado()

    def _on_vinculado(self, codigo: int, resultados: dict) -> None:
        if codigo != 0:
            logger.warning("não consegui vincular os atalhos (código %s)", codigo)
            return
        self._descricoes = {}
        for chave, info in resultados.get("shortcuts", []):
            descricao = info.get("trigger_description") or self._gatilhos.get(chave, "")
            self._descricoes[chave] = descricao
        logger.info("atalhos vinculados: %s", self._descricoes)
        if self.on_atualizado is not None:
            self.on_atualizado()

    def _on_activated_signal(self, _conn, _sender, _caminho, _iface, _sinal, params) -> None:
        sessao, atalho, _timestamp, opcoes = params.unpack()
        if sessao == self._session:
            token = opcoes.get("activation_token")
            self._on_activated(atalho, str(token) if token else None)
