#!/bin/bash

set -e

# ============================================================
# CONFIG
# ============================================================

SERVICE_REGISTER="telegram-register-chats.service"
SERVICE_SEND_BOOT="telegram-send-network-boot.service"

REGISTER_INTERVAL_SECONDS=30
MAX_WAIT_INTERNET_SECONDS=300

# Usuario real que ejecutará los servicios
TARGET_USER="${SUDO_USER:-$USER}"

if [ "$TARGET_USER" = "root" ]; then
    echo "[ERROR] Ejecuta este script con sudo desde tu usuario normal."
    echo "Ejemplo:"
    echo "  sudo bash install/create_telegram_services.sh"
    exit 1
fi

USER_HOME="$(getent passwd "$TARGET_USER" | cut -d: -f6)"

# Directorio del repo
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPTS_DIR="$REPO_DIR/scripts"

REGISTER_SCRIPT="$SCRIPTS_DIR/register_telegram_chats.py"
SEND_SCRIPT="$SCRIPTS_DIR/send_network_info_telegram.py"

REGISTER_LOOP_SCRIPT="$SCRIPTS_DIR/telegram_register_chats_loop.sh"
WAIT_AND_SEND_SCRIPT="$SCRIPTS_DIR/wait_for_internet_and_send_network_info.sh"

PYTHON_BIN="/usr/bin/python3"

# ============================================================
# CHECKS
# ============================================================

echo "[INFO] Usuario objetivo: $TARGET_USER"
echo "[INFO] Home usuario: $USER_HOME"
echo "[INFO] Repo: $REPO_DIR"
echo "[INFO] Scripts: $SCRIPTS_DIR"

if [ ! -f "$REGISTER_SCRIPT" ]; then
    echo "[ERROR] No existe: $REGISTER_SCRIPT"
    exit 1
fi

if [ ! -f "$SEND_SCRIPT" ]; then
    echo "[ERROR] No existe: $SEND_SCRIPT"
    exit 1
fi

if [ ! -x "$REGISTER_SCRIPT" ]; then
    chmod +x "$REGISTER_SCRIPT"
fi

if [ ! -x "$SEND_SCRIPT" ]; then
    chmod +x "$SEND_SCRIPT"
fi

# ============================================================
# WRAPPER 1: LOOP PARA REGISTRAR CHATS
# ============================================================

echo "[INFO] Creando wrapper: $REGISTER_LOOP_SCRIPT"

cat > "$REGISTER_LOOP_SCRIPT" << EOF
#!/bin/bash

set -u

SCRIPT_DIR="\$(cd "\$(dirname "\${BASH_SOURCE[0]}")" && pwd)"
REGISTER_SCRIPT="\$SCRIPT_DIR/register_telegram_chats.py"
PYTHON_BIN="$PYTHON_BIN"

INTERVAL_SECONDS="\${REGISTER_INTERVAL_SECONDS:-$REGISTER_INTERVAL_SECONDS}"

cd "\$SCRIPT_DIR"

echo "[INFO] Telegram register loop iniciado."
echo "[INFO] Script: \$REGISTER_SCRIPT"
echo "[INFO] Intervalo: \$INTERVAL_SECONDS segundos"

while true; do
    echo "-----------------------------------------"
    echo "[INFO] Ejecutando register_telegram_chats.py: \$(date '+%Y-%m-%d %H:%M:%S')"

    "\$PYTHON_BIN" "\$REGISTER_SCRIPT"

    echo "[INFO] Esperando \$INTERVAL_SECONDS segundos..."
    sleep "\$INTERVAL_SECONDS"
done
EOF

chmod +x "$REGISTER_LOOP_SCRIPT"
chown "$TARGET_USER:$TARGET_USER" "$REGISTER_LOOP_SCRIPT"

# ============================================================
# WRAPPER 2: ESPERAR INTERNET Y ENVIAR INFO DE RED
# ============================================================

echo "[INFO] Creando wrapper: $WAIT_AND_SEND_SCRIPT"

cat > "$WAIT_AND_SEND_SCRIPT" << EOF
#!/bin/bash

set -u

