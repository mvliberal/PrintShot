"""Regressões do ciclo de vida da interface e do portal de atalhos."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

gi = pytest.importorskip("gi")
pytest.importorskip("cairo")
try:
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
except ValueError as exc:
    pytest.skip(str(exc), allow_module_level=True)

from printshot.app.application import Options, PrintShotApplication  # noqa: E402


def test_falha_ao_salvar_preserva_editor():
    app = Mock()
    app._options = Options(output="captura.png")
    with (
        patch("printshot.app.application.resolve_output_path", return_value=Path("captura.png")),
        patch("printshot.app.application.save_png", side_effect=OSError("disco cheio")),
    ):
        PrintShotApplication._on_anotacao_salvar(app, b"png")
    app._mostrar_falha_resultado.assert_called_once()
    app._fechar_editor.assert_not_called()
    app._finish_capture.assert_not_called()


def test_falha_ao_copiar_preserva_editor():
    app = Mock()
    app._apos_copiar = lambda copiado: PrintShotApplication._apos_copiar(app, copiado)

    def copiar_async(_png, on_done):
        on_done(False)

    with patch("printshot.app.application.copiar_png_async", copiar_async):
        PrintShotApplication._on_anotacao_copiar(app, b"png")
    app._mostrar_falha_resultado.assert_called_once()
    app._fechar_editor.assert_not_called()
    app._finish_capture.assert_not_called()


def test_captura_em_andamento_preserva_opcoes():
    anterior = Options(direto=True, output="original.png")
    app = SimpleNamespace(_busy=True, _options=anterior)
    PrintShotApplication._iniciar_captura(app, Options(output="outra.png"))
    assert app._options is anterior


def test_comando_sobre_nao_inicia_captura():
    app = Mock()
    command = Mock()
    command.get_arguments.return_value = ["printshot", "--about"]
    assert PrintShotApplication.do_command_line(app, command) == 0
    app._mostrar_sobre.assert_called_once()
    app._iniciar_captura.assert_not_called()
