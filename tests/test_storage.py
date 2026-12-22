"""Regressões para gravação segura de capturas."""

import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from printshot.services.storage import save_png


class TestSavePng(unittest.TestCase):
    def test_preserva_arquivo_existente(self):
        with tempfile.TemporaryDirectory() as pasta:
            destino = Path(pasta) / "Screenshots" / "captura.png"
            primeiro = save_png(destino, b"primeiro")
            segundo = save_png(destino, b"segundo")
            self.assertEqual(primeiro, destino)
            self.assertEqual(segundo.name, "captura_1.png")
            self.assertEqual(primeiro.read_bytes(), b"primeiro")
            self.assertEqual(segundo.read_bytes(), b"segundo")

    def test_gravacoes_simultaneas_nao_se_sobrescrevem(self):
        with tempfile.TemporaryDirectory() as pasta:
            destino = Path(pasta) / "captura.png"
            dados = [str(i).encode() for i in range(12)]
            with ThreadPoolExecutor(max_workers=6) as executor:
                caminhos = list(executor.map(lambda png: save_png(destino, png), dados))
            self.assertEqual(len(set(caminhos)), len(dados))
            self.assertEqual([caminho.read_bytes() for caminho in caminhos], dados)

    def test_erro_de_escrita_remove_apenas_o_arquivo_criado(self):
        class EscritaComFalha:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def write(self, _dados):
                raise OSError("disco cheio")

        with tempfile.TemporaryDirectory() as pasta:
            destino = Path(pasta) / "captura.png"
            destino.write_bytes(b"original")
            novo = destino.with_stem("captura_1")
            original_open = Path.open

            def abrir(caminho, modo="r", *args, **kwargs):
                arquivo = original_open(caminho, modo, *args, **kwargs)
                arquivo.close()
                return EscritaComFalha()

            with patch.object(Path, "open", abrir), self.assertRaises(OSError):
                save_png(destino, b"nova")
            self.assertEqual(destino.read_bytes(), b"original")
            self.assertFalse(novo.exists())


if __name__ == "__main__":
    unittest.main()
