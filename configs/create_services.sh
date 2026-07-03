#!/bin/bash

set -e

# ============================================================
# SERVICES INSTALLER FOR BACTERIAS RPI
# ============================================================
#
# Crea y habilita:
#   - camera-http-stream.service
#   - led-control-server.service
#   - telegram-camera-control.service
#   - telegram-send-network-boot.service
#
# Desactiva:
#   - telegram-register-chats.service
#
# Ejecutar desde la raíz del repo o desde configs/:
#   sudo bash configs/create_services.sh
#
# ============================================================


# ============================================================
# CONFIG
# ============================================================

CAMERA_SERVICE="camera-http-stream.service"
LED_CONTROL_SERVICE="led-control-server.service"
TELEGRAM_CONTROL_SERVICE="telegram-camera-control.service"
TELEGRAM_SEND_BOOT_SERVICE="telegram-send-network-boot.service"

OLD_REGISTER_SERVICE="telegram-register-chats.service"

CAMERA_PORT=8000
CAMERA_WIDTH=640
CAMERA_HEIGHT=480
CAMERA_FPS=10

LED_PORT=8001
LED_GPIO=17
LED_COUNT=16
LED_BRIGHTNESS=0.5

MAX_WAIT_INTERNET_SECONDS=300
INTERNET_RETRY_SECONDS=10

PYTHON_BIN="/usr/bin/python3"


# ============================================================
# USER / PATH DETECTION
# ============================================================

TARGET_USER="${SUDO_USER:-$USER}"

if [ "$TARGET_USER" = "root" ]; then
    echo "[ERROR] Ejecuta este script con sudo desde tu usuario normal."
    echo ""
    echo "Ejemplo:"
    echo "  sudo bash configs/create_services.sh"
    exit 1
fi

USER_HOME="$(getent passwd "$TARGET_USER" | cut -d: -f6)"

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPTS_DIR="$REPO_DIR/scripts"

CAMERA_SCRIPT="$SCRIPTS_DIR/camera_http_stream.py"
LED_CONTROL_SCRIPT="$SCRIPTS_DIR/led_control_server.py"
TELEGRAM_CONTROL_SCRIPT="$SCRIPTS_DIR/telegram_camera_control_bot.py"
SEND_NETWORK_SCRIPT="$SCRIPTS_DIR/send_network_info_telegram.py"

WAIT_AND_SEND_WRAPPER="$SCRIPTS_DIR/wait_for_internet_and_send_network_info.sh"

BOT_INFO_FILE="$USER_HOME/Workspace/data/telegram/ip_bot_info.json"


# ============================================================
# PRINT CONFIG
# ============================================================

echo "-----------------------------------------"
echo "[INFO] Instalador de servicios Bacterias RPI"
echo "-----------------------------------------"
echo "[INFO] Usuario objetivo: $TARGET_USER"
echo "[INFO] Home usuario: $USER_HOME"
echo "[INFO] Repo: $REPO_DIR"
echo "[INFO] Scripts: $SCRIPTS_DIR"
echo "[INFO] Python: $PYTHON_BIN"
echo ""
echo "[INFO] Camera script: $CAMERA_SCRIPT"
echo "[INFO] LED control script: $LED_CONTROL_SCRIPT"
echo "[INFO] Telegram control script: $TELEGRAM_CONTROL_SCRIPT"
echo "[INFO] Send network script: $SEND_NETWORK_SCRIPT"
echo "[INFO] Bot info file: $BOT_INFO_FILE"
echo ""
echo "[INFO] Camera port: $CAMERA_PORT"
echo "[INFO] LED port: $LED_PORT"
echo "[INFO] LED GPIO: $LED_GPIO"
echo "[INFO] LED count: $LED_COUNT"
echo "[INFO] LED brightness: $LED_BRIGHTNESS"
echo "-----------------------------------------"


# ============================================================
# CHECKS
# ============================================================

if [ ! -d "$SCRIPTS_DIR" ]; then
    echo "[ERROR] No existe la carpeta de scripts: $SCRIPTS_DIR"
    exit 1
