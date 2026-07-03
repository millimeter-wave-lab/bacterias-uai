#!/usr/bin/env python3

import json
import urllib.parse
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime


# ============================================================
# CONFIG
# ============================================================

BOT_INFO_PATH = Path("/home/rpi-bacterias/Workspace/data/telegram/ip_bot_info.json")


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

def telegram_get_updates(token, offset=None, timeout=5):
    params = {
        "timeout": timeout
    }

    if offset is not None:
        params["offset"] = offset

    query = urllib.parse.urlencode(params)
    url = f"https://api.telegram.org/bot{token}/getUpdates?{query}"

    with urllib.request.urlopen(url, timeout=timeout + 5) as response:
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
        body = e.read().decode()
        return e.code, body


# ============================================================
# CHAT PARSING
# ============================================================

def extract_chat_from_update(update):
    """
    Extrae información del chat desde distintos tipos de update.
    Soporta mensajes privados, grupos y canales.
    """

    possible_sources = [
        "message",
        "edited_message",
        "channel_post",
        "edited_channel_post",
        "my_chat_member",
        "chat_member"
    ]

    for source in possible_sources:
        obj = update.get(source)
        if not obj:
            continue

        if "chat" in obj:
            return obj["chat"]

        # En updates tipo my_chat_member, a veces viene como obj["chat"]
        chat = obj.get("chat")
        if chat:
            return chat

    return None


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


# ============================================================
# MAIN
# ============================================================

def main():
    data = load_bot_info()
    token = data["bot_token"]

    last_update_id = int(data.get("last_update_id", 0))
    offset = last_update_id + 1 if last_update_id > 0 else None

    updates = telegram_get_updates(token, offset=offset)

    if not updates:
        print("No hay mensajes nuevos para registrar.")
        return

    new_chats = []
    known_chats = data["known_chats"]
    chat_ids = set(str(chat_id) for chat_id in data["chat_ids"])

    max_update_id = last_update_id

    for update in updates:
        update_id = update.get("update_id")

        if update_id is not None:
            max_update_id = max(max_update_id, int(update_id))

        chat = extract_chat_from_update(update)

        if not chat:
            continue

        chat_id = str(chat.get("id"))
        chat_label = get_chat_label(chat)

        if chat_id not in chat_ids:
            chat_ids.add(chat_id)
            new_chats.append((chat_id, chat_label))

        known_chats[chat_id] = {
            "label": chat_label,
            "type": chat.get("type"),
            "username": chat.get("username"),
            "first_name": chat.get("first_name"),
            "last_name": chat.get("last_name"),
            "title": chat.get("title"),
            "registered_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

    data["chat_ids"] = sorted(chat_ids)
    data["known_chats"] = known_chats
    data["last_update_id"] = max_update_id

    save_bot_info(data)

    if new_chats:
        print("Nuevos chats registrados:")
        for chat_id, label in new_chats:
            print(f"- {chat_id}: {label}")

            telegram_send_message(
                token,
                chat_id,
                "Este chat quedó registrado para recibir información de red de la Raspberry Pi."
            )
    else:
        print("No se registraron chats nuevos.")

    print(f"Total de chats registrados: {len(data['chat_ids'])}")


if __name__ == "__main__":
    main()
