"""Grava capturas sem substituir arquivos existentes."""

from __future__ import annotations

from contextlib import suppress
from itertools import count
from pathlib import Path


def save_png(path: Path, png: bytes) -> Path:
    """Salva o PNG em um nome disponível e retorna o caminho usado."""
    path.parent.mkdir(parents=True, exist_ok=True)
    for index in count():
        candidate = path if index == 0 else path.with_stem(f"{path.stem}_{index}")
        try:
            arquivo = candidate.open("xb")
        except FileExistsError:
            continue
        try:
            with arquivo:
                arquivo.write(png)
        except OSError:
            with suppress(OSError):
                candidate.unlink()
            raise
        return candidate
    raise AssertionError("Contagem interrompida inesperadamente")
