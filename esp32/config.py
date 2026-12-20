# config.py - all settings in one place.
# Change TEAM_NUMBER and WIFI_PASSWORD before uploading to the ESP32.

TEAM_NUMBER = "NN"                    # <-- put your team number here, e.g. "07"
WIFI_SSID = "CN-Team" + TEAM_NUMBER   # network name required by the project
WIFI_PASSWORD = "change-me-123"       # <-- WPA2 password, must be at least 8 characters

HTTP_PORT = 80             # project requires TCP port 80
CLIENT_TIMEOUT_S = 3       # a client that sends nothing for 3 s is dropped

LED_PIN = 2                # built-in LED of the ESP32 dev board
TOUCH_PIN = 4              # jumper wire goes into GPIO 4 (the touch pad)
TOUCH_PERIOD_MS = 100      # read the touch pin 10 times per second
TOUCH_ON = 0.30            # reading moved >30% from baseline  -> finger is on the wire
TOUCH_OFF = 0.15           # reading back within 15% of baseline -> finger released

ALLOWLIST_FILE = "allowlist.json"
