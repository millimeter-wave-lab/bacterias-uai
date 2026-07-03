#!/usr/bin/env python3

import argparse
import json
import logging
import socketserver
import urllib.parse
from http import server
from pathlib import Path
from threading import Lock


# ============================================================
# CONFIG DEFAULTS
# ============================================================

DEFAULT_GPIO = 17
DEFAULT_LED_COUNT = 16
DEFAULT_PORT = 8001

STATE_FILE = Path("/tmp/bacterias_led_state.json")


# ============================================================
# LED CONTROLLER
# ============================================================

class LedController:
    def __init__(self, gpio, led_count, initial_brightness):
        self.gpio = gpio
        self.led_count = led_count
        self.lock = Lock()

        self.enabled = False
        self.r = 255
        self.g = 255
        self.b = 255
        self.brightness = float(initial_brightness)

        self.pixels = None
        self.available = False
        self.error = None

        self._init_pixels()
        self.apply()

    def _init_pixels(self):
        try:
            import board
            import neopixel

            pin_name = f"D{self.gpio}"

            if not hasattr(board, pin_name):
                raise RuntimeError(f"board.{pin_name} no existe en esta Raspberry")

            pin = getattr(board, pin_name)

            self.pixels = neopixel.NeoPixel(
                pin,
                self.led_count,
                brightness=self.brightness,
                auto_write=False
            )

            self.available = True
            self.error = None

            logging.info("Anillo LED inicializado en GPIO%s con %s LEDs", self.gpio, self.led_count)

        except Exception as e:
            self.available = False
            self.error = str(e)
            logging.error("No se pudo inicializar el anillo LED: %s", e)

    def clamp_rgb(self, value):
        value = int(value)
        return max(0, min(255, value))

    def clamp_brightness(self, value):
        value = float(value)
        return max(0.0, min(1.0, value))

    def save_state(self):
        state = self.get_status()

        try:
            STATE_FILE.write_text(json.dumps(state, indent=2))
        except Exception as e:
            logging.warning("No se pudo guardar estado LED: %s", e)

    def apply(self):
        with self.lock:
            if not self.available or self.pixels is None:
                return False, f"LED no disponible: {self.error}"

            try:
                self.pixels.brightness = self.brightness

                if self.enabled:
                    color = (self.r, self.g, self.b)
                else:
                    color = (0, 0, 0)

                self.pixels.fill(color)
                self.pixels.show()

                self.save_state()

                return True, "Estado LED aplicado correctamente."

            except Exception as e:
                self.error = str(e)
                logging.error("Error aplicando LED: %s", e)
                return False, str(e)

    def turn_on(self):
        self.enabled = True
        return self.apply()

    def turn_off(self):
        self.enabled = False
        return self.apply()

    def set_rgb(self, r, g, b):
        self.r = self.clamp_rgb(r)
        self.g = self.clamp_rgb(g)
        self.b = self.clamp_rgb(b)
        self.enabled = True
        return self.apply()

    def set_r(self, value):
        self.r = self.clamp_rgb(value)
        self.enabled = True
        return self.apply()

    def set_g(self, value):
        self.g = self.clamp_rgb(value)
        self.enabled = True
        return self.apply()

    def set_b(self, value):
        self.b = self.clamp_rgb(value)
        self.enabled = True
        return self.apply()

    def set_brightness(self, value):
        self.brightness = self.clamp_brightness(value)
        return self.apply()

    def get_status(self):
        return {
            "available": self.available,
            "error": self.error,
            "gpio": self.gpio,
            "led_count": self.led_count,
            "enabled": self.enabled,
            "r": self.r,
            "g": self.g,
            "b": self.b,
            "brightness": self.brightness
        }


# ============================================================
# COMMAND PARSER
# ============================================================

