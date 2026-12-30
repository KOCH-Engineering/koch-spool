#!/usr/bin/env python3
"""KOCH Spool station – a small helper next to the printers.

It reads a DYMO USB scale (M5/M10/S-series, USB HID) and reads/writes OpenPrintTag NFC tags (ICODE SLIX2, ISO 15693)
on an ACS ACR1552U reader (PC/SC). The KOCH Spool app talks to it over the network:

  GET  /status            {"scale": {...}, "reader": {...}, "version": ...}
  GET  /scale             {"ok": true, "grams": 1234.0, "stable": true}  – or {"ok": false, "error": "..."}
  POST /tag/read          {"ok": true, "uid": "E004…", "data": "<hex of the whole user memory>"}
  POST /tag/write         body {"data": "<hex>"} – writes it block by block and reads it back to check

Every call needs the header  X-Station-Key: <key>  (the key is in /etc/koch-station.key, shown by the installer).
Only the Python standard library and pyscard (python3-pyscard) are used.
KOCH Spool Tracker – PolyForm Noncommercial 1.0.0 – Copyright (c) 2026 Henrik J. Koch, KOCH Engineering, Denmark
"""
import glob
import hmac
import json
import os
import struct
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "8"
PORT = int(os.environ.get("STATION_PORT", "8765"))
KEY_FILE = os.environ.get("STATION_KEY_FILE", "/etc/koch-station.key")
DYMO_VID = 0x0922
BLOCK = 4
LOCK = threading.Lock()        # one NFC operation at a time


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ------------------------------------------------------------------ DYMO USB scale (HID, 6-byte reports)
_LAST_UNIT: dict = {}
UNITS = {2: ("g", 1.0), 3: ("kg", 1000.0), 11: ("oz", 28.349523125), 12: ("lb", 453.59237)}


def parse_dymo_full(rep):
    """[report id, status, unit, exponent, low, high] → {grams, stable, unit, value} or {error}.
    status 2 = zero, 4 = positive and stable, 5 = negative, 3 = moving, 6 = over capacity;
    unit 2 = g, 3 = kg, 11 = oz, 12 = lb – 'value' is what the scale's own display shows, in its unit."""
    if len(rep) < 6:
        return {"error": "short report"}
    if rep[0] != 3:                                     # only report 3 is a weight; the scale also sends other reports
        return {"error": "skip"}
    status, unit, exp = rep[1], rep[2], struct.unpack("b", bytes([rep[3]]))[0]
    raw = rep[4] + 256 * rep[5]
    if unit not in UNITS:
        return {"error": f"unknown unit {unit}"}
    name, per = UNITS[unit]
    if status == 2:
        # at zero (e.g. right after switching on) the scale reports oz whatever its display shows –
        # keep the unit of the last real weighing, or grams if nothing has been weighed yet
        name, per = _LAST_UNIT.get("u") or UNITS[2]
    elif status in (3, 4, 5):
        _LAST_UNIT["u"] = (name, per)
    if status == 6:
        return {"error": "over capacity", "unit": name}
    # DYMO scales send exponent -1 (0xFF) in every mode, but in gram mode the number is whole grams
    # (206 g arrives as 206 with exponent -1); in oz/lb mode it is tenths.
    value = 0.0 if status == 2 else float(raw) if unit == 2 else raw * (10 ** exp)
    if status == 5:
        value = -value
    return {"grams": round(value * per, 1), "stable": status in (2, 4, 5), "unit": name, "value": round(value, 2)}


def parse_dymo(rep):
    """→ grams (or None), stable, error – kept for the tests and older callers."""
    r = parse_dymo_full(rep)
    return r.get("grams"), r.get("stable", False), r.get("error")


def find_dymo():
    for d in glob.glob("/sys/class/hidraw/hidraw*"):
        try:
            uev = open(os.path.join(d, "device", "uevent")).read()
        except OSError:
            continue
        for line in uev.splitlines():
            if line.startswith("HID_ID="):              # HID_ID=0003:00000922:00008003
                parts = line.split("=")[1].split(":")
                if len(parts) == 3 and int(parts[1], 16) == DYMO_VID:
                    return "/dev/" + os.path.basename(d)
    return None


_SCALE_PREV: dict = {}


