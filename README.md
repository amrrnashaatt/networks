# CN-Team32 — ESP32 Controller

CSEN B403 Introduction to Communication Networks, Winter 2026.
Team members: Amr Nashaat (22002462), Yassin Tawfik (22002540), Eyad Saleh (22002465)

The ESP32 creates its own WPA2 Wi-Fi network and runs a TCP/HTTP server we wrote
ourselves on top of MicroPython's `socket` module. Registered phones open a dashboard
at `http://192.168.4.1/` that switches the built-in LED on and off, shows how many
times the touch wire (GPIO 4) was touched, and lists the connected devices. Any
device whose MAC address is not on our allow-list gets `403 Forbidden`.

## Repository layout

```
esp32/
  main.py            entry point, runs on boot, wires the layers together
  config.py          team number, Wi-Fi password, pins, thresholds
  wifi_ap.py         Network & Link layer: access point, DHCP, MAC<->IP lookup
  http_server.py     Transport (TCP socket loop) + Application (HTTP, JSON API)
  access_control.py  MAC allow-list, saved in allowlist.json
  hardware.py        LED on GPIO 2, touch counter on GPIO 4
  index.html         dashboard (HTML + CSS + JavaScript) served by the ESP32
  allowlist.json     registered MAC addresses
README.md
```

## Setup steps

