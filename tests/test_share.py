import io
import json
import unittest
from email import policy
from email.parser import BytesParser
from unittest.mock import patch

from printshot.services import share


class TestImgur(unittest.TestCase):
    def test_envia_png_editado_como_arquivo(self):
        png = b"\x89PNG\r\n\x1a\n\x00\xffdados"
        requisicao = share._criar_requisicao(png, "client-teste")
        self.assertEqual(requisicao.get_method(), "POST")
        self.assertEqual(requisicao.full_url, share.API)
        self.assertEqual(requisicao.get_header("Authorization"), "Client-ID client-teste")
        tipo = requisicao.get_header("Content-type")
        mensagem = BytesParser(policy=policy.default).parsebytes(
            b"Content-Type: " + tipo.encode() + b"\r\n\r\n" + requisicao.data
        )
        parte = next(mensagem.iter_parts())
        self.assertEqual(parte.get_param("name", header="content-disposition"), "image")
        self.assertEqual(parte.get_content_type(), "image/png")
        self.assertEqual(parte.get_payload(decode=True), png)

    @patch("printshot.services.share.urllib.request.urlopen")
    def test_retorna_link(self, abrir):
        abrir.return_value = io.BytesIO(
            json.dumps({"success": True, "data": {"link": "https://i.imgur.com/teste.png"}}).encode()
        )
        self.assertEqual(share._enviar(b"png", "client-teste"), "https://i.imgur.com/teste.png")

    @patch("printshot.services.share.urllib.request.urlopen")
    def test_resposta_sem_link_falha(self, abrir):
        abrir.return_value = io.BytesIO(b'{"success":false,"data":{}}')
        with self.assertRaises(ValueError):
            share._enviar(b"png", "client-teste")


if __name__ == "__main__":
    unittest.main()
