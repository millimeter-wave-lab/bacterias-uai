#!/usr/bin/env python3

import json
import socket
import subprocess
import urllib.parse
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path


# ============================================================
# CONFIG
# ============================================================

BOT_INFO_PATH = Path("/home/rpi-bacterias/Workspace/data/telegram/ip_bot_info.json")


# ============================================================
# HELPERS
# ============================================================

def run_command(command, timeout=5):
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout
        )

        if result.returncode == 0:
            return result.stdout.strip()

        return ""
    except Exception:
        return ""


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

    chat_ids = data.get("chat_ids")

    # Compatibilidad con formato antiguo
    if not chat_ids and data.get("chat_id"):
        chat_ids = [data.get("chat_id")]

    if not token:
        raise ValueError("No se encontró bot_token en ip_bot_info.json")

    if not chat_ids:
        raise ValueError("No hay chat_ids registrados. Ejecuta primero register_telegram_chats.py")

    return token, [str(chat_id) for chat_id in chat_ids]


def get_hostname():
    return socket.gethostname()


def get_local_ips():
    output = run_command("ip -4 -brief addr show")

    if not output:
        return "No disponible"

    lines = []

    for line in output.splitlines():
        parts = line.split()

        if len(parts) >= 3:
            interface = parts[0]
            state = parts[1]
            ip = parts[2]

            if interface != "lo":
                lines.append(f"{interface}: {ip} ({state})")

    return "\n".join(lines) if lines else "No se encontraron IPs activas"


def get_default_route():
    output = run_command("ip route show default")
    return output if output else "No disponible"


def get_wifi_ssid():
    ssid = run_command("iwgetid -r")

    if ssid:
        return ssid

    status = run_command("wpa_cli status")

    for line in status.splitlines():
        if line.startswith("ssid="):
            return line.replace("ssid=", "").strip()

    return "No disponible o no conectado por WiFi"


def get_dns_servers():
    resolv_conf = Path("/etc/resolv.conf")

    if not resolv_conf.exists():
        return "No disponible"

    dns = []

    try:
        for line in resolv_conf.read_text().splitlines():
            line = line.strip()

            if line.startswith("nameserver"):
                dns.append(line)
    except Exception:
        return "No disponible"

    return "\n".join(dns) if dns else "No disponible"


def get_public_ip():
    try:
        with urllib.request.urlopen("https://api.ipify.org", timeout=5) as response:
            return response.read().decode().strip()
    except Exception:
        return "No disponible"


def check_internet():
    result = run_command(
        "ping -c 1 -W 2 8.8.8.8 >/dev/null 2>&1 && echo OK || echo FAIL"
    )

    return "OK" if result == "OK" else "FAIL"


def check_github():
    result = run_command(
        "ping -c 1 -W 2 github.com >/dev/null 2>&1 && echo OK || echo FAIL"
    )

    return "OK" if result == "OK" else "FAIL"


def build_message():
    hostname = get_hostname()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    local_ips = get_local_ips()
    default_route = get_default_route()
    wifi_ssid = get_wifi_ssid()
    dns_servers = get_dns_servers()
    public_ip = get_public_ip()
    internet_status = check_internet()
    github_status = check_github()

    message = f"""
Raspberry Pi Network Info

Timestamp: {timestamp}
Hostname: {hostname}

WiFi SSID:
{wifi_ssid}

Local IPs:
{local_ips}

Public IP:
{public_ip}

Default route:
{default_route}

DNS:
{dns_servers}

Connectivity:
Internet: {internet_status}
GitHub: {github_status}
""".strip()

    return message


def send_telegram_message(token, chat_id, message):
    url = f"https://api.telegram.org/bot{token}/sendMessage"

    payload = {
        "chat_id": chat_id,
        "text": message
    }

    data = urllib.parse.urlencode(payload).encode()

    request = urllib.request.Request(
        url,
        data=data,
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            response_data = response.read().decode()
            return response.status, response_data

    except urllib.error.HTTPError as e:
        response_data = e.read().decode()
        return e.code, response_data

    except Exception as e:
        return None, str(e)


# ============================================================
# MAIN
# ============================================================

def main():
    token, chat_ids = load_bot_info()
    message = build_message()

    print(f"Enviando mensaje a {len(chat_ids)} chat(s)...")

    success_count = 0
    fail_count = 0

    for chat_id in chat_ids:
        status, response = send_telegram_message(token, chat_id, message)

        if status == 200:
            print(f"[OK] Mensaje enviado a chat_id={chat_id}")
            success_count += 1
        else:
            print(f"[ERROR] No se pudo enviar a chat_id={chat_id}")
            print(f"Status: {status}")
            print(f"Response: {response}")
            fail_count += 1

    print("-----------------------------------------")
    print(f"Envíos correctos: {success_count}")
    print(f"Envíos fallidos: {fail_count}")


if __name__ == "__main__":
    main()
