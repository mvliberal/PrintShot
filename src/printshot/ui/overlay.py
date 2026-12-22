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

"""Editor de captura do PrintShot: seleção da região + anotação."""

from __future__ import annotations

import io
import math
import os
from collections.abc import Callable
from pathlib import Path

import cairo

from printshot._gi import Adw, Gdk, GdkPixbuf, GLib, Gtk
from printshot.core.i18n import _
from printshot.core.logger import logger
from printshot.services.annotations import Anotacao, desenhar_anotacao, fator_imagem
from printshot.services.geometry import Box, map_selection
from printshot.ui.drawing import desenhar_badge, desenhar_dica, desenhar_lupa

COR_SELECAO = (0.20, 0.65, 1.0)
COR_DIM = (0.0, 0.0, 0.0, 0.45)


CSS = b"""
.toolbar {
    background: rgba(28, 28, 32, 0.92);
    border-radius: 12px;
    padding: 6px;
    box-shadow: 0 2px 10px rgba(0, 0, 0, 0.45);
}
.toolbar button, .toolbar togglebutton {
    color: #ffffff;
    background: transparent;
    border: none;
    box-shadow: none;
    min-width: 28px;
    min-height: 28px;
    padding: 2px;
}
.toolbar button:hover, .toolbar togglebutton:hover {
    background: rgba(255, 255, 255, 0.14);
}
.toolbar togglebutton:checked {
    background: rgba(90, 176, 255, 0.40);
}
"""

# o provider é instalado uma única vez por processo (e mantido vivo aqui);
# sem isso cada captura empilhava uma cópia idêntica no display
_css_provider: Gtk.CssProvider | None = None


# ---------------------------------------------------------------------------
# Modelo e desenho das anotações
# ---------------------------------------------------------------------------


FERRAMENTAS = [
    ("pen", "Caneta", "Desenhar à mão livre"),
    ("line", "Linha", "Linha reta"),
    ("arrow", "Seta", "Seta"),
    ("rect", "Quadrado", "Retângulo"),
    ("text", "Texto", "Caixa de texto: clique onde quiser escrever"),
]

DIR_ICONES = Path(__file__).parent.parent / "resources" / "icons"

ICONES_FERRAMENTA = {
    "pen": "pencil-simple",
    "line": "line-segment",
    "arrow": "arrow-up-right",
    "rect": "rectangle",
    "text": "text-t",
}


def carregar_icone(nome: str, tamanho: int = 18) -> Gtk.Widget:
    """Carrega um SVG (Phosphor) pintado de branco, no tamanho pedido."""
    try:
        svg = (DIR_ICONES / f"{nome}.svg").read_bytes().replace(b"currentColor", b"#ffffff")
        loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
        loader.set_size(tamanho, tamanho)
        loader.write(svg)
        loader.close()
        pixbuf = loader.get_pixbuf()
        if pixbuf is None:
            raise OSError("O ícone não contém pixels.")
        _ok, png = pixbuf.save_to_bufferv("png", [], [])
        textura = Gdk.Texture.new_from_bytes(GLib.Bytes.new(bytes(png)))
        imagem = Gtk.Image.new_from_paintable(textura)
        imagem.set_size_request(tamanho, tamanho)
        return imagem
    except (GLib.Error, OSError):
        # fallback neutro: área vazia do mesmo tamanho mantém o alinhamento
        area = Gtk.DrawingArea()
        area.set_content_width(tamanho)
        area.set_content_height(tamanho)
        return area


# ---------------------------------------------------------------------------
# Overlay único: seleciona a região e anota
# ---------------------------------------------------------------------------


