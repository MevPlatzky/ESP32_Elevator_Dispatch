# MicroPython HTTP+JSON Smart Elevator Allocator Server for ESP32-S3-Zero.
# Implements GET /health, POST /config, POST /allocate per docs/05_API.md.
import gc
import socket
import time

import network

try:
    import ujson as json
except ImportError:
    import json

import wifi_config
from allocator_service import ElevatorAllocatorService

STATUS_TEXT = {
    200: "OK",
    400: "Bad Request",
    401: "Unauthorized",
    404: "Not Found",
    405: "Method Not Allowed",
    409: "Conflict",
    422: "Unprocessable Entity",
    500: "Internal Server Error",
}


class StatusLed:
    """Optional WS2812 RGB status LED helper for Waveshare ESP32-S3-Zero (GPIO21)."""

    def __init__(self, enabled=True, pin_num=21):
        self._np = None
        if not enabled:
            return
        try:
            import machine
            import neopixel

            self._np = neopixel.NeoPixel(machine.Pin(pin_num), 1)
        except Exception:
            self._np = None

    def set_color(self, r, g, b):
        if self._np is None:
            return
        try:
            self._np[0] = (r, g, b)
            self._np.write()
        except Exception:
            pass


def start_ap(ssid, password, led):
    ap = network.WLAN(network.AP_IF)
    ap.active(False)
    time.sleep_ms(200)
    ap.active(True)
    time.sleep_ms(200)
    if password and len(password) >= 8:
        ap.config(essid=ssid, password=password, authmode=network.AUTH_WPA_WPA2_PSK)
    else:
        ap.config(essid=ssid, authmode=network.AUTH_OPEN)
    ip = ap.ifconfig()[0]
    print("WiFi AP started! SSID:", ssid, "| ESP32 IP:", ip)
    led.set_color(0, 20, 0)  # Green = ready
    return ip


def connect_wifi(ssid, password, led, timeout_s=25):
    wlan = network.WLAN(network.STA_IF)
    wlan.active(False)
    time.sleep_ms(200)
    wlan.active(True)
    time.sleep_ms(200)
    try:
        # Disable modem sleep and cap TX power for stable Waveshare ESP32-S3-Zero RF.
        wlan.config(pm=wlan.PM_NONE)
    except Exception:
        pass
    try:
        wlan.config(txpower=8.5)
    except Exception:
        pass
    if not wlan.isconnected():
        print("Connecting to WiFi:", ssid)
        led.set_color(0, 0, 20)  # Blue = connecting
        wlan.connect(ssid, password)
        start = time.ticks_ms()
        while not wlan.isconnected():
            if time.ticks_diff(time.ticks_ms(), start) > timeout_s * 1000:
                led.set_color(25, 0, 0)  # Red = failed
                raise RuntimeError("WiFi connection timed out.")
            time.sleep_ms(250)
    ip = wlan.ifconfig()[0]
    print("WiFi connected! ESP32 IP:", ip)
    led.set_color(0, 20, 0)  # Green = ready
    return ip


def _recv_http_request(conn):
    """Read HTTP request headers and full Content-Length body from a socket."""
    buf = b""
    while b"\r\n\r\n" not in buf:
        chunk = conn.recv(1024)
        if not chunk:
            return None, None, None, None
        buf += chunk
        if len(buf) > 32768:
            break

    header_end = buf.find(b"\r\n\r\n")
    if header_end == -1:
        return None, None, None, None

    header_bytes = buf[:header_end]
    body = buf[header_end + 4 :]

    lines = header_bytes.decode("utf-8", "ignore").split("\r\n")
    if not lines:
        return None, None, None, None

    parts = lines[0].split(" ")
    if len(parts) < 2:
        return None, None, None, None
    method = parts[0].upper()
    path = parts[1].split("?")[0]

    headers = {}
    for line in lines[1:]:
        sep = line.find(":")
        if sep != -1:
            key = line[:sep].strip().lower()
            val = line[sep + 1 :].strip()
            headers[key] = val

    content_len = 0
    if "content-length" in headers:
        try:
            content_len = int(headers["content-length"])
        except ValueError:
            content_len = 0

    while len(body) < content_len:
        chunk = conn.recv(min(2048, content_len - len(body)))
        if not chunk:
            break
        body += chunk

    return method, path, headers, body[:content_len]


