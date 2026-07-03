#!/usr/bin/env python3

import json
import time
import socket
import subprocess
import urllib.parse
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime


# ============================================================
# CONFIG
# ============================================================

BOT_INFO_PATH = Path.home() / "Workspace" / "data" / "telegram" / "ip_bot_info.json"

CAMERA_API_BASE_URL = "http://127.0.0.1:8000"
CAMERA_STREAM_PORT = 8000

LED_API_BASE_URL = "http://127.0.0.1:8001"

POLL_TIMEOUT_SECONDS = 25


# ============================================================
# JSON HELPERS
# ============================================================

def load_bot_info():
    if not BOT_INFO_PATH.exists():
        raise FileNotFoundError(f"No existe el archivo: {BOT_INFO_PATH}")

    with BOT_INFO_PATH.open("r") as f:
        data = json.load(f)

    token = (
        data.get("bot_token")
        or data.get("token")
        or data.get("telegram_token")
        or data.get("botToken")
    )

    if not token:
        raise ValueError("No se encontró bot_token en ip_bot_info.json")

    data.setdefault("chat_ids", [])
    data.setdefault("known_chats", {})
    data.setdefault("last_update_id", 0)

    # Compatibilidad si antes existía un solo chat_id
    if data.get("chat_id") and str(data["chat_id"]) not in data["chat_ids"]:
        data["chat_ids"].append(str(data["chat_id"]))

    data["chat_ids"] = [str(chat_id) for chat_id in data["chat_ids"]]

    return data


