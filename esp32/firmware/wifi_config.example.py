# Copy this file to `wifi_config.py` (git-ignored) and fill in your local credentials.
# IMPORTANT: Never commit `wifi_config.py` to Git!

WIFI_SSID = "YOUR_2_4GHZ_WIFI_NAME"
WIFI_PASSWORD = "YOUR_WIFI_PASSWORD"

# Optional Bearer token for API authentication (leave "" to disable during local dev).
API_TOKEN = ""

# HTTP server port on the ESP32.
HTTP_PORT = 80

# Waveshare ESP32-S3-Zero onboard WS2812 RGB status LED (GPIO21).
ENABLE_LED = True
LED_PIN = 21
