"""Mapeamento de coordenadas da seleção para pixels."""

from __future__ import annotations

Box = tuple[int, int, int, int]


def map_selection(
    selection: tuple[float, float, float, float],
    widget_size: tuple[int, int],
    image_size: tuple[int, int],
) -> Box:
    """Converte uma seleção em coordenadas da janela para pixels da imagem."""
    x, y, w, h = selection
    largura_janela, altura_janela = widget_size
    largura_img, altura_img = image_size
    if largura_janela <= 0 or altura_janela <= 0:
        return 0, 0, 0, 0
    sx = largura_img / largura_janela
    sy = altura_img / altura_janela
    esquerda = max(0, min(largura_img, round(x * sx)))
    topo = max(0, min(altura_img, round(y * sy)))
    direita = max(0, min(largura_img, round((x + w) * sx)))
    baixo = max(0, min(altura_img, round((y + h) * sy)))
    return esquerda, topo, max(0, direita - esquerda), max(0, baixo - topo)


def monitor_box(
    image_size: tuple[int, int],
    monitors: list[tuple[int, int, int, int]],
    index: int,
) -> Box:
    """Caixa (em pixels da imagem) do monitor ``index``.

    ``monitors`` são as geometrias lógicas (x, y, largura, altura) de todos
    os monitores; a imagem do portal cobre a união delas. O fator
    imagem/união absorve o scale-factor do monitor (ex.: 150% ⇒ a lógica
    1920px vira 2880px na imagem), dispensando proporção 1:1.

    Pressupõe escala uniforme entre os monitores — com escalas mistas a
    correspondência lógica→física não é uma única razão e o chamador deve
    tratar esse caso (ver ``app/application.py``).
    """
    largura_img, altura_img = image_size
    completa: Box = (0, 0, largura_img, altura_img)
    if not monitors or not 0 <= index < len(monitors) or largura_img <= 0 or altura_img <= 0:
        return completa
    uniao_x = min(m[0] for m in monitors)
    uniao_y = min(m[1] for m in monitors)
    uniao_w = max(m[0] + m[2] for m in monitors) - uniao_x
    uniao_h = max(m[1] + m[3] for m in monitors) - uniao_y
    if uniao_w <= 0 or uniao_h <= 0:
        return completa
    x, y, w, h = monitors[index]
    return map_selection(
        ((x - uniao_x), (y - uniao_y), w, h),
        (uniao_w, uniao_h),
        (largura_img, altura_img),
    )
