"""Modelo e desenho de anotações em coordenadas da imagem."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import cairo

# Espessura/texto são definidos para uma imagem de referência e escalados
# pela largura real da captura (ver ``fator_imagem``): uma captura 4K ganha
# traço 2x mais grosso em pixels, então a proporção traço/imagem — e o que
# se vê no preview reduzido — é a mesma no PNG exportado em tela cheia.
LARGURA_REFERENCIA = 1920.0
ESPESSURA = 3.0
TAMANHO_TEXTO = 22.0
TAMANHO_SETA = 16.0
FATOR_MINIMO = 0.5
FATOR_MAXIMO = 4.0


def fator_imagem(largura_imagem: int) -> float:
    """Fator de escala das anotações para uma imagem da largura dada."""
    if largura_imagem <= 0:
        return 1.0
    return min(FATOR_MAXIMO, max(FATOR_MINIMO, largura_imagem / LARGURA_REFERENCIA))


@dataclass
class Anotacao:
    tipo: str  # 'pen' | 'line' | 'arrow' | 'rect' | 'text'
    cor: tuple[float, float, float, float]
    pontos: list[tuple[float, float]] = field(default_factory=list)
    texto: str = ""


def desenhar_anotacao(cr: cairo.Context, anotacao: Anotacao, fator: float = 1.0) -> None:
    """Desenha uma anotação em coordenadas da imagem.

    ``fator`` vem de ``fator_imagem(largura_da_imagem)`` e deve ser o mesmo
    no preview e na exportação, para o resultado ser fiel ao que se vê.
    """
    if not anotacao.pontos:
        return
    cr.save()
    cr.set_source_rgba(*anotacao.cor)
    cr.set_line_width(ESPESSURA * fator)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)

    if anotacao.tipo == "pen":
        cr.move_to(*anotacao.pontos[0])
        for ponto in anotacao.pontos[1:]:
            cr.line_to(*ponto)
        cr.stroke()
    elif anotacao.tipo == "line":
        if len(anotacao.pontos) >= 2:
            cr.move_to(*anotacao.pontos[0])
            cr.line_to(*anotacao.pontos[-1])
            cr.stroke()
    elif anotacao.tipo == "arrow":
        if len(anotacao.pontos) >= 2:
            x0, y0 = anotacao.pontos[0]
            x1, y1 = anotacao.pontos[-1]
            cr.move_to(x0, y0)
            cr.line_to(x1, y1)
            cr.stroke()
            angulo = math.atan2(y1 - y0, x1 - x0)
            tamanho = TAMANHO_SETA * fator
            for desvio in (math.pi * 5 / 6, -math.pi * 5 / 6):
                cr.move_to(x1, y1)
                cr.line_to(x1 + tamanho * math.cos(angulo + desvio), y1 + tamanho * math.sin(angulo + desvio))
            cr.stroke()
    elif anotacao.tipo == "rect":
        if len(anotacao.pontos) >= 2:
            x0, y0 = anotacao.pontos[0]
            x1, y1 = anotacao.pontos[-1]
            cr.rectangle(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))
            cr.stroke()
    elif anotacao.tipo == "text":
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(TAMANHO_TEXTO * fator)
        cr.move_to(*anotacao.pontos[0])
        cr.show_text(anotacao.texto)

    cr.restore()
