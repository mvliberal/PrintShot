# Desenvolvimento

## Pré-requisitos

Instale uv e as bibliotecas de desenvolvimento do sistema. A compilação de PyGObject e pycairo requer Cairo, GLib, GObject Introspection e pkg-config. Para executar a interface, instale também GTK4, Libadwaita e seus arquivos de introspecção.

Em Ubuntu 24.04, por exemplo

~~~bash
sudo apt-get install pkg-config libcairo2-dev libgirepository-2.0-dev \
  gir1.2-gdkpixbuf-2.0 gir1.2-gtk-4.0 gir1.2-adw-1
~~~

## Preparação

~~~bash
uv sync --locked --all-groups
uv run --no-sync python -m printshot
~~~

O grupo `desktop` contém os bindings para desenvolvimento. No Flatpak, eles são fornecidos pelo runtime GNOME.

## Verificações

~~~bash
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync ty check src
uv run --no-sync pytest
~~~

O teste da bandeja usa uma conexão D-Bus privada e verifica a estrutura do menu e o despacho das ações. A validação visual no GNOME exige uma sessão gráfica com AppIndicator.

Os testes da interface são ignorados quando GTK4 ou Libadwaita não estão disponíveis. O fluxo de CI também constrói o Flatpak e verifica a importação do aplicativo no pacote. O workflow `release.yml` reutiliza esse CI e publica uma Release no GitHub (com o bundle `.flatpak` anexado) quando uma tag `v*.*.*` é enviada — veja [Publicação de versões](releasing.md).

## Dependências

Use `uv add --group dev PACOTE` para ferramentas de desenvolvimento e `uv add --group desktop PACOTE` para bindings nativos de desenvolvimento. Versione o `uv.lock` atualizado.

## Flatpak

Reconstrua com o comando do [guia de instalação](installation.md). Após instalar uma nova versão, encerre a instância anterior pelo menu **Sair** antes de testar.