1. Install [Thonny](https://thonny.org). Plug in the ESP32 with a **data** USB cable.
2. Thonny → *Tools → Options → Interpreter* → "MicroPython (ESP32)" →
   *Install or update MicroPython* → pick the port, variant *Espressif • ESP32 / WROOM*,
   version **1.29.0 or newer** → *Install*.
3. Check the version in the Thonny shell: `import os; os.uname()`.
4. Edit `esp32/config.py`: set `TEAM_NUMBER` and `WIFI_PASSWORD` (≥ 8 characters).
5. In Thonny's file panel (*View → Files*), select all files in `esp32/`,
   right-click → *Upload to /*.
6. Press the board's **EN/RST** button. The shell shows the touch baseline,
   `Access point up: CN-Team32` and `TCP server listening on port 80`.
7. On each phone: turn off mobile data, join `CN-Team32`, and set the phone to use its
   **real MAC** for this network (iPhone: *Private Wi-Fi Address → Off*;
   Android: *Privacy → Use device MAC*). Open `http://192.168.4.1/`.
8. The first phone gets the 403 page showing its MAC. Add it to `allowlist.json`,
   upload the file again and reset the board. Further devices can then be added
   from the dashboard ("Add to allow-list").

## API

| Request | Reply |
|---|---|
| `GET /api/status` | `200 {"led": "on"/"off", "touches": N}` |
| `POST /api/led` body `{"state": "on"}` or `{"state": "off"}` | `200 {"led": "on"}` |
| `GET /api/clients` | `200 [{"mac", "ip", "allowed"}, ...]` |
| `POST /api/allow` body `{"mac": "aa:bb:..."}` *(extra)* | `200 {"allowed": [...]}` |
| `POST /api/remove` body `{"mac": "aa:bb:..."}` *(extra)* | `200 {"allowed": [...]}` |

Status codes: `400` if the body is not JSON or `state`/`mac` is invalid, `403` if the
client is not on the allow-list (checked **before** routing, for pages and API),
`404` for any other path or method.

## Design decisions, layer by layer

### Network and Link layer: Wi-Fi, WPA2, IP and DHCP
- The ESP32 runs in **access-point mode** (`network.WLAN(network.AP_IF)`), so no
  university Wi-Fi or internet is needed. SSID `CN-Team32`, `authmode=AUTH_WPA2_PSK`:
  traffic between the phones and the board is encrypted with a key derived from our
  password, and only people who know the password can associate.
- The ESP32 is `192.168.4.1/24` and acts as the gateway. Its built-in **DHCP server**
  gives each phone an address from `192.168.4.2` upward.
- Each station associates at the link layer with its MAC address. MicroPython 1.29+
  `ap.status('stations')` returns every station's MAC **together with the IP its DHCP
  lease gave it**. `wifi_ap.mac_for_ip()` uses this table to map the source IP of a TCP
  connection back to a MAC. Older versions return only MACs, so this mapping would be
  impossible, which is why 1.29 is required.

### Transport layer: TCP and our server loop
- One listening TCP socket bound to `0.0.0.0:80`, `listen(5)`, `SO_REUSEADDR`.
- The loop is sequential: `accept()` → read one request → send one reply → `close()`.
  Every reply has `Connection: close`. A request takes only a few milliseconds, and
  the dashboards poll every 0.5 s, so two phones and a laptop are served concurrently
  in practice, while waiting connections sit in the listen backlog. We chose this over
  threads because it uses little RAM and has no shared-state races.
- **Robustness:** each client socket has a 3 s timeout. Every client is handled inside
  `try/except/finally`, and `recv()` returning `b""` (peer closed) ends that client only.
  A client that disconnects mid-request (e.g. `nc`, Ctrl+C) is logged as `DROP` and
  the loop continues.
- The touch pin is sampled by a hardware **Timer** every 100 ms, independent of the
  server loop, so touches are not missed while a request is being handled.

### Application layer: HTTP and the JSON API
- We parse HTTP ourselves. The request line gives the method and path, the query string
  is ignored, and the headers are read until the empty line `\r\n\r\n`.
  `Content-Length` decides how many body bytes to read.
- Routing on `(method, path)`. Bodies are parsed with `json.loads`. A parse error, or a
  `state` other than `"on"`/`"off"`, gives `400`.
- The dashboard (`index.html`) is stored on the ESP32's flash and served at `/`.
  JavaScript polls `GET /api/status` every **500 ms** and `GET /api/clients` every 3 s.
  This is how a change made on one phone, or a touch, appears on all phones well within
  2 s. The buttons send `POST /api/led` with a JSON body.
- **Monitoring:** one serial line per request, e.g.
  `ALLOW 192.168.4.2 aa:bb:cc:dd:ee:ff GET /api/status 200`.

## MAC-based access control

**How it works.** For every request, the server takes the client's source IP from
`accept()`, looks up the MAC for that IP in the AP's station table, and checks it
against `allowlist.json`. If the MAC is unknown or not listed, the reply is `403`.
That is an HTML page showing the device's MAC for normal pages, or JSON for `/api/...`.
Registered users can add or remove MACs from the dashboard. The list is saved to flash,
so it survives reboots.

**Limitations:**
1. **MAC spoofing.** A MAC address is sent in clear text in every Wi-Fi frame. An
   attacker who knows the WPA2 password can sniff an allowed MAC and copy it.
2. **Private/random MAC addresses.** Modern phones randomize their MAC per network, and
   some rotate it over time. The user must turn this off, or they lock themselves out.
3. **It is identification, not authentication.** No secret is proven. Anyone who can
   use an allowed device, or join with its MAC, is "allowed". No user accounts, no
   passwords, no HTTPS: HTTP traffic is readable by anyone else on the WPA2 network.
4. **Only works on the local link.** MACs are only visible inside one layer-2 network.
   Behind a router, the server would only see the router's MAC.
5. **Shared IP during DHCP changes.** If a lease changes or the station table is
   briefly out of date, a legitimate device can be refused (we refuse whenever the MAC
   is unknown).

## Performance evaluation

### 1. Latency: round-trip time of `GET /api/status`
Measured on the phone with the dashboard's *Measure latency* button
(`performance.now()` before and after `fetch()`, 10 samples each).

| Position | Samples (ms) | Average | Average without 1st sample |
|---|---|---|---|
| 1 m from ESP32 | 269, 57, 55, 42, 35, 37, 60, 41, 43, 48 | 68.7 ms | **46.4 ms** |
| Far end of room (3.5 m) | 2376, 158, 83, 50, 51, 61, 42, 108, 40, 50 | 301.9 ms | **71.4 ms** |

**Comparison.** In steady state the far phone is about 25 ms (~54%) slower than the
near phone, and its samples vary more (40–158 ms vs 35–60 ms). With a weaker signal,
Wi-Fi drops to a lower data rate and more frames need retransmission, so each request
and reply takes longer.

In both runs the **first** request is much slower (269 ms and 2376 ms). The phone's
Wi-Fi radio sleeps when idle (power-save mode) and has to wake up before the first
packet goes through. At 3.5 m this took much longer, likely because of retries at the
weaker signal. After that the radio stays awake and latency is stable.

Our server handles one connection at a time, so a request that arrives while another
client is being served waits a few ms in the listen backlog. This adds small
variation between samples.

### 2. Touch delay: from touching the wire until the counter goes up
Filmed the wire end and the dashboard (laptop browser, same page and same 500 ms
polling as on the phones) together at 60 fps, and read the video frame by frame:
the frame where the fingers close on the wire → the first frame where the counter
shows the new number (±50 ms).

| Touch | Counter | Delay |
|---|---|---|
| 1 | 16 → 17 | 320 ms |
| 2 | 17 → 18 | 330 ms |
| 3 | 18 → 19 | 530 ms |
| 4 | 19 → 20 | 370 ms |
| 5 | 20 → 21 | 80 ms |
| 6 | 21 → 22 | 250 ms |
| 7 | 22 → 23 | 480 ms |
| 8 | 23 → 24 | 220 ms |
| 9 | 24 → 25 | 320 ms |
| 10 | 25 → 26 | 430 ms |
| **Average** | | **≈ 330 ms** (range 80–530 ms) |

Every touch added exactly one to the counter, and every one appeared well within
the 2-second requirement.

**Comparison with the polling interval.** The delay is the sum of three parts:
1. **Touch sampling:** the ESP32 reads the pin every 100 ms → 0–100 ms wait.
2. **Dashboard polling:** the page asks `GET /api/status` every 500 ms → 0–500 ms wait.
   This is the biggest part.
3. **Network round trip:** ≈ 50–70 ms (see the latency measurement above).

So the expected delay is ≈ 50–650 ms, ≈ 350 ms on average. Our measured values
(80–530 ms, average ≈ 330 ms) match this. The spread between touches comes from
where each touch falls in the 500 ms polling cycle: touch 5 happened just before a
poll (80 ms), touch 3 just after one (530 ms). Polling faster would lower the delay
but load the ESP32 and the Wi-Fi more. A push method (WebSockets or Server-Sent
Events) would remove the polling wait completely.

## Contributions
- Amr Nashaat: Wi-Fi access point, MAC/IP lookup, access control, performance measurements, README
- Yassin Tawfik: TCP server loop, HTTP parsing, JSON API, status codes
- Eyad Saleh: hardware (LED, touch counter), dashboard HTML/CSS/JS
