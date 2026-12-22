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

"""Resolução de caminhos XDG (funciona dentro do sandbox Flatpak)."""

from __future__ import annotations

import os
import time
from pathlib import Path

from gi.repository import GLib  # noqa: E402


def pictures_dir() -> Path:
    """Descobre a pasta de imagens mesmo dentro do sandbox do Flatpak.

    No sandbox o ~/.config/user-dirs.dirs não é visível, então o GLib pode não
    saber o caminho real. Tentamos as fontes em ordem e usamos a primeira que
    existir de fato.
    """
    candidatos: list[Path] = []
    env = os.environ.get("XDG_PICTURES_DIR")
    if env:
        candidatos.append(Path(env))
    especial = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
    if especial:
        candidatos.append(Path(especial))
    candidatos.append(Path.home() / "Imagens")
    candidatos.append(Path.home() / "Pictures")
    for candidato in candidatos:
        if candidato.is_dir():
            return candidato
    return Path.home() / "Pictures"


def resolve_output_path(output: str | None) -> Path:
    """Decide onde salvar: arquivo explícito, pasta existente ou pasta padrão."""
    nome = time.strftime("printshot_%Y-%m-%d_%H-%M-%S.png")
    if not output:
        return pictures_dir() / "Screenshots" / nome
    destino = Path(output).expanduser()
    if destino.is_dir() or output.endswith("/"):
        return destino / nome
    if destino.suffix.lower() == ".png":
        return destino
    return destino / nome
