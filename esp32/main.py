# main.py - runs automatically every time the ESP32 boots.
# It just wires the layers together:
#   hardware (LED + touch)  ->  Wi-Fi access point  ->  allow-list  ->  HTTP server

import os
import gc
from hardware import Hardware
from wifi_ap import start_access_point, mac_for_ip, connected_stations
from access_control import AllowList
from http_server import HttpServer

print("MicroPython version:", os.uname().release)   # must be 1.29.0 or newer
gc.collect()

hw = Hardware()
ap = start_access_point()
allow = AllowList()
server = HttpServer(ap, hw, allow, mac_for_ip, connected_stations)
server.serve_forever()
