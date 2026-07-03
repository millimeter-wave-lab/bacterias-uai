#!/bin/bash

set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SEND_SCRIPT="$SCRIPT_DIR/send_network_info_telegram.py"

PYTHON_BIN="/usr/bin/python3"

MAX_WAIT_SECONDS="${MAX_WAIT_SECONDS:-300}"
SLEEP_SECONDS="${SLEEP_SECONDS:-10}"

echo "-----------------------------------------"
echo "[INFO] Esperando conexión a internet..."
echo "[INFO] Script: $SEND_SCRIPT"
echo "[INFO] Máximo de espera: $MAX_WAIT_SECONDS segundos"
echo "-----------------------------------------"

START_TIME=$(date +%s)

while true; do
    NOW=$(date +%s)
    ELAPSED=$((NOW - START_TIME))

    if [ "$ELAPSED" -ge "$MAX_WAIT_SECONDS" ]; then
        echo "[ERROR] No se detectó internet después de $MAX_WAIT_SECONDS segundos."
        exit 1
    fi

    if ping -c 1 -W 2 8.8.8.8 >/dev/null 2>&1 && getent hosts api.telegram.org >/dev/null 2>&1; then
        echo "[OK] Internet detectado."
        echo "[INFO] Ejecutando envío de información de red..."
        "$PYTHON_BIN" "$SEND_SCRIPT"
        exit $?
    fi

    echo "[INFO] Internet aún no disponible. Reintentando en $SLEEP_SECONDS segundos..."
    sleep "$SLEEP_SECONDS"
done
