from pathlib import Path
from urllib.parse import urlparse, parse_qs
import logging
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from board import SCL, SDA
import busio

# Import the PCA9685 module.
from adafruit_pca9685 import PCA9685

# Create the I2C bus interface.
i2c_bus = busio.I2C(SCL, SDA)

# Create a simple PCA9685 class instance.
pca = PCA9685(i2c_bus)

# Set the PWM frequency to 1000hz.
pca.frequency = 60


R_CHANNEL = 0
G_CHANNEL = 1
B_CHANNEL = 2
STATIC_DIR = Path(__file__).resolve().parent
ALLOWED_STATIC_FILES = {"setcolor.html"}
HEX_COLOR_RE = re.compile(r"^0[xX][0-9a-fA-F]{6}$")


def set_color2(num):
    print("num: ", num)
    r = (num & 0xff0000) >> 16
    g = (num & 0x00ff00) >> 8
    b = num & 0xff
    set_color(r, g, b)


def set_color(r, g, b):
    print("RGB:", r, g, b)
    pca.channels[R_CHANNEL].duty_cycle = 0xffff - (r << 8)
    pca.channels[G_CHANNEL].duty_cycle = 0xffff - (g << 8)
    pca.channels[B_CHANNEL].duty_cycle = 0xffff - (b << 8)


class MyServer(BaseHTTPRequestHandler):

    def _send_security_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")

    def do_setColor(self, query_components):
        colors = query_components.get('color') or []
        color = colors[0] if colors else ""
        if not HEX_COLOR_RE.fullmatch(color):
            self.send_response(400)
            self.send_header("Content-type", "text/plain; charset=utf-8")
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(b"Invalid color parameter (expected 0xRRGGBB)")
            return
        set_color2(int(color, 16))
        self.send_response(200)
        self.send_header("Content-type", "text/plain; charset=utf-8")
        self._send_security_headers()
        self.end_headers()
        self.wfile.write(b"OK")

    def do_GET(self):
        result = urlparse(self.path)
        path = result.path
        query_components = parse_qs(result.query)
        if path == '/color':
            self.do_setColor(query_components)
            return

        rel = "setcolor.html" if path in ("", "/") else path.lstrip("/")
        if rel not in ALLOWED_STATIC_FILES:
            self.send_response(404)
            self.send_header("Content-type", "text/plain; charset=utf-8")
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(b"Not found")
            return

        target = (STATIC_DIR / rel).resolve()
        if not target.is_relative_to(STATIC_DIR) or not target.is_file():
            self.send_response(404)
            self.send_header("Content-type", "text/plain; charset=utf-8")
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(b"Not found")
            return

        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self._send_security_headers()
        self.end_headers()
        self.wfile.write(data)


def run(server_class=HTTPServer, handler_class=MyServer, host='127.0.0.1', port=8080):
    logging.basicConfig(level=logging.INFO)
    server_address = (host, port)
    httpd = server_class(server_address, handler_class)
    logging.info('Starting httpd on %s:%s...\n', host, port)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    httpd.server_close()
    logging.info('Stopping httpd...\n')


if __name__ == '__main__':
    run()