fi

if [ ! -f "$CAMERA_SCRIPT" ]; then
    echo "[ERROR] No existe el script de cámara:"
    echo "  $CAMERA_SCRIPT"
    exit 1
fi

if [ ! -f "$LED_CONTROL_SCRIPT" ]; then
    echo "[ERROR] No existe el script de control LED:"
    echo "  $LED_CONTROL_SCRIPT"
    exit 1
fi

if [ ! -f "$TELEGRAM_CONTROL_SCRIPT" ]; then
    echo "[ERROR] No existe el script del bot de control:"
    echo "  $TELEGRAM_CONTROL_SCRIPT"
    exit 1
fi

if [ ! -f "$SEND_NETWORK_SCRIPT" ]; then
    echo "[ERROR] No existe el script de envío de red:"
    echo "  $SEND_NETWORK_SCRIPT"
    exit 1
fi

if [ ! -f "$BOT_INFO_FILE" ]; then
    echo "[WARNING] No existe el archivo del bot:"
    echo "  $BOT_INFO_FILE"
    echo ""
    echo "El servicio puede fallar hasta que crees ese archivo."
    echo "Ejemplo:"
    echo ""
    echo "{"
    echo "  \"bot_token\": \"TU_TOKEN\","
    echo "  \"chat_ids\": [],"
    echo "  \"known_chats\": {},"
    echo "  \"last_update_id\": 0"
    echo "}"
    echo ""
fi

chmod +x "$CAMERA_SCRIPT"
chmod +x "$LED_CONTROL_SCRIPT"
chmod +x "$TELEGRAM_CONTROL_SCRIPT"
chmod +x "$SEND_NETWORK_SCRIPT"

chown "$TARGET_USER:$TARGET_USER" "$CAMERA_SCRIPT"
chown "$TARGET_USER:$TARGET_USER" "$LED_CONTROL_SCRIPT"
chown "$TARGET_USER:$TARGET_USER" "$TELEGRAM_CONTROL_SCRIPT"
chown "$TARGET_USER:$TARGET_USER" "$SEND_NETWORK_SCRIPT"


# ============================================================
# DISABLE OLD SERVICE
# ============================================================

echo "[INFO] Desactivando servicio antiguo si existe: $OLD_REGISTER_SERVICE"

systemctl disable --now "$OLD_REGISTER_SERVICE" 2>/dev/null || true


# ============================================================
# CREATE WRAPPER: WAIT INTERNET AND SEND NETWORK INFO
# ============================================================

echo "[INFO] Creando wrapper:"
echo "  $WAIT_AND_SEND_WRAPPER"

cat > "$WAIT_AND_SEND_WRAPPER" << EOF
#!/bin/bash

set -u

SCRIPT_DIR="\$(cd "\$(dirname "\${BASH_SOURCE[0]}")" && pwd)"
SEND_SCRIPT="\$SCRIPT_DIR/send_network_info_telegram.py"

PYTHON_BIN="$PYTHON_BIN"

MAX_WAIT_SECONDS="\${MAX_WAIT_SECONDS:-$MAX_WAIT_INTERNET_SECONDS}"
SLEEP_SECONDS="\${SLEEP_SECONDS:-$INTERNET_RETRY_SECONDS}"

echo "-----------------------------------------"
echo "[INFO] Esperando conexión a internet..."
echo "[INFO] Script: \$SEND_SCRIPT"
echo "[INFO] Máximo de espera: \$MAX_WAIT_SECONDS segundos"
echo "-----------------------------------------"

START_TIME=\$(date +%s)

