#!/usr/bin/env python3

import argparse
import io
import json
import logging
import socket
import socketserver
import sys
import threading
import time
import urllib.parse
from http import server
from threading import Condition, Lock

from picamera2 import Picamera2
from picamera2.encoders import MJPEGEncoder
from picamera2.outputs import FileOutput
from libcamera import controls


PAGE_TEMPLATE = """\
<html>
<head>
    <title>Raspberry Pi Camera Stream</title>
    <style>
        body {{
            margin: 0;
            background: #111;
            color: #eee;
            font-family: Arial, sans-serif;
            text-align: center;
        }}
        header {{
            padding: 12px;
            background: #222;
        }}
        h1 {{
            font-size: 22px;
            margin: 0;
        }}
        .info {{
            font-size: 14px;
            color: #bbb;
            margin-top: 6px;
        }}
        img {{
            margin-top: 16px;
            max-width: 95vw;
            max-height: 85vh;
            border: 2px solid #444;
            border-radius: 8px;
        }}
    </style>
</head>
<body>
    <header>
        <h1>Raspberry Pi Camera Stream</h1>
        <div class="info">Hostname: {hostname} | Resolution: {width}x{height} | FPS: {fps}</div>
    </header>
    <img src="/stream.mjpg" />
</body>
</html>
"""


# ============================================================
# STREAMING
# ============================================================

class StreamingOutput(io.BufferedIOBase):
    def __init__(self):
        self.frame = None
        self.condition = Condition()

    def write(self, buf):
        with self.condition:
            self.frame = buf
            self.condition.notify_all()


class StreamingServer(socketserver.ThreadingMixIn, server.HTTPServer):
    allow_reuse_address = True
    daemon_threads = True


# ============================================================
# CAMERA CONTROLLER
# ============================================================

