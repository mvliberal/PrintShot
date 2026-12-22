# Instalação

## Flatpak

Instale o Flatpak, o flatpak-builder e o AppStream (`appstreamcli`) pelo gerenciador de pacotes da distribuição. Configure o repositório Flathub conforme a [documentação do Flatpak](https://flatpak.org/setup/).

Na raiz do projeto, confira as ferramentas

~~~bash
sh flatpak/check-build-tools.sh
~~~

Instale o runtime e o SDK usados pelo manifesto

~~~bash
flatpak install --user flathub org.gnome.Platform//51 org.gnome.Sdk//51
~~~

Na raiz do projeto, compile e instale

~~~bash
flatpak-builder --user --install --force-clean build-dir \
  flatpak/io.github.marcus.PrintShot.yml
flatpak run io.github.marcus.PrintShot
~~~

O manifesto solicita acesso à pasta de imagens e à rede para o compartilhamento opcional. O portal de captura precisa estar disponível na sessão desktop.

## Código-fonte

Instale Python 3.11 ou superior, GTK4, Libadwaita, GdkPixbuf e os bindings PyGObject e pycairo da distribuição. Com os bindings disponíveis no interpretador do sistema

~~~bash
PYTHONPATH=src python3 -m printshot
~~~

Também é possível usar `./bin/printshot`. Para desenvolvimento com uv, consulte o [guia de desenvolvimento](development.md).

## Opções

~~~bash
./bin/printshot --help
./bin/printshot --preferences
./bin/printshot --daemon
./bin/printshot --quit
~~~

A aplicação permanece em segundo plano após a captura. Use **Sair** na bandeja ou `--quit` para encerrá-la.
