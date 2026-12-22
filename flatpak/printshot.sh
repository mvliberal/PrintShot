#!/bin/sh
# Launcher usado dentro do Flatpak.
export PYTHONPATH=/app/share${PYTHONPATH:+:$PYTHONPATH}
exec python3 -m printshot "$@"