class CameraController:
    def __init__(self, picam2, initial_fps):
        self.picam2 = picam2
        self.lock = Lock()

        self.mode = "auto"
        self.exposure_time_us = None
        self.analogue_gain = None
        self.lens_position = None
        self.fps = initial_fps

        self.brightness = None
        self.contrast = None
        self.saturation = None
        self.sharpness = None

    def safe_set_controls(self, control_dict):
        with self.lock:
            try:
                self.picam2.set_controls(control_dict)
                logging.info("Controles aplicados: %s", control_dict)
                return True, f"Controles aplicados: {control_dict}"
            except Exception as e:
                logging.error("Error aplicando controles %s: %s", control_dict, e)
                return False, str(e)

    def set_auto(self):
        ok, msg = self.safe_set_controls({
            "AeEnable": True,
            "AwbEnable": True,
            "AfMode": controls.AfModeEnum.Continuous
        })

        if ok:
            self.mode = "auto"
            self.exposure_time_us = None
            self.analogue_gain = None
            self.lens_position = None
            return True, "Modo automático activado: exposición, AWB y autofoco continuo."

        return False, msg

    def set_exposure(self, value):
        exposure_time_us = int(value)

        if exposure_time_us <= 0:
            return False, "La exposición debe ser mayor que 0 us."

        ok, msg = self.safe_set_controls({
            "AeEnable": False,
            "ExposureTime": exposure_time_us
        })

        if ok:
            self.mode = "manual"
            self.exposure_time_us = exposure_time_us
            return True, f"Exposición manual configurada en {exposure_time_us} us."

        return False, msg

    def set_gain(self, value):
        gain = float(value)

        if gain <= 0:
            return False, "La ganancia debe ser mayor que 0."

        ok, msg = self.safe_set_controls({
            "AeEnable": False,
            "AnalogueGain": gain
        })

        if ok:
            self.mode = "manual"
            self.analogue_gain = gain
            return True, f"Ganancia analógica configurada en {gain}."

        return False, msg

    def set_focus(self, value):
        lens_position = float(value)

        if lens_position < 0:
            return False, "LensPosition debe ser mayor o igual a 0."

        ok, msg = self.safe_set_controls({
            "AfMode": controls.AfModeEnum.Manual,
            "LensPosition": lens_position
        })

        if ok:
            self.lens_position = lens_position
            return True, f"Foco manual LensPosition configurado en {lens_position}."

        return False, msg

    def set_fps(self, value):
        fps = float(value)

        if fps <= 0:
            return False, "FPS debe ser mayor que 0."

        ok, msg = self.safe_set_controls({
            "FrameRate": fps
        })

        if ok:
            self.fps = fps
            return True, f"FPS configurado en {fps}."

        return False, msg

    def set_autofocus_continuous(self):
        ok, msg = self.safe_set_controls({
            "AfMode": controls.AfModeEnum.Continuous
        })

        if ok:
            self.lens_position = None
            return True, "Autofoco continuo activado."

        return False, msg

    def trigger_autofocus_once(self):
        ok, msg = self.safe_set_controls({
            "AfMode": controls.AfModeEnum.Auto,
            "AfTrigger": controls.AfTriggerEnum.Start
        })

        if ok:
            self.lens_position = None
            return True, "Autofoco puntual ejecutado."

        return False, msg

    def set_brightness(self, value):
        value = float(value)
        ok, msg = self.safe_set_controls({"Brightness": value})

        if ok:
            self.brightness = value
            return True, f"Brightness configurado en {value}."

        return False, msg

    def set_contrast(self, value):
        value = float(value)
        ok, msg = self.safe_set_controls({"Contrast": value})

        if ok:
            self.contrast = value
            return True, f"Contrast configurado en {value}."

        return False, msg

    def set_saturation(self, value):
        value = float(value)
        ok, msg = self.safe_set_controls({"Saturation": value})

        if ok:
            self.saturation = value
            return True, f"Saturation configurado en {value}."

        return False, msg

    def set_sharpness(self, value):
        value = float(value)
        ok, msg = self.safe_set_controls({"Sharpness": value})

        if ok:
            self.sharpness = value
            return True, f"Sharpness configurado en {value}."

        return False, msg

    def get_status(self):
        metadata = {}

        try:
            metadata = self.picam2.capture_metadata()
        except Exception:
            metadata = {}

        return {
            "mode": self.mode,
            "configured_exposure_time_us": self.exposure_time_us,
            "configured_analogue_gain": self.analogue_gain,
            "configured_lens_position": self.lens_position,
            "configured_fps": self.fps,
            "brightness": self.brightness,
            "contrast": self.contrast,
            "saturation": self.saturation,
            "sharpness": self.sharpness,
            "metadata_exposure_time_us": metadata.get("ExposureTime"),
            "metadata_analogue_gain": metadata.get("AnalogueGain"),
            "metadata_lens_position": metadata.get("LensPosition"),
            "metadata_colour_temperature": metadata.get("ColourTemperature")
        }


# ============================================================
# COMMAND PARSER
# ============================================================

def execute_camera_command(line, camera_controller):
    line = line.strip()

    if not line:
        return False, "Comando vacío."

    tokens = line.split()
    command = tokens[0].lower()

    try:
        if command == "auto":
            return camera_controller.set_auto()

        if command == "status":
            status = camera_controller.get_status()
            return True, json.dumps(status, indent=2, ensure_ascii=False)

        if command == "af":
            if len(tokens) < 2:
                return False, "Uso: af continuous | af once"

            af_command = tokens[1].lower()

            if af_command in ["continuous", "cont", "c"]:
                return camera_controller.set_autofocus_continuous()

            if af_command in ["once", "single", "one"]:
                return camera_controller.trigger_autofocus_once()

            return False, "Comando AF no reconocido. Usa: af continuous | af once"

        if command == "config":
            if len(tokens) < 3:
                return False, "Uso: config <parametro> <valor>. Ejemplo: config e 1000"

            key = tokens[1].lower()
            value = tokens[2]

            if key in ["e", "exp", "exposure", "exposuretime"]:
                return camera_controller.set_exposure(value)

            if key in ["g", "gain", "analoguegain", "analog_gain", "analogue_gain"]:
                return camera_controller.set_gain(value)

            if key in ["f", "focus", "lens", "lensposition", "lens_position"]:
                return camera_controller.set_focus(value)

            if key in ["fps", "framerate", "frame_rate"]:
                return camera_controller.set_fps(value)

            if key in ["b", "brightness"]:
                return camera_controller.set_brightness(value)

            if key in ["c", "contrast"]:
                return camera_controller.set_contrast(value)

            if key in ["s", "saturation"]:
                return camera_controller.set_saturation(value)

            if key in ["sharpness", "sharp", "sh"]:
                return camera_controller.set_sharpness(value)

            return False, f"Parámetro no reconocido: {key}"

        return False, f"Comando no reconocido: {command}"

    except ValueError as e:
        return False, f"Valor inválido: {e}"
    except Exception as e:
        return False, f"Error ejecutando comando: {e}"


