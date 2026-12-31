# Copy this file to `wifi_config.py` (git-ignored) and fill in your local credentials.
# IMPORTANT: Never commit `wifi_config.py` to Git!

# "sta" = connect ESP32 to an existing 2.4GHz WiFi router / Windows Mobile Hotspot
# "ap"  = ESP32 creates its own WiFi network (192.168.4.1), ideal for classroom demos
WIFI_MODE = "sta"

WIFI_SSID = "YOUR_2_4GHZ_WIFI_NAME"
WIFI_PASSWORD = "YOUR_WIFI_PASSWORD"

# Used only when WIFI_MODE = "ap"
AP_SSID = "ESP32-Elevator"
AP_PASSWORD = "elevator123"

# Optional Bearer token for API authentication (leave "" to disable during local dev).
API_TOKEN = ""

# HTTP server port on the ESP32.
HTTP_PORT = 80

# Waveshare ESP32-S3-Zero onboard WS2812 RGB status LED (GPIO21).
ENABLE_LED = True
LED_PIN = 21
