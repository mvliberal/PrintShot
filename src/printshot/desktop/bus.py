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

"""Conexão única com o barramento de sessão D-Bus.

Captura, atalhos e bandeja conversam com o mesmo portal/host: em vez de
cada um abrir a sua conexão, compartilham esta (criada preguiçosamente,
na thread principal, na primeira utilização).
"""

from __future__ import annotations

from gi.repository import Gio  # noqa: E402

_conexao: Gio.DBusConnection | None = None


def obter_conexao() -> Gio.DBusConnection:
    global _conexao
    if _conexao is None:
        _conexao = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    return _conexao