def read_scale(timeout=1.5):
    dev = find_dymo()
    if not dev:
        return {"ok": False, "error": "Ingen DYMO-vægt fundet – er den sat i og tændt? (den slukker selv efter 3 minutter)"}
    try:
        fd = os.open(dev, os.O_RDONLY | os.O_NONBLOCK)
    except OSError as e:
        return {"ok": False, "error": f"Kan ikke åbne vægten ({dev}): {e}"}
    try:
        end, last = time.time() + timeout, None
        while time.time() < end:
            try:
                rep = os.read(fd, 64)
            except BlockingIOError:
                time.sleep(0.05)
                continue
            r = parse_dymo_full(rep)
            err, g = r.get("error"), r.get("grams")
            if err == "skip" or (g is not None and abs(g) > 50000):   # not a weight, or a garbled one: wait for the next
                continue
            cur = {"ok": err is None, **{k: v for k, v in r.items() if k != "error"}, **({"error": err} if err else {})}
            # settled = two reports in a row with the same reading (a single odd report is never passed on as settled)
            if cur.get("stable") and last and last.get("_maybe") and last.get("grams") == g and last.get("unit") == cur.get("unit"):
                _SCALE_PREV["r"] = cur
                return cur
            if cur.get("stable"):
                cur = {**cur, "stable": False, "_maybe": True}
            last = cur
        if last and last.get("_maybe"):
            last.pop("_maybe")                                 # only one report came: settled if it matches the last call's
            p = _SCALE_PREV.get("r") or {}
            last["stable"] = p.get("grams") == last.get("grams") and p.get("unit") == last.get("unit")
        if last:
            _SCALE_PREV["r"] = last
        return last or {"ok": False, "error": "Vægten sender ikke noget – tryk på dens tænd-knap"}
        return last or {"ok": False, "error": "Vægten sender ikke noget – tryk på dens tænd-knap"}
    finally:
        os.close(fd)


# ------------------------------------------------------------------ ACS ACR1552U, ISO 15693 tags through PC/SC
def apdu_read(block):
    return [0xFF, 0xB0, block & 0xFF, 0x00, BLOCK]               # Read Binary, ISO 15693 family


def apdu_write(block, data4):
    return [0xFF, 0xD6, block & 0xFF, 0x00, BLOCK] + list(data4)  # Update Binary, ISO 15693 family


