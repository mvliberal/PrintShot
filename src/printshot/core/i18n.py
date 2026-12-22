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

"""Internacionalização leve: traduções em JSON com cache em memória.

Cada idioma é um arquivo em ``locale/<locale>.json`` cuja chave é o texto
original em português do Brasil. Idiomas sem arquivo usam o texto original.
"""

from __future__ import annotations

import json
from pathlib import Path

from printshot.core import settings  # noqa: E402

PADRAO = "pt_BR"

IDIOMAS = {
    "pt_BR": "Português (Brasil)",
    "pt_PT": "Português (Portugal)",
    "en_US": "English (United States)",
    "es": "Español",
}

DIR_TRADUCOES = Path(__file__).parent.parent / "resources" / "locale"

_locale = PADRAO
_cache: dict[str, dict[str, str]] = {}


def _tabela(locale: str) -> dict[str, str]:
    if locale not in _cache:
        caminho = DIR_TRADUCOES / f"{locale}.json"
        try:
            _cache[locale] = json.loads(caminho.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _cache[locale] = {}
    return _cache[locale]


def _(texto: str) -> str:
    """Traduz um texto para o idioma atual (fallback: original)."""
    return _tabela(_locale).get(texto, texto)


def idioma() -> str:
    return _locale


def definir_idioma(locale: str) -> None:
    global _locale
    if locale in IDIOMAS:
        _locale = locale


def carregar_idioma() -> str:
    salvo = str(settings.ler("language") or PADRAO)
    return salvo if salvo in IDIOMAS else PADRAO


def salvar_idioma(locale: str) -> None:
    if locale in IDIOMAS:
        settings.definir("language", locale)
