# Arquitetura

O PrintShot é uma aplicação GTK4/Libadwaita de instância única. O processo residente recebe comandos pelo GApplication e integra-se ao desktop pelo D-Bus.

## Módulos

| Diretório | Responsabilidade |
| --- | --- |
| `app/` | Ciclo de vida, opções de linha de comando e coordenação |
| `desktop/` | Screenshot e GlobalShortcuts via portal (base comum `portal.py` sobre a conexão única `bus.py`), StatusNotifierItem e DBusMenu |
| `ui/` | Editor, preferências e menu alternativo da bandeja |
| `services/` | Coordenadas (incl. recorte por monitor), desenho Cairo, arquivos de imagem, clipboard assíncrono e Imgur |
| `core/` | Configuração única e atômica (`settings.py`), traduções e logging |
| `resources/` | Traduções JSON e ícones SVG |

## Fluxo de captura

1. O aplicativo solicita uma captura ao portal do desktop.
2. A imagem retornada é carregada no editor GTK.
3. As anotações são renderizadas sobre a imagem antes de copiar, salvar ou compartilhar.
4. O compartilhamento no Imgur ocorre em uma thread de trabalho. O resultado retorna ao loop principal do GLib.

## Bandeja

O StatusNotifierItem publica um caminho `Menu` para um objeto DBusMenu. O host da bandeja pode renderizar esse menu diretamente. Se o host chamar `ContextMenu`, o aplicativo apresenta uma janela de ações. O registro é assíncrono e é renovado quando o host reaparece.

A extensão AppIndicator fornece suporte à bandeja no GNOME. Consulte a [especificação StatusNotifierItem](https://specifications.freedesktop.org/status-notifier-item/latest/) e a [extensão GNOME](https://extensions.gnome.org/extension/615/appindicator-support/).