class Reader:
    def _conn(self):
        from smartcard.System import readers
        rs = [r for r in readers() if "ACR1552" in str(r) and "SAM" not in str(r)] or readers()
        if not rs:
            raise RuntimeError("Ingen NFC-læser fundet – er ACR1552U sat i?")
        c = rs[0].createConnection()
        try:
            c.connect()
        except Exception as e:  # noqa: BLE001
            raise RuntimeError("Intet tag på læseren – læg rullens tag på den") from e
        return c, str(rs[0])

    @staticmethod
    def _tx(c, apdu, what):
        data, sw1, sw2 = c.transmit(apdu)
        if (sw1, sw2) != (0x90, 0x00):
            raise RuntimeError(f"{what} fejlede (svar {sw1:02X}{sw2:02X})")
        return bytes(data)

    def info(self):
        try:
            from smartcard.System import readers
            rs = [str(r) for r in readers()]
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": f"PC/SC svarer ikke: {e}"}
        return {"ok": bool(rs), "readers": rs, **({} if rs else {"error": "Ingen NFC-læser fundet"})}

    def read(self, blocks=80):
        with LOCK:
            c, name = self._conn()
            try:
                uid = self._tx(c, [0xFF, 0xCA, 0x00, 0x00, 0x00], "Læs UID").hex().upper()
                out = bytearray()
                for b in range(blocks):
                    try:
                        out += self._tx(c, apdu_read(b), f"Læs blok {b}")
                    except RuntimeError:
                        if b == 0:
                            raise
                        break                             # end of the tag's memory
                return {"ok": True, "uid": uid, "data": out.hex(), "reader": name}
            finally:
                c.disconnect()

    def write(self, data):
        if len(data) % BLOCK:
            data = data + b"\x00" * (BLOCK - len(data) % BLOCK)
        with LOCK:
            c, name = self._conn()
            try:
                uid = self._tx(c, [0xFF, 0xCA, 0x00, 0x00, 0x00], "Læs UID").hex().upper()
                for b in range(len(data) // BLOCK):
                    chunk = data[b * BLOCK:(b + 1) * BLOCK]
                    for attempt in range(3):
                        try:
                            self._tx(c, apdu_write(b, chunk), f"Skriv blok {b}")
                            break
                        except RuntimeError:
                            if attempt == 2:
                                raise
                            time.sleep(0.05)
                back = bytearray()
                for b in range(len(data) // BLOCK):
                    back += self._tx(c, apdu_read(b), f"Læs blok {b}")
                if bytes(back) != bytes(data):
                    raise RuntimeError("Tagget blev skrevet, men det læste ikke det samme tilbage – prøv igen")
                return {"ok": True, "uid": uid, "bytes": len(data), "reader": name}
            finally:
                c.disconnect()


READER = Reader()


# ------------------------------------------------------------------ the web interface the app uses
def _key():
    try:
        return open(KEY_FILE).read().strip()
    except OSError:
        return ""


INFO_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>KOCH Spool station</title><style>body{font-family:system-ui,sans-serif;color:#1f2933;background:#f4f5f7;margin:0;display:grid;place-items:center;min-height:100vh}
.c{background:#fff;border:1px solid #e3e6ea;border-radius:12px;padding:1.4rem 1.6rem;max-width:30rem}h1{font-size:1.2rem;margin:0 0 .3rem}
.v{display:inline-block;background:#1f2933;color:#fff;border-radius:6px;padding:.05rem .45rem;font-size:.85rem;font-family:monospace;margin-left:.3rem}
p{margin:.5rem 0;line-height:1.45}.m{color:#6b7682;font-size:.9rem}a{color:#b8470a}</style></head><body><div class="c">
<h1>KOCH Spool station <span class="v">v{v}</span></h1>
<p>The station is running. It has no page of its own – it is used from the KOCH Spool Tracker app:
<b>Settings → Printers &amp; devices → KOCH Spool station</b> shows the scale live and reads and writes NFC tags.</p>
<p class="m">Stationen kører. Den bruges fra KOCH Spool Tracker-appen: <b>Indstillinger → Printere og udstyr → KOCH Spool-station</b>.</p>
<p class="m"><a href="https://koch-engineering.github.io/koch-spool/docs/install/#koch-spool-station-scale-nfc-tags">Setup guide ↗</a></p>
</div></body></html>"""


class H(BaseHTTPRequestHandler):
    server_version = "KOCHStation/" + VERSION

    def log_message(self, fmt, *a):
        pass

    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _auth(self):
        k = _key()
        if not k or not hmac.compare_digest(self.headers.get("X-Station-Key", ""), k):
            time.sleep(0.5)
            self._send(401, {"ok": False, "error": "Forkert stationsnøgle"})
            return False
        return True

    def do_GET(self):
        if self.path in ("/", "/index.html"):          # someone opened the station's address in a browser
            b = INFO_PAGE.replace("{v}", VERSION).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            return self.wfile.write(b)
        if self.path == "/health":
            return self._send(200, {"ok": True, "version": VERSION})
        if not self._auth():
            return
        if self.path == "/scale":
            return self._send(200, read_scale())
        if self.path == "/status":
            return self._send(200, {"ok": True, "version": VERSION, "scale": read_scale(0.8), "reader": READER.info()})
        self._send(404, {"ok": False, "error": "ukendt adresse"})

    def do_POST(self):
        if not self._auth():
            return
        n = min(int(self.headers.get("Content-Length") or 0), 8192)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._send(400, {"ok": False, "error": "ugyldig JSON"})
        try:
            if self.path == "/update":                  # fetch a newer program now (the same job the hourly timer runs)
                subprocess.Popen(["systemctl", "start", "--no-block", "koch-station-update.service"])
                log("update asked for by the app")
                return self._send(200, {"ok": True, "version": VERSION})
            if self.path == "/tag/read":
                return self._send(200, READER.read())
            if self.path == "/tag/write":
                data = bytes.fromhex(str(body.get("data") or ""))
                if not 8 <= len(data) <= 2048:
                    return self._send(400, {"ok": False, "error": "data mangler eller er for stor"})
                r = READER.write(data)
                log("wrote", r["bytes"], "bytes to", r["uid"])
                return self._send(200, r)
        except RuntimeError as e:
            return self._send(200, {"ok": False, "error": str(e)})
        except Exception as e:  # noqa: BLE001
            log("error:", repr(e))
            return self._send(200, {"ok": False, "error": f"Stationsfejl: {e}"})
        self._send(404, {"ok": False, "error": "ukendt adresse"})


def main():
    if not _key():
        sys.exit(f"Stationsnøglen mangler i {KEY_FILE}")
    log(f"KOCH Spool station {VERSION} lytter på port {PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()


if __name__ == "__main__":
    main()