def execute_led_command(command, led_controller):
    command = command.strip()

    if not command:
        return False, "Comando LED vacío."

    tokens = command.split()
    cmd = tokens[0].lower()

    try:
        if cmd in ["on", "encender"]:
            ok, msg = led_controller.turn_on()
            return ok, "LED encendido." if ok else msg

        if cmd in ["off", "apagar"]:
            ok, msg = led_controller.turn_off()
            return ok, "LED apagado." if ok else msg

        if cmd in ["status", "estado"]:
            return True, json.dumps(led_controller.get_status(), indent=2, ensure_ascii=False)

        if cmd in ["rgb", "color"]:
            if len(tokens) != 4:
                return False, "Uso: rgb <r> <g> <b>. Ejemplo: rgb 255 120 0"

            ok, msg = led_controller.set_rgb(tokens[1], tokens[2], tokens[3])
            return ok, f"RGB configurado en ({led_controller.r}, {led_controller.g}, {led_controller.b})." if ok else msg

        if cmd in ["r", "red", "rojo"]:
            if len(tokens) != 2:
                return False, "Uso: r <0-255>. Ejemplo: r 255"

            ok, msg = led_controller.set_r(tokens[1])
            return ok, f"Canal R configurado en {led_controller.r}." if ok else msg

        if cmd in ["g", "green", "verde"]:
            if len(tokens) != 2:
                return False, "Uso: g <0-255>. Ejemplo: g 120"

            ok, msg = led_controller.set_g(tokens[1])
            return ok, f"Canal G configurado en {led_controller.g}." if ok else msg

        if cmd in ["b", "blue", "azul"]:
            if len(tokens) != 2:
                return False, "Uso: b <0-255>. Ejemplo: b 80"

            ok, msg = led_controller.set_b(tokens[1])
            return ok, f"Canal B configurado en {led_controller.b}." if ok else msg

        if cmd in ["brightness", "brillo", "intensity", "intensidad"]:
            if len(tokens) != 2:
                return False, "Uso: brightness <0.0-1.0>. Ejemplo: brightness 0.5"

            ok, msg = led_controller.set_brightness(tokens[1])
            return ok, f"Brillo configurado en {led_controller.brightness}." if ok else msg

        return False, f"Comando LED no reconocido: {cmd}"

    except ValueError as e:
        return False, f"Valor inválido: {e}"

    except Exception as e:
        return False, f"Error ejecutando comando LED: {e}"


# ============================================================
# HTTP SERVER
# ============================================================

class LedHttpHandler(server.BaseHTTPRequestHandler):
    led_controller = None

    def send_json(self, status_code, payload):
        content = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")

        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def is_local_client(self):
        client_ip = self.client_address[0]
        return client_ip in ["127.0.0.1", "::1", "localhost"]

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"OK\n")
            return

        if parsed.path == "/api/led/status":
            if not self.is_local_client():
                self.send_json(403, {"ok": False, "error": "API LED solo permitida desde localhost"})
                return

            self.send_json(200, {
                "ok": True,
                "status": self.led_controller.get_status()
            })
            return

        if parsed.path == "/api/led/command":
            if not self.is_local_client():
                self.send_json(403, {"ok": False, "error": "API LED solo permitida desde localhost"})
                return

            query = urllib.parse.parse_qs(parsed.query)
            command = query.get("cmd", [""])[0]

            ok, message = execute_led_command(command, self.led_controller)

            self.send_json(200, {
                "ok": ok,
                "command": command,
                "message": message,
                "status": self.led_controller.get_status()
            })
            return

        self.send_error(404)

    def log_message(self, fmt, *args):
        logging.info("%s - %s", self.client_address[0], fmt % args)


class ThreadedHTTPServer(socketserver.ThreadingMixIn, server.HTTPServer):
    allow_reuse_address = True
    daemon_threads = True


# ============================================================
# MAIN
# ============================================================

def parse_args():
    parser = argparse.ArgumentParser(description="Local LED control server for Raspberry Pi NeoPixel ring")

    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--gpio", type=int, default=DEFAULT_GPIO)
    parser.add_argument("--count", type=int, default=DEFAULT_LED_COUNT)
    parser.add_argument("--brightness", type=float, default=0.5)

    return parser.parse_args()


def main():
    args = parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )

    led_controller = LedController(
        gpio=args.gpio,
        led_count=args.count,
        initial_brightness=args.brightness
    )

    LedHttpHandler.led_controller = led_controller

    address = (args.host, args.port)
    http_server = ThreadedHTTPServer(address, LedHttpHandler)

    logging.info("Servidor LED escuchando en http://%s:%s", args.host, args.port)
    logging.info("API status: http://%s:%s/api/led/status", args.host, args.port)

    try:
        http_server.serve_forever()

    except KeyboardInterrupt:
        logging.info("Interrumpido por usuario.")

    finally:
        try:
            led_controller.turn_off()
        except Exception:
            pass

        http_server.server_close()
        logging.info("Servidor LED detenido.")


if __name__ == "__main__":
    main()
