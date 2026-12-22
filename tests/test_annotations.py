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

import unittest

import cairo

from printshot.services.annotations import Anotacao, desenhar_anotacao


class TestAnotacao(unittest.TestCase):
    def _render(self, anotacao: Anotacao) -> cairo.ImageSurface:
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 100, 100)
        context = cairo.Context(surface)
        desenhar_anotacao(context, anotacao)
        surface.flush()
        return surface

    def _tem_pixels(self, surface: cairo.ImageSurface) -> bool:
        return any(bytes(surface.get_data()))

    def test_retangulo(self):
        self.assertTrue(self._tem_pixels(self._render(Anotacao("rect", (1, 0, 0, 1), [(10, 10), (60, 40)]))))

    def test_seta(self):
        self.assertTrue(self._tem_pixels(self._render(Anotacao("arrow", (0, 1, 0, 1), [(10, 10), (80, 80)]))))

    def test_texto(self):
        self.assertTrue(self._tem_pixels(self._render(Anotacao("text", (1, 1, 1, 1), [(10, 50)], "Oi"))))

    def test_vazia(self):
        self.assertFalse(self._tem_pixels(self._render(Anotacao("line", (1, 0, 0, 1), []))))


if __name__ == "__main__":
    unittest.main()