while true; do
    NOW=\$(date +%s)
    ELAPSED=\$((NOW - START_TIME))

    if [ "\$ELAPSED" -ge "\$MAX_WAIT_SECONDS" ]; then
        echo "[ERROR] No se detectó internet después de \$MAX_WAIT_SECONDS segundos."
        exit 1
    fi

    if ping -c 1 -W 2 8.8.8.8 >/dev/null 2>&1 && getent hosts api.telegram.org >/dev/null 2>&1; then
        echo "[OK] Internet detectado."
        echo "[INFO] Ejecutando envío de información de red..."
        "\$PYTHON_BIN" "\$SEND_SCRIPT"
        exit \$?
    fi

    echo "[INFO] Internet aún no disponible. Reintentando en \$SLEEP_SECONDS segundos..."
    sleep "\$SLEEP_SECONDS"
done
EOF

chmod +x "$WAIT_AND_SEND_WRAPPER"
chown "$TARGET_USER:$TARGET_USER" "$WAIT_AND_SEND_WRAPPER"


# ============================================================
# SERVICE 1: CAMERA HTTP STREAM
# ============================================================

echo "[INFO] Creando servicio:"
echo "  /etc/systemd/system/$CAMERA_SERVICE"

cat > "/etc/systemd/system/$CAMERA_SERVICE" << EOF
[Unit]
Description=Raspberry Pi Camera HTTP Stream
After=multi-user.target

[Service]
Type=simple
User=$TARGET_USER
WorkingDirectory=$SCRIPTS_DIR
Environment=HOME=$USER_HOME
Environment=PYTHONUNBUFFERED=1
ExecStart=$PYTHON_BIN $CAMERA_SCRIPT --host 0.0.0.0 --port $CAMERA_PORT --width $CAMERA_WIDTH --height $CAMERA_HEIGHT --fps $CAMERA_FPS
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF


# ============================================================
# SERVICE 2: LED CONTROL SERVER
# ============================================================
#
# Se ejecuta como root porque los anillos NeoPixel/WS281x
# normalmente requieren acceso a hardware PWM/DMA/PCM/SPI.
#
# API local:
#   http://127.0.0.1:8001/api/led/status
#   http://127.0.0.1:8001/api/led/command?cmd=on
#
# ============================================================

echo "[INFO] Creando servicio:"
echo "  /etc/systemd/system/$LED_CONTROL_SERVICE"

cat > "/etc/systemd/system/$LED_CONTROL_SERVICE" << EOF
[Unit]
Description=Raspberry Pi LED Ring Control Server
After=multi-user.target

[Service]
Type=simple
User=root
WorkingDirectory=$SCRIPTS_DIR
Environment=PYTHONUNBUFFERED=1
ExecStart=$PYTHON_BIN $LED_CONTROL_SCRIPT --host 127.0.0.1 --port $LED_PORT --gpio $LED_GPIO --count $LED_COUNT --brightness $LED_BRIGHTNESS
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF


# ============================================================
# SERVICE 3: TELEGRAM CAMERA + LED CONTROL BOT
# ============================================================

echo "[INFO] Creando servicio:"
echo "  /etc/systemd/system/$TELEGRAM_CONTROL_SERVICE"

cat > "/etc/systemd/system/$TELEGRAM_CONTROL_SERVICE" << EOF
[Unit]
Description=Telegram Camera and LED Control Bot
After=network-online.target $CAMERA_SERVICE $LED_CONTROL_SERVICE
Wants=network-online.target $CAMERA_SERVICE $LED_CONTROL_SERVICE

[Service]
Type=simple
User=$TARGET_USER
WorkingDirectory=$SCRIPTS_DIR
Environment=HOME=$USER_HOME
Environment=PYTHONUNBUFFERED=1
ExecStart=$PYTHON_BIN $TELEGRAM_CONTROL_SCRIPT
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF


# ============================================================
# SERVICE 4: SEND NETWORK INFO ON BOOT
# ============================================================

echo "[INFO] Creando servicio:"
echo "  /etc/systemd/system/$TELEGRAM_SEND_BOOT_SERVICE"

