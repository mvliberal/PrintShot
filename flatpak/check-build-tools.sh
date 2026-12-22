#!/bin/sh
# Verifica as ferramentas antes de executar o flatpak-builder.
set -eu

falha=0
for ferramenta in flatpak appstreamcli flatpak-builder; do
    if ! command -v "$ferramenta" >/dev/null 2>&1; then
        printf 'Ferramenta ausente no PATH: %s\n' "$ferramenta" >&2
        falha=1
    elif ! "$ferramenta" --version; then
        printf 'Não foi possível executar %s --version.\n' "$ferramenta" >&2
        falha=1
    fi
done

if [ "$falha" -ne 0 ]; then
    printf 'Instale ou repare as ferramentas indicadas antes de compilar.\n' >&2
    exit 1
fi