def print_help():
    print("""
Comandos disponibles:

  q / quit / exit
      Cierra el stream.

  help
      Muestra esta ayuda.

  status
      Muestra estado de cámara.

  auto
      Vuelve a exposición automática, AWB y autofoco continuo.

  af continuous
      Activa autofoco continuo.

  af once
      Ejecuta autofoco puntual.

  config e 1000
      Configura ExposureTime en 1000 us.

  config g 2.0
      Configura AnalogueGain en 2.0.

  config f 5.0
      Configura foco manual LensPosition en 5.0.

  config fps 10
      Configura FPS.

  config b 0.1
      Configura brillo.

  config c 1.2
      Configura contraste.

  config s 1.1
      Configura saturación.

  config sharpness 1.5
      Configura nitidez.
""".strip())


def command_loop(camera_controller, http_server, stop_event):
    print("")
    print("Consola de cámara lista. Escribe 'help' para ver comandos.")
    print("Para cerrar: q, quit o exit")
    print("")

    while not stop_event.is_set():
        try:
            line = input("camera> ").strip()
        except EOFError:
            logging.info("STDIN cerrado. Consola interactiva desactivada.")
            return
        except KeyboardInterrupt:
            line = "q"

        if not line:
            continue

        command = line.split()[0].lower()

        if command in ["q", "quit", "exit", "salir"]:
            print("[INFO] Cerrando stream...")
            stop_event.set()
            http_server.shutdown()
            return

        if command in ["help", "h", "?"]:
            print_help()
            continue

        ok, message = execute_camera_command(line, camera_controller)

        if ok:
            print(f"[OK] {message}")
        else:
            print(f"[ERROR] {message}")


# ============================================================
# HTTP HANDLER
# ============================================================

class StreamingHandler(server.BaseHTTPRequestHandler):
    output = None
    page = None
    camera_controller = None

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

        if parsed.path == "/" or parsed.path == "/index.html":
            content = self.page.encode("utf-8")

            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        if parsed.path == "/stream.mjpg":
            self.send_response(200)
            self.send_header("Age", "0")
            self.send_header("Cache-Control", "no-cache, private")
            self.send_header("Pragma", "no-cache")
            self.send_header(
                "Content-Type",
                "multipart/x-mixed-replace; boundary=FRAME"
            )
            self.end_headers()

            try:
                while True:
                    with self.output.condition:
                        self.output.condition.wait()
                        frame = self.output.frame

                    if frame is None:
                        continue

                    self.wfile.write(b"--FRAME\r\n")
                    self.send_header("Content-Type", "image/jpeg")
                    self.send_header("Content-Length", str(len(frame)))
                    self.end_headers()
                    self.wfile.write(frame)
                    self.wfile.write(b"\r\n")

            except Exception as e:
                logging.info("Cliente desconectado: %s - %s", self.client_address, e)

            return

        if parsed.path == "/health":
            content = b"OK\n"

            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        # API local para que Telegram controle la cámara.
        if parsed.path == "/api/status":
            if not self.is_local_client():
                self.send_json(403, {"ok": False, "error": "API solo permitida desde localhost"})
                return

            status = self.camera_controller.get_status()
            self.send_json(200, {"ok": True, "status": status})
            return

        if parsed.path == "/api/command":
            if not self.is_local_client():
                self.send_json(403, {"ok": False, "error": "API solo permitida desde localhost"})
                return

            query = urllib.parse.parse_qs(parsed.query)
            command = query.get("cmd", [""])[0]

            ok, message = execute_camera_command(command, self.camera_controller)

            self.send_json(200, {
                "ok": ok,
                "command": command,
                "message": message,
                "status": self.camera_controller.get_status()
            })
            return

        self.send_error(404)
        self.end_headers()

    def log_message(self, format, *args):
        logging.info("%s - %s", self.client_address[0], format % args)


