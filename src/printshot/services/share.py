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

"""Compartilhamento de capturas no Imgur.

A API do Imgur exige um Client-ID (gratuito em https://api.imgur.com/oauth2/addclient).
O envio roda em thread separada e devolve o resultado na thread principal.
"""

from __future__ import annotations

import json
import threading
import urllib.request
import uuid
from collections.abc import Callable

from printshot.core import settings
from printshot.core.logger import logger

API = "https://api.imgur.com/3/image"


def client_id() -> str:
    return str(settings.ler("imgur_client_id") or "")


def salvar_client_id(valor: str) -> None:
    settings.definir("imgur_client_id", valor.strip())


def _criar_requisicao(png: bytes, chave: str) -> urllib.request.Request:
    fronteira = f"printshot_{uuid.uuid4().hex}"
    corpo = b"".join(
        [
            f"--{fronteira}\r\n".encode(),
            b'Content-Disposition: form-data; name="image"; filename="printshot.png"\r\n',
            b"Content-Type: image/png\r\n\r\n",
            png,
            b"\r\n",
            f"--{fronteira}--\r\n".encode(),
        ]
    )
    return urllib.request.Request(
        API,
        data=corpo,
        method="POST",
        headers={
            "Authorization": f"Client-ID {chave}",
            "Content-Type": f"multipart/form-data; boundary={fronteira}",
        },
    )


def _enviar(png: bytes, chave: str) -> str:
    with urllib.request.urlopen(_criar_requisicao(png, chave), timeout=30) as resposta:
        dados = json.loads(resposta.read().decode("utf-8"))
    link = dados.get("data", {}).get("link")
    if not dados.get("success") or not isinstance(link, str) or not link:
        raise ValueError("O Imgur não retornou o link da imagem.")
    return link


def enviar_imgur(
    png: bytes,
    chave: str,
    on_ok: Callable[[str], None],
    on_error: Callable[[str], None],
) -> None:
    """Envia a imagem em segundo plano e retorna o resultado à interface."""
    from gi.repository import GLib

    def tarefa() -> None:
        try:
            link = _enviar(png, chave)
            logger.info("imagem enviada: %s", link)
            GLib.idle_add(on_ok, link)
        except Exception as exc:  # noqa: BLE001 - rede/API viram aviso na interface
            logger.error("falha ao enviar para o Imgur: %s", exc)
            GLib.idle_add(on_error, str(exc))

    threading.Thread(target=tarefa, daemon=True).start()
