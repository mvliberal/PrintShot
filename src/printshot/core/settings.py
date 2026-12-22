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

"""Configuração única do PrintShot (`config.json` em XDG_CONFIG_HOME).

Todos os módulos leem/escrevem por aqui: idioma, modo de captura,
Client-ID do Imgur e atalhos preferidos moram no mesmo arquivo.

A escrita é mesclada (read-modify-write serializado por lock) e atômica:
o JSON vai para um arquivo temporário no mesmo diretório e é movido com
``os.replace``, então uma queda no meio nunca corrompe o arquivo nem
perde chaves escritas por outros módulos.
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
from contextlib import suppress
from pathlib import Path

from gi.repository import GLib  # noqa: E402

MODO_PADRAO = "portal"
MODOS_CAPTURA = ("portal", "overlay")

_lock = threading.Lock()


def caminho_config() -> Path:
    return Path(GLib.get_user_config_dir()) / "printshot" / "config.json"


def _ler_dados() -> dict:
    try:
        dados = json.loads(caminho_config().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return dados if isinstance(dados, dict) else {}


def ler(chave: str, padrao=None):
    """Lê uma chave da configuração (``padrao`` se ausente/ilegível)."""
    return _ler_dados().get(chave, padrao)


def gravar(atualizacoes: dict) -> None:
    """Mescla ``atualizacoes`` ao config.json existente, de forma atômica."""
    with _lock:
        caminho = caminho_config()
        caminho.parent.mkdir(parents=True, exist_ok=True)
        dados = _ler_dados()
        dados.update(atualizacoes)
        fd, temporario = tempfile.mkstemp(dir=caminho.parent, prefix=".config-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as arquivo:
                json.dump(dados, arquivo, ensure_ascii=False, indent=2)
                arquivo.flush()
                os.fsync(arquivo.fileno())
            os.replace(temporario, caminho)
        except BaseException:
            with suppress(OSError):
                os.unlink(temporario)
            raise


def definir(chave: str, valor) -> None:
    gravar({chave: valor})


def modo_captura() -> str:
    modo = str(ler("capture_mode", MODO_PADRAO))
    return modo if modo in MODOS_CAPTURA else MODO_PADRAO