class EditorOverlay(Adw.ApplicationWindow):
    """Janela que seleciona a região (opcional) e anota a captura."""

    def __init__(
        self,
        image: GdkPixbuf.Pixbuf,
        on_copy: Callable[[bytes], None],
        on_save: Callable[[bytes], None],
        on_share: Callable[[bytes], None],
        on_close: Callable[[], None],
        app: Adw.Application,
        selecionar: bool = False,
        monitor: Gdk.Monitor | None = None,
    ) -> None:
        super().__init__(application=app)
        self._monitor = monitor
        self._image = image
        self._iw = image.get_width()
        self._ih = image.get_height()
        self._on_copy = on_copy
        self._on_save = on_save
        self._on_share = on_share
        self._on_close = on_close
        self._enviando = False

        # seleção de região
        self._selecionar = selecionar
        self._modo_selecao = selecionar
        self._inicio: tuple[float, float] | None = None
        self._arrastando = False
        self._selecao_widget: tuple[float, float, float, float] | None = None
        self._selecao_img: Box | None = None
        self._cursor = (0.0, 0.0)

        # anotações
        self._anotacoes: list[Anotacao] = []
        self._refeitas: list[Anotacao] = []
        self._atual: Anotacao | None = None
        self._ferramenta = "pen"
        self._cor: tuple[float, float, float, float] = (1.0, 0.23, 0.19, 1.0)
        self._debug_salvo = False
        self._debug_agendado = False
        self._botoes_ferramenta: dict[str, Gtk.ToggleButton] = {}

        self.set_title("PrintShot")
        self.set_resizable(False)
        if not selecionar:
            escala = min(1.0, 1400 / self._iw, 900 / self._ih)
            self.set_default_size(max(320, round(self._iw * escala) + 56), max(200, round(self._ih * escala)))

        area = Gtk.DrawingArea()
        area.set_draw_func(self._draw)
        area.set_hexpand(True)
        area.set_vexpand(True)
        area.set_focusable(True)
        self._area = area

        self._barra = self._criar_barra()
        self._barra.set_visible(not selecionar)

        if selecionar:
            # tela cheia: a barra flutua sobre a captura, à direita
            self._barra.set_halign(Gtk.Align.END)
            self._barra.set_valign(Gtk.Align.CENTER)
            self._barra.set_margin_end(14)
            sobreposicao = Gtk.Overlay()
            sobreposicao.set_child(area)
            sobreposicao.add_overlay(self._barra)
            self.set_content(sobreposicao)
        else:
            # janela de anotação: a barra fica FORA da imagem, à direita
            self._barra.set_halign(Gtk.Align.CENTER)
            self._barra.set_valign(Gtk.Align.START)
            self._barra.set_margin_start(8)
            self._barra.set_margin_top(8)
            caixa = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            caixa.append(area)
            caixa.append(self._barra)
            self.set_content(caixa)

        self._aplicar_css()
        self._instalar_eventos()
        self.connect("close-request", self._on_close_request)
        if selecionar:
            self.set_decorated(False)
            # a imagem já vem recortada para este monitor (modo direto);
            # tela cheia nele mantém seleção↔pixels na mesma razão
            if self._monitor is not None:
                self.fullscreen_on_monitor(self._monitor)
            else:
                self.fullscreen()
        self.present()
        area.grab_focus()

    # ------------------------------------------------------------------ UI

    def _aplicar_css(self) -> None:
        global _css_provider
        if _css_provider is not None:
            return
        display = Gdk.Display.get_default()
        if display is None:
            return
        _css_provider = Gtk.CssProvider()
        _css_provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_display(display, _css_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def _criar_barra(self) -> Gtk.Box:
        barra = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        barra.add_css_class("toolbar")

        grupo: Gtk.ToggleButton | None = None
        for nome, rotulo, dica in FERRAMENTAS:
            botao = Gtk.ToggleButton(child=carregar_icone(ICONES_FERRAMENTA[nome]))
            botao.set_tooltip_text(f"{_(rotulo)} – {_(dica)}")
            botao.update_property([Gtk.AccessibleProperty.LABEL], [_(rotulo)])
            if grupo is None:
                grupo = botao
                botao.set_active(True)
            else:
                botao.set_group(grupo)
            botao.connect("toggled", self._on_ferramenta, nome)
            barra.append(botao)
            self._botoes_ferramenta[nome] = botao

        barra.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))

        cor = Gtk.ColorButton()
        rgba = Gdk.RGBA()
        rgba.parse("#ff3b30")
        cor.set_rgba(rgba)
        cor.set_tooltip_text(_("Cor da anotação"))
        cor.connect("color-set", self._on_cor)
        barra.append(cor)

        barra.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))

        self._desfazer = self._botao("arrow-counter-clockwise", _("Desfazer (Ctrl+Z)"), self._undo)
        self._desfazer.set_sensitive(False)
        barra.append(self._desfazer)

        self._refazer = self._botao("arrow-clockwise", _("Refazer (Ctrl+Shift+Z)"), self._redo)
        self._refazer.set_sensitive(False)
        barra.append(self._refazer)

        barra.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))

        barra.append(self._botao("upload-simple", _("Compartilhar no Imgur"), self._compartilhar))
        barra.append(self._botao("copy", _("Copiar (Ctrl+C)"), self._copiar))
        barra.append(self._botao("floppy-disk", _("Salvar (Ctrl+S)"), self._salvar))
        barra.append(self._botao("x", _("Fechar (Esc)"), self._fechar))
        return barra

    @staticmethod
    def _botao(icone: str, dica: str, acao: Callable[[], None]) -> Gtk.Button:
        botao = Gtk.Button(child=carregar_icone(icone))
        botao.set_tooltip_text(dica)
        botao.connect("clicked", lambda *_: acao())
        return botao

    def _instalar_eventos(self) -> None:
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self._on_motion)
        self._area.add_controller(motion)

        clique = Gtk.GestureClick()
        clique.set_button(1)
        clique.connect("pressed", self._on_pressed)
        clique.connect("released", self._on_released)
        self._area.add_controller(clique)

        arrasto = Gtk.GestureDrag()
        arrasto.connect("drag-begin", self._on_drag_begin)
        arrasto.connect("drag-update", self._on_drag_update)
        arrasto.connect("drag-end", self._on_drag_end)
        self._area.add_controller(arrasto)

        direito = Gtk.GestureClick()
        direito.set_button(3)
        direito.connect("pressed", self._on_right_click)
        self._area.add_controller(direito)

        tecla = Gtk.EventControllerKey()
        tecla.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        tecla.connect("key-pressed", self._on_key)
        self.add_controller(tecla)

    # ------------------------------------------------------------------ coordenadas

    def _para_imagem(self, x: float, y: float) -> tuple[float, float]:
        largura = self._area.get_width() or 1
        altura = self._area.get_height() or 1
        return x * self._iw / largura, y * self._ih / altura

    @staticmethod
    def _rect_from(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float, float, float]:
        x0, y0 = a
        x1, y1 = b
        return min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)

    # ------------------------------------------------------------------ eventos

    def _on_pressed(self, _gesto: Gtk.GestureClick, _n: int, x: float, y: float) -> None:
        if self._modo_selecao:
            return
        if self._selecao_img and not self._dentro_da_selecao(x, y):
            # fora da região recortada a anotação seria cortada na exportação
            return
        if self._ferramenta == "text":
            self._abrir_texto(x, y)
            return
        ponto = self._para_imagem(x, y)
        self._atual = Anotacao(self._ferramenta, self._cor, [ponto])

    def _on_drag_begin(self, _gesto: Gtk.GestureDrag, x: float, y: float) -> None:
        if not self._modo_selecao:
            return
        self._inicio = (x, y)
        self._arrastando = True
        self._selecao_widget = (x, y, 0, 0)
        self._area.queue_draw()

    def _on_drag_update(self, _gesto: Gtk.GestureDrag, offset_x: float, offset_y: float) -> None:
        if not self._modo_selecao or self._inicio is None:
            return
        x = self._inicio[0] + offset_x
        y = self._inicio[1] + offset_y
        self._cursor = (x, y)
        self._selecao_widget = self._rect_from(self._inicio, (x, y))
        self._area.queue_draw()

    def _on_drag_end(self, _gesto: Gtk.GestureDrag, offset_x: float, offset_y: float) -> None:
        if not self._modo_selecao or self._inicio is None:
            return
        x = self._inicio[0] + offset_x
        y = self._inicio[1] + offset_y
        self._arrastando = False
        selecao = self._rect_from(self._inicio, (x, y))
        if selecao[2] >= 4 and selecao[3] >= 4:
            self._selecao_widget = selecao
            self._selecao_img = map_selection(
                selecao,
                (self._area.get_width(), self._area.get_height()),
                (self._iw, self._ih),
            )
            if self._selecao_img[2] > 0 and self._selecao_img[3] > 0:
                self._modo_selecao = False
                self._barra.set_visible(True)
        else:
            self._selecao_widget = None
        self._area.queue_draw()

    def _on_motion(self, _ctrl: Gtk.EventControllerMotion, x: float, y: float) -> None:
        self._cursor = (x, y)
        if self._modo_selecao:
            if self._arrastando and self._inicio is not None:
                self._selecao_widget = self._rect_from(self._inicio, (x, y))
            self._area.queue_draw()
            return
        if self._atual is None:
            return
        ponto = self._para_imagem(x, y)
        if self._ferramenta == "pen":
            if self._distante_do_ultimo(ponto):
                self._atual.pontos.append(ponto)
        else:
            self._atual.pontos = [self._atual.pontos[0], ponto]
        self._area.queue_draw()

    def _distante_do_ultimo(self, ponto: tuple[float, float]) -> bool:
        """Thinning da caneta: ignora pontos a menos de ~2px de tela do anterior.

        Sem isso cada evento de movimento virava um vértice (milhares de
        pontos por traço lento, redesenho pesado). O ponto final do traço
        é garantido em ``_on_released``.
        """
        if self._atual is None or not self._atual.pontos:
            return True
        largura_widget = self._area.get_width() or 1
        passo = 2.0 * self._iw / largura_widget
        ux, uy = self._atual.pontos[-1]
        return math.hypot(ponto[0] - ux, ponto[1] - uy) >= passo

    def _on_released(self, _gesto: Gtk.GestureClick, _n: int, x: float, y: float) -> None:
        if self._modo_selecao:
            return

        if self._atual is None:
            return
        if self._atual.tipo == "pen":
            # o thinning pode ter suprimido o fim do traço: fecha no soltar
            fim = self._para_imagem(x, y)
            if fim != self._atual.pontos[-1]:
                self._atual.pontos.append(fim)
        anotacao, self._atual = self._atual, None
        if self._valida(anotacao):
            self._anotacoes.append(anotacao)
            self._refeitas.clear()
            self._atualizar_botoes()
        self._area.queue_draw()

    def _on_right_click(self, _gesto: Gtk.GestureClick, _n: int, _x: float, _y: float) -> None:
        if self._modo_selecao:
            self._selecao_widget = None
            self._inicio = None
            self._arrastando = False
            self._area.queue_draw()

    def _on_key(self, _ctrl: Gtk.EventControllerKey, keyval: int, _keycode: int, state: Gdk.ModifierType) -> bool:
        # digitando texto (Gtk.Entry do popover): as teclas são do campo —
        # Ctrl+Z/C precisam desfazer/copiar o texto, e Esc fecha o popover,
        # não o editor. Este controlador roda em CAPTURE, então sem esta
        # guarda ele roubaria as teclas antes do Entry vê-las.
        if isinstance(self.get_focus(), Gtk.Editable):
            return False
        if keyval == Gdk.KEY_Escape:
            self._fechar()
            return True
        if self._modo_selecao:
            return False
        ctrl = bool(state & Gdk.ModifierType.CONTROL_MASK)
        shift = bool(state & Gdk.ModifierType.SHIFT_MASK)
        if ctrl and keyval == Gdk.KEY_z:
            self._redo() if shift else self._undo()
            return True
        if ctrl and keyval == Gdk.KEY_y:
            self._redo()
            return True
        if ctrl and keyval == Gdk.KEY_c:
            self._copiar()
            return True
        if ctrl and keyval == Gdk.KEY_s:
            self._salvar()
            return True
        return False

    @staticmethod
    def _valida(anotacao: Anotacao) -> bool:
        if anotacao.tipo == "pen":
            return len(anotacao.pontos) > 1
        if len(anotacao.pontos) < 2:
            return False
        (x0, y0), (x1, y1) = anotacao.pontos[0], anotacao.pontos[-1]
        return abs(x1 - x0) > 2 or abs(y1 - y0) > 2

    def _on_ferramenta(self, botao: Gtk.ToggleButton, nome: str) -> None:
        if botao.get_active():
            self._ferramenta = nome

    def _on_cor(self, botao: Gtk.ColorButton) -> None:
        rgba = botao.get_rgba()
        self._cor = (rgba.red, rgba.green, rgba.blue, rgba.alpha)

    def _abrir_texto(self, x: float, y: float) -> None:
        if self._selecao_img and not self._dentro_da_selecao(x, y):
            return
        ponto = self._para_imagem(x, y)
        popover = Gtk.Popover()
        popover.set_parent(self._area)
        retangulo = Gdk.Rectangle()
        retangulo.x, retangulo.y, retangulo.width, retangulo.height = int(x), int(y), 1, 1
        popover.set_pointing_to(retangulo)

        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        caixa.set_margin_start(8)
        caixa.set_margin_end(8)
        caixa.set_margin_top(8)
        caixa.set_margin_bottom(8)
        entrada = Gtk.Entry()
        entrada.set_placeholder_text(_("Digite o texto e pressione Enter"))
        caixa.append(entrada)
        popover.set_child(caixa)
        popover.connect("closed", lambda p: p.unparent())
        entrada.connect("activate", self._on_texto_pronto, ponto, popover)
        popover.popup()
        entrada.grab_focus()

    def _on_texto_pronto(self, entrada: Gtk.Entry, ponto: tuple[float, float], popover: Gtk.Popover) -> None:
        texto = entrada.get_text()
        if texto:
            self._anotacoes.append(Anotacao("text", self._cor, [ponto], texto))
            self._refeitas.clear()
            self._atualizar_botoes()
            self._area.queue_draw()
        popover.popdown()

    def _dentro_da_selecao(self, x: float, y: float) -> bool:
        if not self._selecao_widget:
            return True
        sx, sy, sw, sh = self._selecao_widget
        return sx <= x <= sx + sw and sy <= y <= sy + sh

    def _undo(self) -> None:
        if self._anotacoes:
            self._refeitas.append(self._anotacoes.pop())
            self._atualizar_botoes()
            self._area.queue_draw()

    def _redo(self) -> None:
        if self._refeitas:
            self._anotacoes.append(self._refeitas.pop())
            self._atualizar_botoes()
            self._area.queue_draw()

    def _atualizar_botoes(self) -> None:
        self._desfazer.set_sensitive(bool(self._anotacoes))
        self._refazer.set_sensitive(bool(self._refeitas))

    # ------------------------------------------------------------------ desenho

    def _draw(self, _area: Gtk.DrawingArea, cr: cairo.Context, largura: int, altura: int) -> None:
        self._desenhar(cr, largura, altura)
        destino = os.environ.get("PRINTSHOT_DEBUG_PNG")
        if destino and not self._debug_agendado:
            self._debug_agendado = True
            GLib.timeout_add(1500, self._dump_debug, destino)

    def _dump_debug(self, destino: str) -> bool:
        largura = self._area.get_width()
        altura = self._area.get_height()
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, max(1, largura), max(1, altura))
        self._desenhar(cairo.Context(surface), largura, altura)
        surface.write_to_png(destino)
        logger.info("debug do overlay salvo em %s (%dx%d)", destino, largura, altura)
        return GLib.SOURCE_REMOVE

    def _desenhar(self, cr: cairo.Context, largura: int, altura: int) -> None:
        # imagem base
        cr.save()
        cr.scale(largura / self._iw, altura / self._ih)
        Gdk.cairo_set_source_pixbuf(cr, self._image, 0, 0)
        cr.paint()
        cr.restore()

        if self._modo_selecao:
            cr.set_source_rgba(*COR_DIM)
            cr.paint()
            if self._selecao_widget:
                self._desenhar_regiao(cr, largura, altura)
                box = map_selection(self._selecao_widget, (largura, altura), (self._iw, self._ih))
                x, y, w, h = self._selecao_widget
                # largura no canto superior esquerdo, altura no canto inferior direito
                self._draw_badge(cr, f"{box[2]} px", x, y, largura, altura, acima=True)
                self._draw_badge(cr, f"{box[3]} px", x + w, y + h, largura, altura, acima=False)
            else:
                self._draw_dica(cr, largura, altura, _("Arraste para selecionar a região  ·  Esc cancela"))
            self._draw_lupa(cr, largura, altura)
            return

        if self._selecao_widget:
            cr.set_source_rgba(*COR_DIM)
            cr.paint()
            self._desenhar_regiao(cr, largura, altura)
            cr.save()
            cr.rectangle(*self._selecao_widget)
            cr.clip()
            self._desenhar_anotacoes(cr, largura, altura)
            cr.restore()
            x, y, w, h = self._selecao_widget
            cr.set_source_rgba(*COR_SELECAO)
            cr.set_line_width(1.5)
            cr.rectangle(x + 0.75, y + 0.75, max(0.0, w - 1.5), max(0.0, h - 1.5))
            cr.stroke()
        else:
            self._desenhar_anotacoes(cr, largura, altura)

    def _desenhar_regiao(self, cr: cairo.Context, largura: int, altura: int) -> None:
        if not self._selecao_widget:
            return
        cr.save()
        cr.rectangle(*self._selecao_widget)
        cr.clip()
        cr.scale(largura / self._iw, altura / self._ih)
        Gdk.cairo_set_source_pixbuf(cr, self._image, 0, 0)
        cr.paint()
        cr.restore()

    def _desenhar_anotacoes(self, cr: cairo.Context, largura: int, altura: int) -> None:
        cr.save()
        cr.scale(largura / self._iw, altura / self._ih)
        fator = fator_imagem(self._iw)
        for anotacao in self._anotacoes:
            desenhar_anotacao(cr, anotacao, fator)
        if self._atual is not None:
            desenhar_anotacao(cr, self._atual, fator)
        cr.restore()

    def _draw_badge(
        self,
        cr: cairo.Context,
        texto: str,
        x: float,
        y: float,
        largura_janela: int,
        altura_janela: int,
        acima: bool = True,
    ) -> None:
        desenhar_badge(cr, texto, x, y, largura_janela, altura_janela, acima)

    @staticmethod
    def _draw_dica(cr: cairo.Context, largura: int, altura: int, texto: str) -> None:
        desenhar_dica(cr, largura, altura, texto)

    def _draw_lupa(self, cr: cairo.Context, largura: int, altura: int) -> None:
        desenhar_lupa(cr, largura, altura, self._image, self._cursor)

    # ------------------------------------------------------------------ resultado

    def _render_png(self) -> bytes:
        if self._selecao_img:
            x, y, w, h = self._selecao_img
        else:
            x, y, w, h = 0, 0, self._iw, self._ih
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, max(1, w), max(1, h))
        cr = cairo.Context(surface)
        cr.translate(-x, -y)
        Gdk.cairo_set_source_pixbuf(cr, self._image, 0, 0)
        cr.paint()
        cr.rectangle(x, y, w, h)
        cr.clip()
        fator = fator_imagem(self._iw)
        for anotacao in self._anotacoes:
            desenhar_anotacao(cr, anotacao, fator)
        buffer = io.BytesIO()
        surface.write_to_png(buffer)
        return buffer.getvalue()

    def _copiar(self) -> None:
        png = self._render_png()
        self._on_copy(png)

    def _salvar(self) -> None:
        png = self._render_png()
        self._on_save(png)

    def _compartilhar(self) -> None:
        png = self._render_png()
        self.definir_envio(True)
        self._on_share(png)

    def definir_envio(self, enviando: bool) -> None:
        self._enviando = enviando
        content = self.get_content()
        if content is not None:
            content.set_sensitive(not enviando)

    def _fechar(self) -> None:
        self.destroy()
        self._on_close()

    def _on_close_request(self, *_args) -> bool:
        if self._enviando:
            return True
        self._on_close()
        return False
