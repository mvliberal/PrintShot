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

"""Janela de preferências: atalhos globais de captura."""

from __future__ import annotations

from collections.abc import Callable

from printshot._gi import Adw, Gtk
from printshot.core import i18n, settings
from printshot.core.i18n import _  # noqa: E402
from printshot.desktop.shortcuts import ATALHOS, AtalhosGlobais  # noqa: E402
from printshot.services import share  # noqa: E402


class PreferencesWindow(Adw.ApplicationWindow):
    """Configura os atalhos e o compartilhamento do PrintShot."""

    def __init__(self, app: Adw.Application, atalhos: AtalhosGlobais, on_language: Callable[[str], None]) -> None:
        super().__init__(application=app)
        self._atalhos = atalhos
        self._on_language = on_language
        self.set_title(_("PrintShot – Preferências"))
        self.set_default_size(560, 900)

        cabecalho = Adw.HeaderBar()
        visao = Adw.ToolbarView()
        visao.add_top_bar(cabecalho)

        pagina = Adw.PreferencesPage()
        visao.set_content(pagina)

        grupo_idioma = Adw.PreferencesGroup(title=_("Idioma"))
        self._idiomas = list(i18n.IDIOMAS)
        combo = Adw.ComboRow(title=_("Idioma da interface"))
        modelo = Gtk.StringList()
        for codigo in self._idiomas:
            modelo.append(i18n.IDIOMAS[codigo])
        combo.set_model(modelo)
        combo.set_selected(self._idiomas.index(i18n.idioma()))
        combo.connect("notify::selected", self._on_idioma_escolhido)
        grupo_idioma.add(combo)
        pagina.add(grupo_idioma)

        grupo_captura = Adw.PreferencesGroup(title=_("Captura"))
        self._modos = ["portal", "overlay"]
        combo_modo = Adw.ComboRow(title=_("Modo de captura"))
        modelo_modo = Gtk.StringList()
        modelo_modo.append(_("Interface do GNOME"))
        modelo_modo.append(_("Overlay do PrintShot"))
        combo_modo.set_model(modelo_modo)
        modo_atual = settings.modo_captura()
        combo_modo.set_selected(self._modos.index(modo_atual) if modo_atual in self._modos else 0)
        combo_modo.connect("notify::selected", self._on_modo_escolhido)
        grupo_captura.add(combo_modo)
        grupo_captura.add(
            Adw.ActionRow(
                title=_("Dimensões em tempo real"),
                subtitle=_("O overlay do PrintShot mostra a largura e a altura enquanto você seleciona."),
            )
        )
        pagina.add(grupo_captura)

        grupo = Adw.PreferencesGroup(
            title=_("Atalhos de captura"),
            description=_("Os atalhos são gerenciados pelo próprio GNOME."),
        )
        self._linhas: dict[str, Adw.ActionRow] = {}
        for chave, (descricao, padrao) in ATALHOS.items():
            linha = Adw.ActionRow(title=_(descricao))
            linha.set_subtitle(self._texto(chave, padrao))
            grupo.add(linha)
            self._linhas[chave] = linha

        linha_botao = Adw.ActionRow(
            title=_("Alterar atalhos"),
            subtitle=_("O GNOME abre um diálogo onde você grava as teclas."),
        )
        botao = Gtk.Button(label=_("Configurar…"))
        botao.add_css_class("suggested-action")
        botao.set_valign(Gtk.Align.CENTER)
        botao.connect("clicked", lambda *_: self._atalhos.configurar())
        linha_botao.add_suffix(botao)
        grupo.add(linha_botao)
        pagina.add(grupo)

        grupo_nota = Adw.PreferencesGroup()
        grupo_nota.add(
            Adw.ActionRow(
                title=_("Funciona com o PrintShot em segundo plano"),
                subtitle=_(
                    "As teclas Home e PrintScreen são sugeridas por padrão; você pode trocá-las no diálogo do GNOME."
                ),
            )
        )
        pagina.add(grupo_nota)

        grupo_imgur = Adw.PreferencesGroup(
            title=_("Imgur"),
            description=_("Configure o Client ID para enviar imagens ao Imgur."),
        )
        self._client_id = Adw.EntryRow(title="Client ID")
        self._client_id.set_text(share.client_id())
        grupo_imgur.add(self._client_id)
        linha_salvar = Adw.ActionRow(title=_("Salvar configuração do Imgur"))
        salvar = Gtk.Button(label=_("Salvar"))
        salvar.set_valign(Gtk.Align.CENTER)
        salvar.connect("clicked", self._salvar_imgur, linha_salvar)
        linha_salvar.add_suffix(salvar)
        grupo_imgur.add(linha_salvar)
        pagina.add(grupo_imgur)

        self.set_content(visao)
        self._atalhos.on_atualizado = self._atualizar

    def _salvar_imgur(self, _botao: Gtk.Button, linha: Adw.ActionRow) -> None:
        try:
            share.salvar_client_id(self._client_id.get_text())
        except OSError as exc:
            dialogo = Adw.AlertDialog(heading=_("Falha ao salvar a configuração"), body=str(exc))
            dialogo.add_response("ok", "OK")
            dialogo.present(self)
            return
        linha.set_subtitle(_("Configuração salva."))

    def _texto(self, chave: str, padrao: str) -> str:
        return self._atalhos.descricoes.get(chave) or self._atalhos.gatilhos.get(chave, padrao)

    def _atualizar(self) -> None:
        for chave, linha in self._linhas.items():
            linha.set_subtitle(self._texto(chave, ATALHOS[chave][1]))

    def _on_idioma_escolhido(self, combo: Adw.ComboRow, _pspec) -> None:
        codigo = self._idiomas[combo.get_selected()]
        if codigo == i18n.idioma():
            return
        i18n.definir_idioma(codigo)
        i18n.salvar_idioma(codigo)
        self._on_language(codigo)

    def _on_modo_escolhido(self, combo: Adw.ComboRow, _pspec) -> None:
        settings.definir("capture_mode", self._modos[combo.get_selected()])