SCRIPT_DIR="\$(cd "\$(dirname "\${BASH_SOURCE[0]}")" && pwd)"
SEND_SCRIPT="\$SCRIPT_DIR/send_network_info_telegram.py"
PYTHON_BIN="$PYTHON_BIN"

MAX_WAIT_SECONDS="\${MAX_WAIT_SECONDS:-$MAX_WAIT_INTERNET_SECONDS}"
SLEEP_SECONDS=10

cd "\$SCRIPT_DIR"

echo "[INFO] Esperando conexión a internet..."
echo "[INFO] Tiempo máximo de espera: \$MAX_WAIT_SECONDS segundos"

START_TIME=\$(date +%s)

while true; do
    NOW=\$(date +%s)
    ELAPSED=\$((NOW - START_TIME))

    if [ "\$ELAPSED" -ge "\$MAX_WAIT_SECONDS" ]; then
        echo "[ERROR] No se detectó internet después de \$MAX_WAIT_SECONDS segundos."
        exit 1
    fi

    if ping -c 1 -W 2 8.8.8.8 >/dev/null 2>&1 && getent hosts api.telegram.org >/dev/null 2>&1; then
        echo "[INFO] Internet detectado."
        echo "[INFO] Ejecutando send_network_info_telegram.py"
        "\$PYTHON_BIN" "\$SEND_SCRIPT"
        exit \$?
    fi

    echo "[INFO] Internet aún no disponible. Reintentando en \$SLEEP_SECONDS segundos..."
    sleep "\$SLEEP_SECONDS"
done
EOF

chmod +x "$WAIT_AND_SEND_SCRIPT"
chown "$TARGET_USER:$TARGET_USER" "$WAIT_AND_SEND_SCRIPT"

# ============================================================
# SYSTEMD SERVICE 1: REGISTER CHATS
# ============================================================

echo "[INFO] Creando servicio: /etc/systemd/system/$SERVICE_REGISTER"

cat > "/etc/systemd/system/$SERVICE_REGISTER" << EOF
[Unit]
Description=Telegram chat registration loop for Raspberry Pi
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$TARGET_USER
WorkingDirectory=$SCRIPTS_DIR
Environment=HOME=$USER_HOME
Environment=REGISTER_INTERVAL_SECONDS=$REGISTER_INTERVAL_SECONDS
ExecStart=/bin/bash $REGISTER_LOOP_SCRIPT
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# ============================================================
# SYSTEMD SERVICE 2: SEND NETWORK INFO ON BOOT
# ============================================================

echo "[INFO] Creando servicio: /etc/systemd/system/$SERVICE_SEND_BOOT"

cat > "/etc/systemd/system/$SERVICE_SEND_BOOT" << EOF
[Unit]
Description=Send Raspberry Pi network info to Telegram on boot
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User=$TARGET_USER
WorkingDirectory=$SCRIPTS_DIR
Environment=HOME=$USER_HOME
Environment=MAX_WAIT_SECONDS=$MAX_WAIT_INTERNET_SECONDS
ExecStart=/bin/bash $WAIT_AND_SEND_SCRIPT
Restart=on-failure
RestartSec=60

[Install]
WantedBy=multi-user.target
EOF

# ============================================================
# ENABLE SERVICES
# ============================================================

echo "[INFO] Recargando systemd..."
systemctl daemon-reload

echo "[INFO] Habilitando servicios..."
systemctl enable "$SERVICE_REGISTER"
systemctl enable "$SERVICE_SEND_BOOT"

echo "[INFO] Iniciando servicio de registro de chats..."
systemctl restart "$SERVICE_REGISTER"

echo "-----------------------------------------"
echo "[OK] Servicios creados correctamente."
echo ""
echo "Servicio de registro continuo:"
echo "  sudo systemctl status $SERVICE_REGISTER"
echo ""
echo "Servicio de envío al boot:"
echo "  sudo systemctl status $SERVICE_SEND_BOOT"
echo ""
echo "Para probar el envío de red ahora:"
echo "  sudo systemctl start $SERVICE_SEND_BOOT"
echo ""
echo "Para ver logs:"
echo "  journalctl -u $SERVICE_REGISTER -f"
echo "  journalctl -u $SERVICE_SEND_BOOT -f"
echo "-----------------------------------------"