def save_bot_info(data):
    BOT_INFO_PATH.parent.mkdir(parents=True, exist_ok=True)

    temp_path = BOT_INFO_PATH.with_suffix(".tmp")

    with temp_path.open("w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    temp_path.replace(BOT_INFO_PATH)


# ============================================================
# TELEGRAM API
# ============================================================

def telegram_get_updates(token, offset=None, timeout=POLL_TIMEOUT_SECONDS):
    params = {
        "timeout": timeout
    }

    if offset is not None:
        params["offset"] = offset

    query = urllib.parse.urlencode(params)
    url = f"https://api.telegram.org/bot{token}/getUpdates?{query}"

    with urllib.request.urlopen(url, timeout=timeout + 10) as response:
        payload = response.read().decode()

    data = json.loads(payload)

    if not data.get("ok"):
        raise RuntimeError(f"Telegram getUpdates falló: {data}")

    return data.get("result", [])


def telegram_send_message(token, chat_id, text):
    url = f"https://api.telegram.org/bot{token}/sendMessage"

    payload = {
        "chat_id": chat_id,
        "text": text
    }

    encoded = urllib.parse.urlencode(payload).encode()

    request = urllib.request.Request(
        url,
        data=encoded,
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, response.read().decode()

    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()

    except Exception as e:
        return None, str(e)


# ============================================================
# CAMERA API
# ============================================================

def call_camera_status():
    url = f"{CAMERA_API_BASE_URL}/api/status"

    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            payload = response.read().decode()

        return True, json.loads(payload)

    except Exception as e:
        return False, str(e)


def call_camera_command(command):
    query = urllib.parse.urlencode({
        "cmd": command
    })

    url = f"{CAMERA_API_BASE_URL}/api/command?{query}"

    try:
        with urllib.request.urlopen(url, timeout=8) as response:
            payload = response.read().decode()

        return True, json.loads(payload)

    except Exception as e:
        return False, str(e)


def format_camera_status(status_payload):
    status = status_payload.get("status", {})

    return f"""
Estado cámara

Modo: {status.get("mode")}
ExposureTime configurado: {status.get("configured_exposure_time_us")}
AnalogueGain configurado: {status.get("configured_analogue_gain")}
LensPosition configurado: {status.get("configured_lens_position")}
FPS configurado: {status.get("configured_fps")}

Brightness: {status.get("brightness")}
Contrast: {status.get("contrast")}
Saturation: {status.get("saturation")}
Sharpness: {status.get("sharpness")}

Metadata actual:
ExposureTime: {status.get("metadata_exposure_time_us")}
AnalogueGain: {status.get("metadata_analogue_gain")}
LensPosition: {status.get("metadata_lens_position")}
ColourTemperature: {status.get("metadata_colour_temperature")}
""".strip()


# ============================================================
# LED API
# ============================================================

def call_led_status():
    url = f"{LED_API_BASE_URL}/api/led/status"

    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            payload = response.read().decode()

        return True, json.loads(payload)

    except Exception as e:
        return False, str(e)


def call_led_command(command):
    query = urllib.parse.urlencode({
        "cmd": command
    })

    url = f"{LED_API_BASE_URL}/api/led/command?{query}"

    try:
        with urllib.request.urlopen(url, timeout=8) as response:
            payload = response.read().decode()

        return True, json.loads(payload)

    except Exception as e:
        return False, str(e)


def format_led_status(status_payload):
    status = status_payload.get("status", {})

    return f"""
Estado LED

Disponible: {status.get("available")}
Error: {status.get("error")}

GPIO: {status.get("gpio")}
Cantidad LEDs: {status.get("led_count")}

Encendido: {status.get("enabled")}
R: {status.get("r")}
G: {status.get("g")}
B: {status.get("b")}
Brillo: {status.get("brightness")}
""".strip()


# ============================================================
# NETWORK / ACCESS LINK
# ============================================================

def get_local_ipv4_addresses():
    ips = []

    try:
        result = subprocess.run(
            ["hostname", "-I"],
            capture_output=True,
            text=True,
            timeout=3
        )

        if result.returncode == 0:
            for ip in result.stdout.strip().split():
                if "." in ip and not ip.startswith("127."):
                    if ip not in ips:
                        ips.append(ip)

    except Exception:
        pass

    if not ips:
        try:
            hostname = socket.gethostname()

            for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
                ip = info[4][0]

                if ip not in ips and not ip.startswith("127."):
                    ips.append(ip)

        except Exception:
            pass

    return ips


def build_rpi_access_message(is_new):
    hostname = socket.gethostname()
    ips = get_local_ipv4_addresses()

    if is_new:
        header = "Este chat quedó registrado correctamente."
    else:
        header = "Este chat ya estaba registrado."

    lines = [
        header,
        "",
        "Puedes acceder a la cámara de la Raspberry Pi desde:"
    ]

    if ips:
        for ip in ips:
            lines.append(f"http://{ip}:{CAMERA_STREAM_PORT}")
    else:
        lines.append("No pude detectar una IP local disponible.")

    lines.extend([
        "",
        "También puedes intentar con:",
        f"http://{hostname}.local:{CAMERA_STREAM_PORT}",
        "",
        "Si el link no carga, verifica que estés conectado a la misma red que la Raspberry Pi y que el servicio de cámara esté corriendo.",
        "",
        "Para ver los comandos disponibles, envía /help."
    ])

    return "\n".join(lines)


# ============================================================
# CHAT PARSING
# ============================================================

def extract_message(update):
    return (
        update.get("message")
        or update.get("edited_message")
        or update.get("channel_post")
        or update.get("edited_channel_post")
    )


def get_chat_label(chat):
    chat_type = chat.get("type", "unknown")
    title = chat.get("title")
    username = chat.get("username")
    first_name = chat.get("first_name")
    last_name = chat.get("last_name")

    if title:
        return f"{title} ({chat_type})"

    full_name = " ".join(
        part for part in [first_name, last_name] if part
    ).strip()

    if username:
        if full_name:
            return f"{full_name} @{username} ({chat_type})"
        return f"@{username} ({chat_type})"

    if full_name:
        return f"{full_name} ({chat_type})"

    return f"Chat {chat.get('id')} ({chat_type})"


def register_chat(data, chat):
    chat_id = str(chat.get("id"))
    chat_ids = set(str(x) for x in data.get("chat_ids", []))

    is_new = chat_id not in chat_ids

    chat_ids.add(chat_id)
    data["chat_ids"] = sorted(chat_ids)

    data["known_chats"][chat_id] = {
        "label": get_chat_label(chat),
        "type": chat.get("type"),
        "username": chat.get("username"),
        "first_name": chat.get("first_name"),
        "last_name": chat.get("last_name"),
        "title": chat.get("title"),
        "registered_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    return chat_id, is_new


# ============================================================
# COMMANDS
# ============================================================

def help_text():
    return """
Comandos disponibles

/start
  Registra este chat.

/camera
  Entrega el link para acceder a la cámara.

/camara
  Entrega el link para acceder a la cámara.

/help
  Muestra esta ayuda.

/status
  Muestra el estado actual de la cámara.

/auto
  Vuelve a configuración automática:
  exposición automática, AWB y autofoco continuo.

/af once
  Ejecuta autofoco puntual.

/af continuous
  Activa autofoco continuo.

/config e 1000
  Configura ExposureTime en 1000 us.

/config g 2.0
  Configura AnalogueGain en 2.0.

/config f 5.0
  Configura foco manual LensPosition en 5.0.

/config fps 10
  Configura FPS.

/config b 0.1
  Configura brillo de cámara.

/config c 1.2
  Configura contraste de cámara.

/config s 1.1
  Configura saturación de cámara.

/config sharpness 1.5
  Configura nitidez de cámara.

Comandos LED

/led on
  Enciende el anillo LED.

/led off
  Apaga el anillo LED.

/led status
  Muestra el estado del anillo LED.

/led rgb 255 120 0
  Configura el color RGB completo.

/led r 255
  Configura la intensidad del canal rojo.

/led g 120
  Configura la intensidad del canal verde.

/led b 80
  Configura la intensidad del canal azul.

/led brightness 0.5
  Configura el brillo global entre 0.0 y 1.0.

/led brillo 0.5
  Equivalente a /led brightness 0.5.

/led intensidad 0.5
  Equivalente a /led brightness 0.5.
""".strip()


def normalize_command(text):
    parts = text.strip().split()

    if not parts:
        return ""

    first = parts[0]

    if "@" in first:
        first = first.split("@")[0]

    parts[0] = first

    return " ".join(parts)


def handle_led_command(token, chat_id, text):
    text = normalize_command(text)

    if text in ["/ledstatus", "ledstatus", "/led_status", "led_status"]:
        led_command = "status"

    elif text in ["/led", "led"]:
        telegram_send_message(
            token,
            chat_id,
            "Uso: /led <comando>\n\nEjemplos:\n/led on\n/led off\n/led rgb 255 120 0\n/led brightness 0.5\n/led status"
        )
        return

    elif text.startswith("/led "):
        led_command = text.replace("/led ", "", 1)

    elif text.startswith("led "):
        led_command = text.replace("led ", "", 1)

    else:
        return False

    if led_command in ["status", "estado"]:
        ok, result = call_led_status()

        if not ok:
            telegram_send_message(
                token,
                chat_id,
                f"No pude consultar el anillo LED.\n\nError: {result}"
            )
            return True

        telegram_send_message(token, chat_id, format_led_status(result))
        return True

    ok, result = call_led_command(led_command)

    if not ok:
        telegram_send_message(
            token,
            chat_id,
            f"No pude enviar el comando al anillo LED.\n\nComando: {led_command}\nError: {result}"
        )
        return True

    if result.get("ok"):
        telegram_send_message(
            token,
            chat_id,
            f"OK LED\n\nComando aplicado:\n{led_command}\n\n{result.get('message')}"
        )
    else:
        telegram_send_message(
            token,
            chat_id,
            f"ERROR LED\n\nComando:\n{led_command}\n\n{result.get('message')}"
        )

    return True


def handle_camera_command(token, chat_id, text):
    text = normalize_command(text)

    if text in ["/help", "help"]:
        telegram_send_message(token, chat_id, help_text())
        return True

    if text in ["/status", "status"]:
        ok, result = call_camera_status()

        if not ok:
            telegram_send_message(
                token,
                chat_id,
                f"No pude consultar la cámara. ¿Está corriendo camera_http_stream.py?\n\nError: {result}"
            )
            return True

        telegram_send_message(token, chat_id, format_camera_status(result))
        return True

    if text in ["/auto", "auto"]:
        camera_command = "auto"

    elif text.startswith("/config "):
        camera_command = "config " + text.replace("/config ", "", 1)

    elif text.startswith("config "):
        camera_command = text

    elif text.startswith("/af "):
        camera_command = "af " + text.replace("/af ", "", 1)

    elif text.startswith("af "):
        camera_command = text

    else:
        return False

    ok, result = call_camera_command(camera_command)

    if not ok:
        telegram_send_message(
            token,
            chat_id,
            f"No pude enviar el comando a la cámara.\n\nComando: {camera_command}\nError: {result}"
        )
        return True

    if result.get("ok"):
        telegram_send_message(
            token,
            chat_id,
            f"OK CÁMARA\n\nComando aplicado:\n{camera_command}\n\n{result.get('message')}"
        )
    else:
        telegram_send_message(
            token,
            chat_id,
            f"ERROR CÁMARA\n\nComando:\n{camera_command}\n\n{result.get('message')}"
        )

    return True


def handle_text_command(token, chat_id, text):
    text = normalize_command(text)

    # Primero comandos LED
    if handle_led_command(token, chat_id, text):
        return

    # Luego comandos de cámara
    if handle_camera_command(token, chat_id, text):
        return

    telegram_send_message(
        token,
        chat_id,
        "Comando no reconocido. Usa /help para ver comandos disponibles."
    )


# ============================================================
# MAIN LOOP
# ============================================================

def main():
    print("[INFO] Iniciando Telegram Camera + LED Control Bot...")

    while True:
        try:
            data = load_bot_info()

            token = (
                data.get("bot_token")
                or data.get("token")
                or data.get("telegram_token")
                or data.get("botToken")
            )

            last_update_id = int(data.get("last_update_id", 0))
            offset = last_update_id + 1 if last_update_id > 0 else None

            updates = telegram_get_updates(token, offset=offset)

            if not updates:
                continue

            max_update_id = last_update_id

            for update in updates:
                update_id = update.get("update_id")

                if update_id is not None:
                    max_update_id = max(max_update_id, int(update_id))

                message = extract_message(update)

                if not message:
                    continue

                chat = message.get("chat")
                text = message.get("text", "").strip()

                if not chat:
                    continue

                chat_id = str(chat.get("id"))
                normalized_text = normalize_command(text)

                # ------------------------------------------------------------
                # /start: registra el chat, pero no entrega link de cámara
                # ------------------------------------------------------------
                if normalized_text.startswith("/start"):
                    chat_id, is_new = register_chat(data, chat)
                    save_bot_info(data)

                    if is_new:
                        response = (
                            "Este chat quedó registrado correctamente.\n\n"
                            "Para acceder a la cámara, envía:\n"
                            "/camera\n"
                            "o\n"
                            "/camara\n\n"
                            "Para ver comandos de cámara y LED, envía /help."
                        )
                    else:
                        response = (
                            "Este chat ya estaba registrado.\n\n"
                            "Para acceder a la cámara, envía:\n"
                            "/camera\n"
                            "o\n"
                            "/camara\n\n"
                            "Para ver comandos de cámara y LED, envía /help."
                        )

                    telegram_send_message(token, chat_id, response)
                    continue

                # ------------------------------------------------------------
                # /camera o /camara: registra si hace falta y entrega link
                # ------------------------------------------------------------
                if normalized_text in ["/camera", "/camara", "camera", "camara"]:
                    chat_id, is_new = register_chat(data, chat)
                    save_bot_info(data)

                    access_message = build_rpi_access_message(is_new)
                    telegram_send_message(token, chat_id, access_message)
                    continue

                registered_chat_ids = set(str(x) for x in data.get("chat_ids", []))

                if chat_id not in registered_chat_ids:
                    telegram_send_message(
                        token,
                        chat_id,
                        "Este chat aún no está registrado. Envía /start primero."
                    )
                    continue

                if text:
                    handle_text_command(token, chat_id, text)

            data["last_update_id"] = max_update_id
            save_bot_info(data)

        except KeyboardInterrupt:
            print("[INFO] Bot detenido por usuario.")
            return

        except Exception as e:
            print(f"[ERROR] {e}")
            time.sleep(10)


if __name__ == "__main__":
    main()
