# Compilação e atualizações

Guia rápido para recompilar o PrintShot depois de qualquer alteração no código.

## Pré-requisitos

- `flatpak-builder` instalado.
- Runtime `org.gnome.Platform//51` e SDK `org.gnome.Sdk//51` do Flathub.
- Para a bandeja no GNOME: extensão **AppIndicator and KStatusNotifierItem Support**.

## Compilar e instalar o Flatpak

~~~bash
flatpak-builder --user --install --force-clean build-dir \
  flatpak/io.github.marcus.PrintShot.yml
flatpak run io.github.marcus.PrintShot
~~~

O diretório `build-dir` é descartável e já está no `.gitignore`.

## Ciclo de atualização (a cada mudança)

1. Faça as alterações em `src/` (ou em `data/`, `flatpak/`).
2. Rode as verificações:

   ~~~bash
   uv run --no-sync ruff check .
   uv run --no-sync pytest
   ~~~

3. Recompile e reinstale:

   ~~~bash
   flatpak-builder --user --install --force-clean build-dir \
     flatpak/io.github.marcus.PrintShot.yml
   ~~~

4. Reinicie a instância residente para carregar o código novo:

   ~~~bash
   flatpak run io.github.marcus.PrintShot --quit
   flatpak run io.github.marcus.PrintShot --daemon &
   ~~~

   Se o `--quit` não encontrar a instância, ela já está encerrada.

## Rodar direto do código-fonte (desenvolvimento)

~~~bash
uv sync --locked --all-groups
uv run --no-sync python -m printshot
~~~

No modo residente:

~~~bash
uv run --no-sync python -m printshot --daemon &
uv run --no-sync python -m printshot --quit
~~~

## Problemas comuns

| Sintoma | Solução |
|---|---|
| `Ignorando ... já está instalado` | Rode `flatpak update --user io.github.marcus.PrintShot` |
| Falha na etapa `appstreamcli compose` | Contorno: compile com `--build-only`, rode `flatpak build-finish` com os mesmos `finish-args` do manifesto e exporte com `flatpak build-export` |
| `org.gnome.Sdk` ausente | `flatpak install --user flathub org.gnome.Sdk//51` |
| Menu da bandeja vazio | Confira se a extensão AppIndicator está ativa e reinicie o daemon |

Mais detalhes em [Solução de problemas](troubleshooting.md).
