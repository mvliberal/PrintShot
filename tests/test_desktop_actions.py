"""As ações do lançador devem apontar para comandos disponíveis."""

from configparser import ConfigParser
from pathlib import Path


def test_acoes_do_lancador():
    desktop = Path(__file__).resolve().parents[1] / "data" / "io.github.marcus.PrintShot.desktop"
    config = ConfigParser(interpolation=None)
    config.optionxform = str
    config.read(desktop, encoding="utf-8")
    assert config["Desktop Entry"]["Actions"].strip(";").split(";") == ["Settings", "About", "Quit"]
    for action, argument in (("Settings", "--preferences"), ("About", "--about"), ("Quit", "--quit")):
        assert config[f"Desktop Action {action}"]["Exec"] == f"printshot {argument}"
