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

"""Elementos de desenho do editor que não dependem do estado do widget.

Badge com as dimensões da seleção, dica inicial e lupa de zoom —
funções puras de Cairo sobre a imagem/cursor recebidos, o que as torna
testáveis sem abrir nenhuma janela (ver ``ui/overlay.py`` para o uso).
"""

from __future__ import annotations

import math

import cairo

from printshot._gi import Gdk, GdkPixbuf


def desenhar_badge(
    cr: cairo.Context,
    texto: str,
    x: float,
    y: float,
    largura_janela: int,
    altura_janela: int,
    acima: bool = True,
) -> None:
    """Desenha uma etiqueta pequena ancorada num ponto, acima ou abaixo."""
    cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(12)
    _xb, _yb, tw, th, _xa, _ya = cr.text_extents(texto)
    px = min(max(8.0, x - tw / 2), largura_janela - tw - 16)
    if acima:
        py = y - th - 14 if y - th - 14 > 8 else y + 8
    else:
        py = y + 10 if y + th + 18 < altura_janela else y - th - 14
    cr.set_source_rgba(0.0, 0.0, 0.0, 0.80)
    cr.rectangle(px, py, tw + 16, th + 10)
    cr.fill()
    cr.set_source_rgba(1, 1, 1, 1)
    cr.move_to(px + 8, py + th + 4)
    cr.show_text(texto)


def desenhar_dica(cr: cairo.Context, largura: int, altura: int, texto: str) -> None:
    cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(14)
    _xb, _yb, tw, th, _xa, _ya = cr.text_extents(texto)
    px = (largura - tw) / 2
    py = altura - 56
    cr.set_source_rgba(0.0, 0.0, 0.0, 0.6)
    cr.rectangle(px - 16, py - 8, tw + 32, th + 18)
    cr.fill()
    cr.set_source_rgba(1, 1, 1, 0.95)
    cr.move_to(px, py + th)
    cr.show_text(texto)


def desenhar_lupa(
    cr: cairo.Context,
    largura: int,
    altura: int,
    imagem: GdkPixbuf.Pixbuf,
    cursor: tuple[float, float],
) -> None:
    mx, my = cursor
    if not (0 <= mx <= largura and 0 <= my <= altura):
        return
    iw, ih = imagem.get_width(), imagem.get_height()
    raio, zoom = 60.0, 5.0
    cx, cy = mx + 130, my + 130
    if cx + raio > largura:
        cx = mx - 130
    if cy + raio > altura:
        cy = my - 130

    cr.save()
    cr.arc(cx, cy, raio, 0, 2 * math.pi)
    cr.clip()
    cr.set_source_rgba(0.08, 0.08, 0.08, 1.0)
    cr.paint()
    cr.translate(cx - mx * zoom, cy - my * zoom)
    cr.scale(zoom * largura / iw, zoom * altura / ih)
    Gdk.cairo_set_source_pixbuf(cr, imagem, 0, 0)
    cr.paint()
    cr.restore()

    cr.set_source_rgba(1, 1, 1, 0.8)
    cr.set_line_width(1.5)
    cr.arc(cx, cy, raio, 0, 2 * math.pi)
    cr.stroke()
    cr.set_line_width(1)
    cr.move_to(cx - 8, cy)
    cr.line_to(cx + 8, cy)
    cr.move_to(cx, cy - 8)
    cr.line_to(cx, cy + 8)
    cr.stroke()
