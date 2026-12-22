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

"""Carregamento da imagem da captura (GdkPixbuf, sem dependências extras).

A renderização/exportação em PNG acontece no editor (Cairo, ver
``ui/overlay.py``), por isso este módulo só lê o arquivo do portal.
O recorte para um monitor específico usa ``Pixbuf.new_subpixbuf``
diretamente no chamador, com a caixa calculada em ``services/geometry.py``.
"""

from __future__ import annotations

from pathlib import Path

from printshot._gi import GdkPixbuf


def load_image(path: str | Path) -> GdkPixbuf.Pixbuf:
    """Carrega a imagem recebida do portal."""
    image = GdkPixbuf.Pixbuf.new_from_file(str(path))
    if image is None:
        raise ValueError("Não foi possível carregar a imagem.")
    return image
