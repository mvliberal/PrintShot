#!/bin/sh
# Reconstrói, verifica a instalação e reinicia o PrintShot do usuário.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
APP=io.github.marcus.PrintShot
cd "$ROOT"
sh flatpak/check-build-tools.sh

TEMP_BUILD=$(mktemp -d "${TMPDIR:-/tmp}/printshot-build.XXXXXX")
printf 'Diretório temporário de compilação: %s\n' "$TEMP_BUILD"
if ! flatpak-builder --user --install "$TEMP_BUILD/build" flatpak/io.github.marcus.PrintShot.yml; then
    printf 'A compilação falhou. Os arquivos de diagnóstico ficaram em %s.\n' "$TEMP_BUILD" >&2
    exit 1
fi

DEPLOY=$(flatpak info --user --show-location "$APP")
for arquivo in desktop/tray.py app/application.py; do
    if ! cmp -s "src/printshot/$arquivo" "$DEPLOY/files/share/printshot/$arquivo"; then
        printf 'A instalação não contém o código atual de %s. Confira %s.\n' "$arquivo" "$TEMP_BUILD" >&2
        exit 1
    fi
done
COMMIT=$(flatpak info --user --show-commit "$APP")
printf 'Código da bandeja confirmado na instalação de usuário.\n'

# O encerramento é solicitado antes de iniciar a nova instância.
flatpak run --user "$APP" --quit
tentativas=0
while :; do
    instancias=$(flatpak ps --columns=application)
    if ! printf '%s\n' "$instancias" | grep -Fxq "$APP"; then
        break
    fi
    tentativas=$((tentativas + 1))
    if [ "$tentativas" -ge 10 ]; then
        printf 'O PrintShot ainda está em execução. Feche a instância antiga e execute novamente.\n' >&2
        exit 1
    fi
    sleep 1
done

rm -rf -- "$TEMP_BUILD"
STATE_DIR=${XDG_STATE_HOME:-"$HOME/.local/state"}/printshot
mkdir -p "$STATE_DIR"
LOG=$(mktemp "$STATE_DIR/startup-menu-fix.XXXXXX.log")
nohup flatpak run --user "$APP" --daemon >"$LOG" 2>&1 </dev/null &
pid=$!
tentativas=0
while [ "$tentativas" -lt 10 ]; do
    sleep 1
    instancias=$(flatpak ps --columns=application:f,commit:f)
    if printf '%s\n' "$instancias" | awk -v app="$APP" -v commit="$COMMIT" \
        '$1 == app && $2 == commit { found = 1 } END { exit !found }'; then
        printf 'PrintShot iniciado. Registro de inicialização em %s\n' "$LOG"
        exit 0
    fi
    if ! kill -0 "$pid" 2>/dev/null; then
        break
    fi
    tentativas=$((tentativas + 1))
done
printf 'Não consegui confirmar a inicialização. Consulte %s.\n' "$LOG" >&2
exit 1