cat > "/etc/systemd/system/$TELEGRAM_SEND_BOOT_SERVICE" << EOF
[Unit]
Description=Send Raspberry Pi Network Info to Telegram on Boot
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User=$TARGET_USER
WorkingDirectory=$SCRIPTS_DIR
Environment=HOME=$USER_HOME
Environment=PYTHONUNBUFFERED=1
Environment=MAX_WAIT_SECONDS=$MAX_WAIT_INTERNET_SECONDS
Environment=SLEEP_SECONDS=$INTERNET_RETRY_SECONDS
ExecStart=/bin/bash $WAIT_AND_SEND_WRAPPER

[Install]
WantedBy=multi-user.target
EOF


# ============================================================
# SYSTEMD RELOAD / ENABLE / START
# ============================================================

echo "[INFO] Recargando systemd..."
systemctl daemon-reload

echo "[INFO] Habilitando servicios..."
systemctl enable "$CAMERA_SERVICE"
systemctl enable "$LED_CONTROL_SERVICE"
systemctl enable "$TELEGRAM_CONTROL_SERVICE"
systemctl enable "$TELEGRAM_SEND_BOOT_SERVICE"

echo "[INFO] Reiniciando servicio de cámara..."
systemctl restart "$CAMERA_SERVICE"

echo "[INFO] Reiniciando servicio de control LED..."
systemctl restart "$LED_CONTROL_SERVICE"

echo "[INFO] Reiniciando servicio del bot de control..."
systemctl restart "$TELEGRAM_CONTROL_SERVICE"

echo "[INFO] Ejecutando servicio de envío de IP al boot ahora para prueba..."
systemctl start "$TELEGRAM_SEND_BOOT_SERVICE" || true


# ============================================================
# STATUS SUMMARY
# ============================================================

echo ""
echo "-----------------------------------------"
echo "[OK] Servicios creados/habilitados."
echo "-----------------------------------------"
echo ""
echo "Servicios activos:"
echo ""
echo "  $CAMERA_SERVICE"
echo "  $LED_CONTROL_SERVICE"
echo "  $TELEGRAM_CONTROL_SERVICE"
echo "  $TELEGRAM_SEND_BOOT_SERVICE"
echo ""
echo "Ver estado:"
echo ""
echo "  sudo systemctl status $CAMERA_SERVICE"
echo "  sudo systemctl status $LED_CONTROL_SERVICE"
echo "  sudo systemctl status $TELEGRAM_CONTROL_SERVICE"
echo "  sudo systemctl status $TELEGRAM_SEND_BOOT_SERVICE"
echo ""
echo "Ver logs en vivo:"
echo ""
echo "  journalctl -u $CAMERA_SERVICE -f"
echo "  journalctl -u $LED_CONTROL_SERVICE -f"
echo "  journalctl -u $TELEGRAM_CONTROL_SERVICE -f"
echo "  journalctl -u $TELEGRAM_SEND_BOOT_SERVICE -f"
echo ""
echo "Probar cámara:"
echo ""
echo "  hostname -I"
echo "  http://IP_DE_LA_RPI:$CAMERA_PORT"
echo ""
echo "Probar LED local:"
echo ""
echo "  curl \"http://127.0.0.1:$LED_PORT/api/led/status\""
echo "  curl \"http://127.0.0.1:$LED_PORT/api/led/command?cmd=on\""
echo "  curl \"http://127.0.0.1:$LED_PORT/api/led/command?cmd=rgb%20255%20120%200\""
echo "  curl \"http://127.0.0.1:$LED_PORT/api/led/command?cmd=brightness%200.3\""
echo "  curl \"http://127.0.0.1:$LED_PORT/api/led/command?cmd=off\""
echo ""
echo "Comandos Telegram:"
echo ""
echo "  /start"
echo "  /camera"
echo "  /camara"
echo "  /help"
echo "  /status"
echo "  /config e 1000"
echo "  /config g 2.0"
echo "  /config f 5.0"
echo "  /auto"
echo "  /led on"
echo "  /led off"
echo "  /led rgb 255 120 0"
echo "  /led brightness 0.3"
echo "  /led status"
echo ""
echo "Servicio antiguo desactivado:"
echo ""
echo "  $OLD_REGISTER_SERVICE"
echo "-----------------------------------------"
