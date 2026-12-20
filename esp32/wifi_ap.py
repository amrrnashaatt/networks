# wifi_ap.py - Network & Link layer.
#
# The ESP32 becomes a Wi-Fi ACCESS POINT (like a home router):
#   - WPA2-PSK encryption with our password
#   - its own IP is 192.168.4.1
#   - its built-in DHCP server hands out 192.168.4.2, .3, ... to phones
# MicroPython 1.29+ can tell us, for every connected station, its MAC address
# AND the IP address the DHCP server gave it. That (MAC, IP) pair is what our
# access control is built on.

import network
import config


def start_access_point():
    ap = network.WLAN(network.AP_IF)
    ap.active(True)
    ap.config(essid=config.WIFI_SSID,
              password=config.WIFI_PASSWORD,
              authmode=network.AUTH_WPA2_PSK)
    while not ap.active():
        pass
    print("Access point up:", config.WIFI_SSID)
    print("IP config (ip, mask, gateway, dns):", ap.ifconfig())
    return ap


def mac_to_str(raw):
    # b'\xaa\xbb\xcc\xdd\xee\xff' -> "aa:bb:cc:dd:ee:ff"
    return ":".join("%02x" % b for b in raw)


def connected_stations(ap):
    """Return a list of (mac, ip) for every device associated with the AP.

    ap.status('stations') gives one entry per station. On MicroPython 1.29+
    for ESP32 each entry contains the raw 6-byte MAC and the station's IP.
    We read the entry field by field so small format differences between
    versions do not break us. ip is None if the station has no lease yet.
    """
    result = []
    try:
        stations = ap.status("stations")
    except Exception:
        return result
    for entry in stations:
        fields = entry if isinstance(entry, (tuple, list)) else (entry,)
        mac = None
        ip = None
        for f in fields:
            if isinstance(f, (bytes, bytearray)) and len(f) == 6:
                mac = mac_to_str(f)
            elif isinstance(f, (bytes, bytearray)) and len(f) == 4:
                ip = ".".join(str(b) for b in f)
            elif isinstance(f, str) and f.count(".") == 3:
                ip = f
        if mac:
            result.append((mac, ip))
    return result


def mac_for_ip(ap, ip):
    # Find which MAC address owns this IP. None = unknown -> request refused.
    for mac, station_ip in connected_stations(ap):
        if station_ip == ip:
            return mac
    return None
