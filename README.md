# PrintShot

<p align="center">
  <img src="data/icons/hicolor/256x256/apps/io.github.marcus.PrintShot.png" width="120" alt="Ícone do PrintShot"/>
</p>

Captura e edição de tela para Linux, com uma interface nativa em GTK4 e Libadwaita.

[![Python 3.11+](docs/badges/python.svg)](pyproject.toml)
[![GTK 4](docs/badges/gtk.svg)](docs/architecture.md)
[![Flatpak](docs/badges/flatpak.svg)](docs/installation.md)
[![GPL-3.0-or-later](docs/badges/license.svg)](LICENSE)
[![CI](docs/badges/ci.svg)](.github/workflows/ci.yml)
![Versão](https://img.shields.io/badge/vers%C3%A3o-0.1.1-blue)
![Idiomas](https://img.shields.io/badge/idiomas-PT--BR%20%C2%B7%20PT--PT%20%C2%B7%20EN--US%20%C2%B7%20ES-green)
![Wayland](https://img.shields.io/badge/Wayland-suportado-success)

## Recursos

- Capture uma região com o portal de captura do desktop e edite a imagem.
- Use caneta, linha, seta, retângulo e texto, com cor e histórico de edição.
- Copie ou salve a imagem em PNG.
- Compartilhe opcionalmente a imagem editada no Imgur e copie o link recebido.
- Acesse as configurações, informações do aplicativo e a opção de sair pelo menu da bandeja.
- Configure atalhos globais pelo portal e escolha entre português do Brasil, português de Portugal, inglês e espanhol.

## Idiomas

| Idioma | Código |
|---|---|
| Português (Brasil) | `pt_BR` |
| Português (Portugal) | `pt_PT` |
| English (United States) | `en_US` |
| Español | `es` |

As traduções ficam em JSON em `src/printshot/resources/locale/` e podem ser editadas sem tocar no código.

## Atalhos do editor

| Atalho | Ação |
|---|---|
| `Ctrl+Z` | Desfazer |
| `Ctrl+Shift+Z` / `Ctrl+Y` | Refazer |
| `Ctrl+C` | Copiar a imagem |
| `Ctrl+S` | Salvar a imagem |
| `Esc` | Fechar o editor |

Na seleção de região: arraste para marcar, botão direito limpa e `Esc` cancela.

## Instalação

Com Flatpak, o SDK e o runtime GNOME 51 disponíveis, execute na raiz do projeto

~~~bash
flatpak-builder --user --install --force-clean build-dir \
  flatpak/io.github.marcus.PrintShot.yml
flatpak run io.github.marcus.PrintShot
~~~

Consulte o [guia de instalação](docs/installation.md) para preparar os pré-requisitos e executar a partir do código-fonte.

## Uso

1. Abra o PrintShot e selecione a região na interface de captura do desktop.
2. Faça as anotações no editor.
3. Copie, salve ou selecione **Compartilhar no Imgur**. O Client ID pode ser alterado em **Configurações**.
4. No ícone da bandeja, use o botão direito para acessar **Configurações**, **Sobre** e **Sair**.

O suporte à bandeja no GNOME depende de uma extensão compatível com StatusNotifierItem, como AppIndicator. O envio ao Imgur transmite a imagem editada a um serviço externo. Revise o conteúdo antes de compartilhar.

Ao salvar uma captura com um nome já existente, o PrintShot acrescenta um número ao nome. Se a gravação ou a cópia falhar, o editor permanece aberto.

## Desenvolvimento

O projeto usa uv para dependências, Ruff para lint e formatação, ty para tipos e pytest para testes.

~~~bash
uv sync --locked --all-groups
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync ty check src
uv run --no-sync pytest
~~~

As dependências nativas e os detalhes do ambiente estão no [guia de desenvolvimento](docs/development.md).

## Estrutura

~~~text
src/printshot/
  app/          Ciclo de vida e comandos da aplicação
  core/         Traduções e registro de eventos
  desktop/      Portais, atalhos e bandeja D-Bus
  services/     Imagem, coordenadas, anotações e compartilhamento
  ui/           Editor e janelas GTK
  resources/    Ícones e traduções
data/           Integração com o desktop e ícones
flatpak/         Manifesto e inicializador Flatpak
tests/           Testes unitários e de integração D-Bus
docs/            Guias do projeto
.github/         CI, modelos e skill de desenvolvimento
~~~

## Documentação

- [Instalação](docs/installation.md)
- [Compilação e atualizações](docs/building.md)
- [Publicação de versões](docs/releasing.md)
- [Arquitetura](docs/architecture.md)
- [Desenvolvimento e testes](docs/development.md)
- [Solução de problemas](docs/troubleshooting.md)
- [Contribuição](CONTRIBUTING.md)
- [Segurança e privacidade](SECURITY.md)

## Licença

Distribuído sob a [GPL-3.0-or-later](LICENSE). Os ícones Phosphor usados no editor têm licença MIT, incluída em [resources/icons](src/printshot/resources/icons/LICENSE.txt).
