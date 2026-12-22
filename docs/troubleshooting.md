# Solução de problemas

## O menu da bandeja continua sem abrir

Feche edições de capturas abertas e execute na raiz do projeto

~~~bash
sh flatpak/install-menu-fix.sh
~~~

O script reconstrói a versão de usuário, compara o código instalado com a fonte e reinicia o PrintShot. Se falhar, ele informa o diretório de diagnóstico ou o arquivo de log. O lançador também oferece ações de Configurações, Sobre e Sair no menu do GNOME.

## O flatpak-builder encerra com falha de segmentação

Execute `sh flatpak/check-build-tools.sh` na raiz do projeto. Avisos de `g_subprocess_communicate_utf8` e `g_strsplit` podem ocorrer quando o construtor não consegue executar `appstreamcli --version`. Instale ou repare o pacote AppStream da distribuição se essa verificação falhar. Confira também se `flatpak --version` funciona.

Se todas as versões forem exibidas e a falha continuar, consulte `coredumpctl info flatpak-builder` e registre as versões das ferramentas. O log `captura cancelada` vem do PrintShot e pode aparecer separadamente.

## O menu da bandeja não aparece

- Verifique se a extensão AppIndicator está habilitada no GNOME.
- Encerre a instância antiga do PrintShot e abra a versão recém-instalada.
- Confira os registros ao iniciar pelo terminal

~~~bash
flatpak run io.github.marcus.PrintShot
~~~

O menu deve apresentar **Capturar agora**, **Idioma**, **Configurações**, **Sobre** e **Sair**. A aparência e o acionamento do menu dependem do host da bandeja.

## A captura ou os atalhos falham

Verifique se o serviço de portais do desktop está instalado e disponível na sessão. Configure os atalhos em **Configurações** no menu do PrintShot.

## A seleção sai deslocada em vários monitores (overlay direto)

No modo direto (`--direto` ou o overlay nas preferências), o PrintShot recorta a imagem do portal para o monitor onde a janela auxiliar foi clicada e abre o editor em tela cheia nesse monitor — isso vale para qualquer scale-factor (100%, 125%, 150%…), pois as coordenadas lógicas são convertidas pela razão imagem/monitor. Se os monitores tiverem **escalas diferentes entre si** (ex.: notebook retina + monitor externo 100%), não existe uma razão única de conversão e o editor usa a imagem completa, como nas versões anteriores: nesse caso, prefira o modo de captura **Interface do GNOME**.

## O Imgur recusa o envio

Confira a conexão e o Client ID do aplicativo cadastrado no Imgur. O manifesto Flatpak inclui permissão de rede. Se o envio falhar, o editor mantém as anotações para nova tentativa.