def _send_json(conn, status_code, payload):
    body = json.dumps(payload).encode("utf-8")
    reason = STATUS_TEXT.get(status_code, "Error")
    header = (
        "HTTP/1.1 %d %s\r\n"
        "Content-Type: application/json\r\n"
        "Content-Length: %d\r\n"
        "Connection: close\r\n\r\n"
    ) % (status_code, reason, len(body))
    conn.sendall(header.encode("utf-8"))
    conn.sendall(body)


def _check_auth(headers, expected_token):
    if not expected_token:
        return True
    auth = headers.get("authorization", "")
    return auth == ("Bearer " + expected_token)


def serve():
    led = StatusLed(
        enabled=getattr(wifi_config, "ENABLE_LED", True),
        pin_num=getattr(wifi_config, "LED_PIN", 21),
    )
    mode = str(getattr(wifi_config, "WIFI_MODE", "sta")).lower()
    if mode == "ap":
        ap_ssid = getattr(wifi_config, "AP_SSID", "ESP32-Elevator")
        ap_password = getattr(wifi_config, "AP_PASSWORD", "elevator123")
        ip = start_ap(ap_ssid, ap_password, led)
    else:
        ip = connect_wifi(wifi_config.WIFI_SSID, wifi_config.WIFI_PASSWORD, led)
    port = int(getattr(wifi_config, "HTTP_PORT", 80))
    api_token = getattr(wifi_config, "API_TOKEN", "")

    service = ElevatorAllocatorService()
    addr = socket.getaddrinfo("0.0.0.0", port)[0][-1]
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(addr)
    srv.listen(4)
    print("Smart Elevator ESP32 server listening on http://%s:%d" % (ip, port))

    req_count = 0
    while True:
        conn = None
        try:
            conn, _client = srv.accept()
            conn.settimeout(3.0)
            method, path, headers, body = _recv_http_request(conn)
            if method is None:
                continue

            if not _check_auth(headers, api_token):
                _send_json(conn, 401, {"error": "Unauthorized"})
                continue

            if path == "/health":
                if method != "GET":
                    _send_json(conn, 405, {"error": "Method not allowed"})
                else:
                    code, resp = service.handle_health()
                    _send_json(conn, code, resp)
            elif path == "/config":
                if method != "POST":
                    _send_json(conn, 405, {"error": "Method not allowed"})
                else:
                    led.set_color(20, 20, 0)  # Yellow = configuring
                    try:
                        payload = json.loads(body.decode("utf-8"))
                    except Exception:
                        _send_json(conn, 400, {"error": "Invalid JSON body"})
                        led.set_color(0, 20, 0)
                        continue
                    code, resp = service.handle_config(payload)
                    _send_json(conn, code, resp)
                    gc.collect()
                    led.set_color(0, 20, 0)
            elif path == "/allocate":
                if method != "POST":
                    _send_json(conn, 405, {"error": "Method not allowed"})
                else:
                    led.set_color(0, 15, 20)  # Cyan = allocating
                    try:
                        payload = json.loads(body.decode("utf-8"))
                    except Exception:
                        _send_json(conn, 400, {"error": "Invalid JSON body"})
                        led.set_color(0, 20, 0)
                        continue
                    code, resp = service.handle_allocate(payload)
                    _send_json(conn, code, resp)
                    req_count += 1
                    if req_count % 25 == 0:
                        gc.collect()
                    led.set_color(0, 20, 0)
            else:
                _send_json(conn, 404, {"error": "Not found"})
        except Exception as exc:
            print("Request handling error:", exc)
            led.set_color(25, 0, 0)
            if conn is not None:
                try:
                    _send_json(conn, 500, {"error": "Internal server error"})
                except Exception:
                    pass
            time.sleep_ms(100)
            led.set_color(0, 20, 0)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass


if __name__ == "__main__":
    serve()
