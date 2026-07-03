#!/bin/bash

set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REGISTER_SCRIPT="$SCRIPT_DIR/register_telegram_chats.py"
PYTHON_BIN="/usr/bin/python3"

INTERVAL_SECONDS="${REGISTER_INTERVAL_SECONDS:-30}"

cd "$SCRIPT_DIR"

echo "[INFO] Telegram register loop iniciado."
echo "[INFO] Script: $REGISTER_SCRIPT"
echo "[INFO] Intervalo: $INTERVAL_SECONDS segundos"

while true; do
    echo "-----------------------------------------"
    echo "[INFO] Ejecutando register_telegram_chats.py: $(date '+%Y-%m-%d %H:%M:%S')"

    "$PYTHON_BIN" "$REGISTER_SCRIPT"

    echo "[INFO] Esperando $INTERVAL_SECONDS segundos..."
    sleep "$INTERVAL_SECONDS"
done
