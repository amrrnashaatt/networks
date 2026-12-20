# access_control.py - the MAC allow-list.
#
# Only devices whose MAC address is in allowlist.json may use the dashboard
# or the API. The list is saved to flash, so it survives a reboot.

import json
import config


def normalize_mac(mac):
    """Return "aa:bb:cc:dd:ee:ff" or None if the text is not a valid MAC."""
    if not isinstance(mac, str):
        return None
    mac = mac.strip().lower().replace("-", ":")
    parts = mac.split(":")
    if len(parts) != 6:
        return None
    for p in parts:
        if len(p) != 2:
            return None
        try:
            int(p, 16)
        except ValueError:
            return None
    return mac


class AllowList:
    def __init__(self):
        self.macs = set()
        self.load()

    def load(self):
        try:
            with open(config.ALLOWLIST_FILE) as f:
                data = json.load(f)
            for m in data.get("allowed", []):
                m = normalize_mac(m)
                if m:
                    self.macs.add(m)
        except Exception as e:  # missing or broken file -> start empty
            print("allowlist not loaded:", e)
        print("Allowed MACs:", sorted(self.macs))

    def save(self):
        with open(config.ALLOWLIST_FILE, "w") as f:
            json.dump({"allowed": sorted(self.macs)}, f)

    def is_allowed(self, mac):
        # Unknown MAC (None) is never allowed: the project says we must refuse.
        return mac is not None and mac in self.macs

    def add(self, mac):
        self.macs.add(mac)
        self.save()

    def remove(self, mac):
        self.macs.discard(mac)
        self.save()
