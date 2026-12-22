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

"""Centraliza as versões dos namespaces GI com versão usada pelo projeto.

Importe este módulo antes de usar Adw/Gdk/Gtk/GdkPixbuf.
``Gio`` e ``GLib`` não têm versão e são exportados aqui por conveniência,
mas módulos sem GUI (testáveis em headless) podem importá-los direto de
``gi.repository`` sem arrastar o GTK junto.
"""

import gi

gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gtk", "4.0")

from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402

__all__ = ["Adw", "Gdk", "GdkPixbuf", "Gio", "GLib", "Gtk"]
