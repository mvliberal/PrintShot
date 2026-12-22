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

from printshot.services.geometry import map_selection


class TestMapSelection(unittest.TestCase):
    def test_escala_simples(self):
        self.assertEqual(map_selection((0, 0, 100, 100), (200, 100), (400, 200)), (0, 0, 200, 200))

    def test_coordenadas_negativas_sao_limitadas(self):
        self.assertEqual(map_selection((-10, -10, 50, 50), (200, 100), (400, 200)), (0, 0, 80, 80))

    def test_selecao_alem_da_borda(self):
        self.assertEqual(map_selection((150, 75, 100, 50), (200, 100), (400, 200)), (300, 150, 100, 50))

    def test_janela_vazia(self):
        self.assertEqual(map_selection((0, 0, 10, 10), (0, 0), (100, 100)), (0, 0, 0, 0))


if __name__ == "__main__":
    unittest.main()
