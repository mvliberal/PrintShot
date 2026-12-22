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

"""Cópia para a área de transferência, sem bloquear a interface.

No Wayland o conteúdo do clipboard some quando o app que o definiu fecha,
então preferimos o wl-copy (que mantém um daemon). Como ele é um processo
externo, a cópia roda em thread separada e o resultado volta ao loop
principal via ``GLib.idle_add``; sem wl-copy (ou se ele falhar), usamos o
clipboard do próprio GDK, já na thread principal.
"""

from __future__ import annotations

import shutil
import subprocess
import threading
from collections.abc import Callable

from printshot._gi import Gdk, GLib
from printshot.core.logger import logger

Callback = Callable[[bool], None]


def _tentar_wl_copy(comando_extra: list[str], dados: bytes) -> bool:
    """Executa o wl-copy (bloqueante — chamar só de thread dedicada)."""
    programa = shutil.which("wl-copy")
    if not programa:
        return False
    try:
        subprocess.run([programa, *comando_extra], input=dados, check=True, timeout=5)
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("wl-copy falhou (%s); usando o clipboard do GDK", exc)
        return False
    return True


def _copiar_gdk_png(png: bytes) -> bool:
    display = Gdk.Display.get_default()
    if display is None:
        return False
    provider = Gdk.ContentProvider.new_for_bytes("image/png", GLib.Bytes.new(png))
    return bool(display.get_clipboard().set_content(provider))


def _copiar_gdk_texto(texto: str) -> bool:
    display = Gdk.Display.get_default()
    if display is None:
        return False
    provider = Gdk.ContentProvider.new_for_bytes("text/plain;charset=utf-8", GLib.Bytes.new(texto.encode()))
    return bool(display.get_clipboard().set_content(provider))


def _copiar_async(comando_extra: list[str], dados: bytes, fallback_gdk: Callable[[], bool], on_done: Callback) -> None:
    def concluir(ok: bool) -> bool:
        on_done(ok)
        return GLib.SOURCE_REMOVE

    def via_gdk() -> bool:
        return concluir(fallback_gdk())

    def tarefa() -> None:
        if _tentar_wl_copy(comando_extra, dados):
            GLib.idle_add(concluir, True)
        else:
            GLib.idle_add(via_gdk)

    threading.Thread(target=tarefa, daemon=True).start()


def copiar_png_async(png: bytes, on_done: Callback) -> None:
    """Copia o PNG em segundo plano; ``on_done`` roda na thread principal."""
    _copiar_async(["--type", "image/png"], png, lambda: _copiar_gdk_png(png), on_done)


def copiar_texto_async(texto: str, on_done: Callback) -> None:
    """Copia texto em segundo plano; ``on_done`` roda na thread principal."""
    _copiar_async([], texto.encode(), lambda: _copiar_gdk_texto(texto), on_done)
