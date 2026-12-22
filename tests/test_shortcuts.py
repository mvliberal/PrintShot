"""Falhas do portal de atalhos permitem uma nova tentativa."""

from unittest.mock import Mock

import pytest

pytest.importorskip("gi")
from gi.repository import GLib  # noqa: E402

from printshot.desktop.shortcuts import AtalhosGlobais  # noqa: E402


def test_falha_na_sessao_permite_tentar_novamente():
    atalhos = AtalhosGlobais.__new__(AtalhosGlobais)
    atalhos._iniciado = True
    atalhos._session = None
    atalhos._on_sessao(1, {})
    assert not atalhos._iniciado
    atalhos._iniciado = True
    atalhos._on_sessao(0, {})
    assert not atalhos._iniciado


def test_erro_dbus_remove_inscricao_e_libera_nova_tentativa():
    atalhos = AtalhosGlobais.__new__(AtalhosGlobais)
    atalhos._iniciado = True
    atalhos._subs = {"/pedido": 42}
    conexao = Mock()
    conexao.call_finish.side_effect = GLib.Error("portal indisponível")
    atalhos._on_call_done(conexao, None, ("CreateSession", "/pedido"))
    assert not atalhos._iniciado
    assert not atalhos._subs
    conexao.signal_unsubscribe.assert_called_once_with(42)
