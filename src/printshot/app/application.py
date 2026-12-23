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

"""Aplicação GTK4/Libadwaita do PrintShot.

O app é residente: uma única instância fica em segundo plano escutando D-Bus.
Um atalho do desktop executa ``printshot``, que é encaminhado para
a instância principal (GApplication single-instance) e abre a captura.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

from printshot import __version__
from printshot._gi import Adw, Gdk, GdkPixbuf, Gio, GLib, Gtk
from printshot.core import (
    i18n,  # noqa: E402
    settings,  # noqa: E402
)
from printshot.core.i18n import _  # noqa: E402
from printshot.core.logger import logger, setup_logging  # noqa: E402
from printshot.desktop.capture import ScreenshotPortal  # noqa: E402
from printshot.desktop.shortcuts import AtalhosGlobais  # noqa: E402
from printshot.desktop.tray import TrayIcon  # noqa: E402
from printshot.services import share  # noqa: E402
from printshot.services.clipboard import copiar_png_async, copiar_texto_async  # noqa: E402
from printshot.services.geometry import monitor_box  # noqa: E402
from printshot.services.image import load_image  # noqa: E402
from printshot.services.paths import resolve_output_path  # noqa: E402
from printshot.services.storage import save_png  # noqa: E402
from printshot.ui.overlay import EditorOverlay  # noqa: E402
from printshot.ui.preferences import PreferencesWindow  # noqa: E402
from printshot.ui.tray_menu import TrayMenuWindow  # noqa: E402

APP_ID = "io.github.marcus.PrintShot"


@dataclass
class Options:
    output: str | None = None
    delay: int = 0
    daemon: bool = False
    quit: bool = False
    preferences: bool = False
    about: bool = False
    direto: bool = False


class PrintShotApplication(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self._options = Options()
        self._busy = False
        self._held = False
        self._interativo = False
        self._token_ativacao: str | None = None
        self._editor: EditorOverlay | None = None
        self._helper: Gtk.Window | None = None
        self._image: GdkPixbuf.Pixbuf | None = None
        self._portal = ScreenshotPortal()
        self._atalhos = AtalhosGlobais(self._on_atalho_ativado)
        self._tray: TrayIcon | None = None
        self._prefs: PreferencesWindow | None = None
        self._menu_bandeja: TrayMenuWindow | None = None

    # -------------------------------------------------------------- ciclo de vida

    def do_command_line(self, command_line: Gio.ApplicationCommandLine) -> int:  # noqa: N802
        argumentos = command_line.get_arguments()
        options, _resto = parse_args(argumentos)
        if options.quit:
            self._encerrar()
            return 0

        self._segurar()
        self._garantir_bandeja()
        if options.preferences:
            self._abrir_preferencias()
            return 0
        if options.about:
            self._mostrar_sobre()
            return 0
        if options.daemon:
            self._atalhos.iniciar()
            return 0

        self._iniciar_captura(options)
        return 0

    def _segurar(self) -> None:
        if not self._held:
            self.hold()
            self._held = True

    def _encerrar(self) -> None:
        if self._tray is not None:
            self._tray.fechar()
            self._tray = None
        if self._held:
            self._held = False
            self.release()
        self.quit()

    # -------------------------------------------------------------- captura

    def _on_atalho_ativado(self, chave: str, token: str | None = None) -> None:
        logger.info("atalho acionado: %s (token de ativação: %s)", chave, bool(token))
        if self._busy:
            return
        self._token_ativacao = token
        self._iniciar_captura(Options(direto=settings.modo_captura() == "overlay"))

    def _garantir_bandeja(self) -> None:
        if self._tray is not None:
            return
        self._tray = TrayIcon(
            on_capture=self._iniciar_captura,
            on_preferences=self._abrir_preferencias,
            on_about=self._mostrar_sobre,
            on_language=self._idioma_mudou,
            on_quit=self._encerrar,
            on_context_menu=self._mostrar_menu_bandeja,
        )

    def _mostrar_menu_bandeja(self) -> None:
        if self._menu_bandeja is None:
            self._menu_bandeja = TrayMenuWindow(
                self,
                (
                    ("Capturar agora", self._iniciar_captura),
                    ("Configurações", self._abrir_preferencias),
                    ("Sobre", self._mostrar_sobre),
                    ("Sair", self._encerrar),
                ),
            )
            self._menu_bandeja.connect("close-request", self._fechar_menu_bandeja)
        self._menu_bandeja.present()

    def _fechar_menu_bandeja(self, _window: TrayMenuWindow) -> bool:
        self._menu_bandeja = None
        return False

    def _abrir_preferencias(self) -> None:
        self._atalhos.iniciar()
        self._prefs = PreferencesWindow(self, self._atalhos, self._idioma_mudou)
        self._prefs.present()

    def _idioma_mudou(self, codigo: str) -> None:
        logger.info("idioma alterado para %s", codigo)
        self._notificar("PrintShot", _("Idioma alterado para {0}").format(i18n.IDIOMAS[codigo]))
        if self._tray is not None:
            self._tray.atualizar_idioma()
        # a janela de preferências é construída com textos fixos: recria no novo idioma
        prefs, self._prefs = self._prefs, None
        if prefs is not None:
            prefs.destroy()
            GLib.idle_add(self._abrir_preferencias)

    def _mostrar_sobre(self) -> None:
        sobre = Adw.AboutDialog(
            application_name="PrintShot",
            application_icon=APP_ID,
            developer_name="Marcus",
            version=__version__,
            comments=_("Captura de tela rápida com seleção de região e anotações."),
            license_type=Gtk.License.GPL_3_0,
            developers=["Marcus"],
            copyright="© 2026 Marcus",
            website="https://github.com/mvliberal/PrintShot",
            issue_url="https://github.com/mvliberal/PrintShot/issues",
            support_url="https://github.com/mvliberal/PrintShot/blob/main/README.md",
            translator_credits=(
                "Português (Brasil): Marcus\n"
                "Português (Portugal): Marcus\n"
                "English (United States): Marcus\n"
                "Español: Marcus"
            ),
            release_notes=(
                "<p>"
                + GLib.markup_escape_text(
                    _(
                        "Captura pelo portal do desktop, editor com anotações "
                        "(caneta, linha, seta, retângulo e texto), atalhos globais, "
                        "bandeja do sistema em quatro idiomas e envio opcional ao Imgur."
                    ),
                    -1,
                )
                + "</p>"
            ),
            release_notes_version=__version__,
        )
        sobre.present(None)

    def _iniciar_captura(self, options: Options | None = None) -> None:
        if self._busy:
            return
        self._options = options or Options()
        self._busy = True
        # padrão: a UI de captura do GNOME recorta a região (fluxo estável).
        # com --direto: capturamos a tela inteira e selecionamos no nosso overlay,
        # o que exige uma janela auxiliar focada para o diálogo do portal.
        self._interativo = not self._options.direto
        if not self._interativo:
            # o GNOME só permite o diálogo do portal se o app estiver focado:
            # a janela auxiliar pede um clique e só então capturamos
            self._show_helper()
            return
        if self._options.delay > 0:
            GLib.timeout_add_seconds(self._options.delay, self._start_capture)
        else:
            self._start_capture()

    def _show_helper(self) -> None:
        janela = Gtk.Window()
        janela.set_title("PrintShot")
        # associar ao aplicativo é essencial: sem isso o GNOME não identifica
        # a janela como sendo do PrintShot e recusa o diálogo de permissão
        janela.set_application(self)
        janela.set_default_size(320, 140)
        janela.set_decorated(False)
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        caixa.set_halign(Gtk.Align.CENTER)
        caixa.set_valign(Gtk.Align.CENTER)
        caixa.append(Gtk.Label(label=_("Preparando captura…")))
        botao = Gtk.Button(label=_("Capturar agora"))
        botao.add_css_class("suggested-action")
        botao.connect("clicked", lambda *_: self._start_capture())
        caixa.append(botao)
        janela.set_child(caixa)
        # token de ativação vindo do portal: permite que o GNOME dê foco à janela
        if self._token_ativacao:
            janela.set_startup_id(self._token_ativacao)
            self._token_ativacao = None
        janela.present()
        self._helper = janela

    def _esconder_helper(self) -> bool:
        # mantém a janela viva (e o app como focado), mas invisível para
        # não aparecer na captura
        if self._helper is not None:
            self._helper.set_opacity(0.0)
        return GLib.SOURCE_REMOVE

    def _destroy_helper(self) -> None:
        if self._helper is not None:
            self._helper.destroy()
            self._helper = None

    def _start_capture(self) -> bool:
        self._portal.capture(self._on_captured, self._on_capture_error, interactive=self._interativo)
        if not self._interativo:
            GLib.timeout_add(700, self._esconder_helper)
        return GLib.SOURCE_REMOVE

    def _monitor_atual(self) -> Gdk.Monitor | None:
        """Monitor onde a janela auxiliar está (o do clique do usuário)."""
        display = Gdk.Display.get_default()
        if display is None:
            return None
        if self._helper is not None:
            surface = self._helper.get_surface()
            if surface is not None:
                monitor = display.get_monitor_at_surface(surface)
                if monitor is not None:
                    return monitor
        monitors = display.get_monitors()
        return monitors.get_item(0) if monitors.get_n_items() else None

    def _recortar_para_monitor(
        self, image: GdkPixbuf.Pixbuf, monitor: Gdk.Monitor | None
    ) -> tuple[GdkPixbuf.Pixbuf, Gdk.Monitor | None]:
        """Recorta a imagem completa do portal para o monitor alvo.

        No modo direto o portal devolve a imagem de todos os monitores;
        sem o recorte, o overlay em tela cheia espremeria a área inteira
        num monitor só e a seleção sairia deslocada. Com escala uniforme,
        ``monitor_box`` absorve o scale-factor (a geometria lógica do
        monitor vira pixels da imagem na mesma razão). Com escalas
        diferentes entre monitores não há uma razão única que sirva —
        nesse caso mantemos a imagem completa, como antes.
        """
        display = Gdk.Display.get_default()
        if monitor is None or display is None:
            return image, monitor
        monitors = display.get_monitors()
        lista = [m for i in range(monitors.get_n_items()) if (m := monitors.get_item(i)) is not None]
        if len(lista) <= 1:
            return image, monitor
        escalas = {m.get_scale_factor() for m in lista}
        if len(escalas) > 1:
            logger.warning(
                "monitores com escalas diferentes (%s): overlay direto usa a imagem completa",
                sorted(escalas),
            )
            return image, None
        geometrias = [
            (m.get_geometry().x, m.get_geometry().y, m.get_geometry().width, m.get_geometry().height) for m in lista
        ]
        alvo = (
            monitor.get_geometry().x,
            monitor.get_geometry().y,
            monitor.get_geometry().width,
            monitor.get_geometry().height,
        )
        indice = geometrias.index(alvo) if alvo in geometrias else 0
        caixa = monitor_box((image.get_width(), image.get_height()), geometrias, indice)
        if caixa[2] <= 0 or caixa[3] <= 0 or caixa == (0, 0, image.get_width(), image.get_height()):
            return image, monitor
        try:
            recortada = image.new_subpixbuf(*caixa)
        except GLib.Error as exc:
            logger.warning("não consegui recortar para o monitor %s (%s)", indice, exc)
            return image, monitor
        if recortada is None:
            return image, monitor
        logger.info("overlay direto: monitor %s, recorte %s", indice, caixa)
        return recortada, monitor

    def _on_captured(self, path: Path) -> None:
        logger.info("captura recebida do portal: %s", path)
        # o monitor é lido da janela auxiliar antes de destruí-la
        monitor = self._monitor_atual() if not self._interativo else None
        self._destroy_helper()
        try:
            self._image = load_image(path)
        except (GLib.Error, OSError, ValueError) as exc:
            self._on_capture_error(f"não consegui abrir a captura: {exc}")
            return
        if not self._interativo:
            self._image, monitor = self._recortar_para_monitor(self._image, monitor)
        # O portal fornece um caminho cuja propriedade não é do aplicativo.
        # no modo direto temos a tela inteira: seleciona e anota na mesma janela.
        # no modo interativo o GNOME já recortou: só anota.
        self._editor = EditorOverlay(
            self._image,
            self._on_anotacao_copiar,
            self._on_anotacao_salvar,
            self._on_anotacao_compartilhar,
            self._finish_capture,
            self,
            selecionar=not self._interativo,
            monitor=monitor,
        )
        self._editor.present()
        logger.info("editor aberto (selecionar=%s)", not self._interativo)

    def _on_capture_error(self, message: str, cancelled: bool = False) -> None:
        if cancelled:
            logger.info("captura cancelada")
            self._finish_capture()
            return
        if not self._interativo:
            logger.warning("captura direta falhou (%s); tentando o modo interativo do GNOME", message)
            self._interativo = True
            self._destroy_helper()
            self._start_capture()
            return
        logger.error(message)
        self._destroy_helper()
        dialog = Adw.AlertDialog(
            heading=_("Não consegui capturar a tela"),
            body=message,
        )
        dialog.add_response("ok", "OK")
        dialog.connect("response", lambda _d, _r: self._finish_capture())
        dialog.present(None)

    # -------------------------------------------------------------- resultado

    def _notificar(self, titulo: str, corpo: str) -> None:
        notificacao = Gio.Notification.new(titulo)
        notificacao.set_body(corpo)
        self.send_notification(None, notificacao)

    def _on_anotacao_copiar(self, png: bytes) -> None:
        # o wl-copy roda em thread (ver services/clipboard.py); o editor
        # só fecha quando o resultado volta à thread principal
        copiar_png_async(png, self._apos_copiar)

    def _apos_copiar(self, copiado: bool) -> None:
        if not copiado:
            self._mostrar_falha_resultado(_("Falha ao copiar a imagem"), _("Área de transferência indisponível."))
            return
        logger.info("captura copiada para a área de transferência")
        self._notificar("PrintShot", _("Captura copiada para a área de transferência"))
        self._fechar_editor()
        self._finish_capture()

    def _on_anotacao_salvar(self, png: bytes) -> None:
        destino = resolve_output_path(self._options.output)
        if destino.suffix.lower() != ".png":
            destino = destino.with_suffix(".png")
        try:
            destino = save_png(destino, png)
        except OSError as exc:
            self._mostrar_falha_resultado(_("Falha ao salvar a imagem"), str(exc))
            return
        logger.info("salvo em %s", destino)
        self._notificar("PrintShot", _("Captura salva em {0}").format(destino))
        self._fechar_editor()
        self._finish_capture()

    def _mostrar_falha_resultado(self, titulo: str, mensagem: str) -> None:
        logger.error("%s: %s", titulo, mensagem)
        dialogo = Adw.AlertDialog(heading=titulo, body=mensagem)
        dialogo.add_response("ok", "OK")
        dialogo.present(self._editor)

    def _fechar_editor(self) -> None:
        if self._editor is not None:
            self._editor.destroy()
            self._editor = None

    def _on_anotacao_compartilhar(self, png: bytes) -> None:
        chave = share.client_id()
        if chave:
            self._enviar_imgur(png, chave)
        else:
            self._pedir_client_id(png)

    def _pedir_client_id(self, png: bytes) -> None:
        dialogo = Adw.AlertDialog(
            heading=_("Client ID do Imgur"),
            body=_("Cole o seu Client ID do Imgur:"),
        )
        entrada = Gtk.Entry()
        entrada.set_placeholder_text("Client-ID")
        dialogo.set_extra_child(entrada)
        dialogo.add_response("cancelar", _("Cancelar"))
        dialogo.add_response("enviar", _("Enviar"))
        dialogo.set_response_appearance("enviar", Adw.ResponseAppearance.SUGGESTED)

        def responder(_dialogo: Adw.AlertDialog, resposta: str) -> None:
            valor = entrada.get_text().strip()
            if resposta != "enviar" or not valor:
                if self._editor:
                    self._editor.definir_envio(False)
                return
            try:
                share.salvar_client_id(valor)
            except OSError as exc:
                self._ao_falhar_envio(str(exc))
                return
            self._enviar_imgur(png, valor)

        dialogo.connect("response", responder)
        dialogo.present(self._editor)

    def _enviar_imgur(self, png: bytes, chave: str) -> None:
        self._notificar("PrintShot", _("Enviando imagem…"))
        share.enviar_imgur(png, chave, self._ao_enviar, self._ao_falhar_envio)

    def _ao_enviar(self, link: str) -> None:
        self._notificar("PrintShot", _("Imagem enviada: {0}").format(link))
        logger.info("imagem enviada ao Imgur: %s", link)
        copiar_texto_async(link, lambda copiado: self._apos_copiar_link(link, copiado))

    def _apos_copiar_link(self, link: str, copiado: bool) -> None:
        if not copiado:
            dialogo = Adw.AlertDialog(
                heading=_("Imagem enviada"),
                body=_("Copie o link abaixo para compartilhar."),
            )
            entrada = Gtk.Entry(editable=False, text=link)
            dialogo.set_extra_child(entrada)
            dialogo.add_response("ok", "OK")

            def responder(_dialogo: Adw.AlertDialog, _resposta: str) -> None:
                self._fechar_editor()
                self._finish_capture()

            dialogo.connect("response", responder)
            dialogo.present(self._editor)
            return
        self._fechar_editor()
        self._finish_capture()

    def _ao_falhar_envio(self, erro: str) -> None:
        dialogo = Adw.AlertDialog(
            heading=_("Falha ao enviar a imagem"),
            body=erro,
        )
        dialogo.add_response("ok", "OK")

        def responder(_dialogo: Adw.AlertDialog, _resposta: str) -> None:
            if self._editor:
                self._editor.definir_envio(False)

        dialogo.connect("response", responder)
        dialogo.present(self._editor)

    def _finish_capture(self) -> None:
        """Termina a captura atual, mas mantém o app em segundo plano."""
        self._destroy_helper()
        self._editor = None
        self._busy = False


def parse_args(argv: list[str]) -> tuple[Options, list[str]]:
    parser = argparse.ArgumentParser(
        prog="printshot",
        description="Captura de tela com seleção de região (estilo Lightshot).",
    )
    parser.add_argument("-o", "--output", help="arquivo ou pasta de destino")
    parser.add_argument(
        "-d", "--delay", type=int, default=0, metavar="SEGUNDOS", help="espera N segundos antes de capturar"
    )
    parser.add_argument("--daemon", action="store_true", help="fica em segundo plano sem capturar (use no autostart)")
    parser.add_argument("--preferences", action="store_true", help="abre as preferências de atalhos")
    parser.add_argument("--about", action="store_true", help="mostra informações sobre o PrintShot")
    parser.add_argument("-q", "--quit", action="store_true", help="encerra a instância em segundo plano")
    parser.add_argument(
        "--direto",
        action="store_true",
        help="captura a tela inteira e seleciona no overlay do PrintShot (experimental)",
    )
    opts, rest = parser.parse_known_args(argv[1:])
    options = Options(
        output=opts.output,
        delay=max(0, opts.delay),
        daemon=opts.daemon,
        quit=opts.quit,
        preferences=opts.preferences,
        about=opts.about,
        direto=opts.direto,
    )
    return options, [argv[0], *rest]


def main(argv: list[str]) -> int:
    setup_logging()
    i18n.definir_idioma(i18n.carregar_idioma())
    app = PrintShotApplication()
    return app.run(argv)