# ============================================================
# UTILS
# ============================================================

def get_local_ips():
    ips = []

    try:
        hostname = socket.gethostname()

        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]

            if ip not in ips and not ip.startswith("127."):
                ips.append(ip)

    except Exception:
        pass

    return ips


def parse_args():
    parser = argparse.ArgumentParser(
        description="HTTP MJPEG camera stream with local API and interactive controls"
    )

    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--fps", type=int, default=10)
    parser.add_argument("--exposure", type=int, default=None)
    parser.add_argument("--gain", type=float, default=None)
    parser.add_argument("--focus", type=float, default=None)

    return parser.parse_args()


# ============================================================
# MAIN
# ============================================================

def main():
    args = parse_args()
    stop_event = threading.Event()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )

    hostname = socket.gethostname()

    logging.info("Inicializando cámara...")
    logging.info("Resolución: %sx%s", args.width, args.height)
    logging.info("FPS inicial: %s", args.fps)

    picam2 = Picamera2()

    video_config = picam2.create_video_configuration(
        main={"size": (args.width, args.height)},
        controls={"FrameRate": args.fps}
    )

    picam2.configure(video_config)

    output = StreamingOutput()
    camera_controller = CameraController(picam2, args.fps)

    StreamingHandler.output = output
    StreamingHandler.camera_controller = camera_controller
    StreamingHandler.page = PAGE_TEMPLATE.format(
        hostname=hostname,
        width=args.width,
        height=args.height,
        fps=args.fps
    )

    address = (args.host, args.port)
    http_server = StreamingServer(address, StreamingHandler)

    local_ips = get_local_ips()

    logging.info("Iniciando stream HTTP...")
    logging.info("Escuchando en: http://%s:%s", args.host, args.port)

    for ip in local_ips:
        logging.info("Abrir desde navegador: http://%s:%s", ip, args.port)

    try:
        picam2.start_recording(
            MJPEGEncoder(),
            FileOutput(output)
        )

        time.sleep(1.0)

        if args.exposure is not None:
            ok, msg = camera_controller.set_exposure(args.exposure)
            logging.info(msg if ok else f"ERROR: {msg}")

        if args.gain is not None:
            ok, msg = camera_controller.set_gain(args.gain)
            logging.info(msg if ok else f"ERROR: {msg}")

        if args.focus is not None:
            ok, msg = camera_controller.set_focus(args.focus)
            logging.info(msg if ok else f"ERROR: {msg}")

        command_thread = threading.Thread(
            target=command_loop,
            args=(camera_controller, http_server, stop_event),
            daemon=True
        )
        command_thread.start()

        http_server.serve_forever()

    except KeyboardInterrupt:
        logging.info("Interrumpido por teclado.")
        stop_event.set()

    except Exception as e:
        logging.error("Error ejecutando stream: %s", e)
        return 1

    finally:
        logging.info("Deteniendo servidor y cámara...")

        try:
            http_server.shutdown()
        except Exception:
            pass

        try:
            http_server.server_close()
        except Exception:
            pass

        try:
            picam2.stop_recording()
        except Exception:
            pass

        time.sleep(0.5)
        logging.info("Cámara liberada correctamente.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
