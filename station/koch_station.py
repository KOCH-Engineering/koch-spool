#!/usr/bin/env python3
"""KOCH Spool station – a small helper with a scale and an NFC reader.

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
import re
import html
import json
import os
import struct
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "19"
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


SCALE_MODEL: dict = {}   # the model the scale calls itself (HID_NAME, e.g. "DYMO M5 …" → "M5")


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
                    nm = next((x.split("=", 1)[1] for x in uev.splitlines() if x.startswith("HID_NAME=")), "")
                    m = re.search(r"\b([MS]\d{1,3})\b", nm)
                    SCALE_MODEL["m"] = m.group(1) if m else ""
                    return "/dev/" + os.path.basename(d)
    return None


_SCALE_PREV: dict = {}
_LAST_APP: dict = {}
LANG_FILE = "/opt/koch-station/lang"


def _app_lang():
    """The language the app uses – it tells the station with every call; kept in a file so a restart remembers it."""
    if not _LAST_APP.get("lang"):
        try:
            _LAST_APP["lang"] = open(LANG_FILE).read().strip()
        except OSError:
            _LAST_APP["lang"] = "en"
    return _LAST_APP["lang"]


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


INFO_PAGE = """<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>KOCH Spool station</title><style>body{font-family:system-ui,sans-serif;color:#1f2933;background:#f4f5f7;margin:0;display:grid;place-items:center;min-height:100vh}
.c{background:#fff;border:1px solid #e3e6ea;border-radius:12px;padding:1.6rem 1.8rem;max-width:30rem}.logo{height:3.4rem;display:block;margin-bottom:1rem}
h1{font-size:1.35rem;margin:0}.sw{display:flex;gap:.4rem;align-items:center;margin:.4rem 0 1rem}
.v{background:#1f2933;color:#fff;border-radius:6px;padding:.05rem .45rem;font-weight:700;font-size:.85rem;white-space:nowrap}
.p{display:inline-flex;align-items:center;gap:.3rem;border-radius:99px;padding:.05rem .55rem;font-size:.8rem;font-weight:600;white-space:nowrap;background:#e6f6ea;color:#2b8a3e;justify-self:start}.p.off{background:#fde8ef;color:#a61e4d}.p.up{background:#fff3e0;color:#b35c00}
.dev{display:grid;grid-template-columns:max-content max-content minmax(0,1fr);gap:.45rem .7rem;align-items:center;margin:0 0 1rem}.dev b{white-space:nowrap;font-weight:600}.dev .t{color:#6b7682;font-size:.9rem;min-width:0;overflow-wrap:anywhere}.d{flex:0 0 auto;width:.95em;height:.95em}
@media (max-width:520px){.dev .t:empty{display:none}.dev{grid-template-columns:max-content max-content}.dev .t{grid-column:2/-1;margin-top:-.35rem;white-space:normal}}
p{margin:.5rem 0;line-height:1.45}.path{display:inline-block;margin-top:.15rem}.path span{white-space:nowrap}.m{color:#6b7682;font-size:.9rem}a{color:#b8470a}</style></head><body><div class="c">
<img class="logo" alt="KOCH Spool" src="data:image/svg+xml;base64,{logo}">
<h1>KOCH Spool station</h1>
<div class="sw" id="sw">{sw}</div>
<div class="dev" id="dev">{devices}</div>
<p>{intro}<br><b class="path">{path}</b></p>
<p class="m"><a href="https://koch-engineering.github.io/koch-spool/docs/install/#koch-spool-station-scale-nfc-tags">{guide}</a></p>
</div>
<script>
// keep the rows up to date while the page is open (every 3 s)
const MOK = '<svg class="d" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>', MBAD = '<svg class="d" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/></svg>';
const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
setInterval(async () => {
  try {
    const r = await (await fetch("/devices", {cache: "no-store"})).json();
    document.getElementById("dev").innerHTML = r.devices.map((d) => `<b>${esc(d["{lang}"][0])}</b><span class="p${d.ok ? "" : " off"}">${d.ok ? MOK : MBAD}${esc(d["{lang}"][1])}</span><span class="t">${esc(d["{lang}"][2] || "")}</span>`).join("");
    document.getElementById("sw").innerHTML = r.sw_html;
  } catch (e) { /* the station is restarting */ }
}, 3000);
</script></body></html>""".replace("{logo}", "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9Ii01LjY1IC00LjA3IDMwNi40NyAxNjIuMDciIHJvbGU9ImltZyIgYXJpYS1sYWJlbD0iS09DSCBTcG9vbCI+PHRpdGxlPktPQ0ggU3Bvb2w8L3RpdGxlPjxwYXRoIGQ9Ik0xOC4xIDY3LjMgNTAuMiA5OS4zQzUyLjYgMTAxLjQgNTYuNDAwMDAwMDAwMDAwMDA2IDEwMS41IDU4LjYgOTkuNUM2MC43IDk3LjQgNjEuMCA5My4yIDU4LjgwMDAwMDAwMDAwMDAwNCA5MS4xTDMwLjQwMDAwMDAwMDAwMDAwMiA2MS4zTDU1LjgwMDAwMDAwMDAwMDAwNCAzNy4wOTk5OTk5OTk5OTk5OTRDNTguMiAzNS4wIDU4LjEgMzEuMCA1NS45MDAwMDAwMDAwMDAwMDYgMjguNTk5OTk5OTk5OTk5OTk0QzUzLjYgMjYuMjAwMDAwMDAwMDAwMDAzIDQ5LjgwMDAwMDAwMDAwMDAwNCAyNi4zOTk5OTk5OTk5OTk5OSA0Ny40MDAwMDAwMDAwMDAwMDYgMjguNUwxOC4xIDU2LjU5OTk5OTk5OTk5OTk5NFYzMy4yQzE4LjEgMjguNSAxNS4xMDAwMDAwMDAwMDAwMDEgMjUuODk5OTk5OTk5OTk5OTkgMTEuNCAyNS44OTk5OTk5OTk5OTk5OUM3LjcgMjUuODk5OTk5OTk5OTk5OTkgNC42MDAwMDAwMDAwMDAwMDA1IDI4LjUgNC42MDAwMDAwMDAwMDAwMDA1IDMzLjJWOTMuN0M0LjYwMDAwMDAwMDAwMDAwMDUgOTguNiA3LjcgMTAxLjAgMTEuNCAxMDEuMEMxNS4xMDAwMDAwMDAwMDAwMDEgMTAxLjAgMTguMSA5OC42IDE4LjEgOTMuN1oiIGZpbGw9IiMxZjI5MzMiIHN0cm9rZT0iIzFmMjkzMyIgc3Ryb2tlLXdpZHRoPSI0LjUwIiBzdHJva2UtbGluZWpvaW49InJvdW5kIi8+PGNpcmNsZSBjeD0iMTExLjM3IiBjeT0iNjMuNDUiIHI9IjM5LjgwIiBmaWxsPSIjMWYyOTMzIi8+PGNpcmNsZSBjeD0iMTExLjM3IiBjeT0iNjMuNDUiIHI9IjM2LjE0IiBmaWxsPSIjZTg1OTBjIi8+PGNpcmNsZSBjeD0iMTExLjM3IiBjeT0iNjMuNDUiIHI9IjI2LjcxIiBmaWxsPSJub25lIiBzdHJva2U9IiNhODQzMGEiIHN0cm9rZS13aWR0aD0iMi4zMCIvPjxjaXJjbGUgY3g9IjExMS4zNyIgY3k9IjYzLjQ1IiByPSIzMS40MiIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjYTg0MzBhIiBzdHJva2Utd2lkdGg9IjIuMzAiLz48Y2lyY2xlIGN4PSIxMTEuMzciIGN5PSI2My40NSIgcj0iMjIuMDAiIGZpbGw9IiMxZjI5MzMiLz48cGF0aCBkPSJNMTE2Ljg3IDQ2LjUxQTE3LjgxIDE3LjgxIDAgMCAxIDEyOC43OSA2Ny4xNUwxMjIuMTMgNjUuNzRBMTEuMDAgMTEuMDAgMCAwIDAgMTE0Ljc3IDUyLjk5WiIgZmlsbD0iI2ZmZmZmZiIvPjxwYXRoIGQ9Ik0xMjMuMjkgNzYuNjhBMTcuODEgMTcuODEgMCAwIDEgOTkuNDYgNzYuNjhMMTA0LjAxIDcxLjYyQTExLjAwIDExLjAwIDAgMCAwIDExOC43MyA3MS42MloiIGZpbGw9IiNmZmZmZmYiLz48cGF0aCBkPSJNOTMuOTUgNjcuMTVBMTcuODEgMTcuODEgMCAwIDEgMTA1Ljg3IDQ2LjUxTDEwNy45NyA1Mi45OUExMS4wMCAxMS4wMCAwIDAgMCAxMDAuNjEgNjUuNzRaIiBmaWxsPSIjZmZmZmZmIi8+PGNpcmNsZSBjeD0iMTExLjM3IiBjeT0iNjMuNDUiIHI9IjcuMzMiIGZpbGw9IiNmZmZmZmYiLz48cGF0aCBkPSJNMjE1LjcyMzkzMzUwNjUwMzAyIDMyLjNDMjExLjgyMzkzMzUwNjUwMyAyOC43MDAwMDAwMDAwMDAwMDMgMjA3LjAyMzkzMzUwNjUwMzAzIDI2LjA5OTk5OTk5OTk5OTk5NCAxOTYuNDIzOTMzNTA2NTAzMDMgMjUuODk5OTk5OTk5OTk5OTlDMTc1LjAyMzkzMzUwNjUwMzAzIDI2LjA5OTk5OTk5OTk5OTk5NCAxNjIuNDIzOTMzNTA2NTAzMDMgNDIuNSAxNjIuNDIzOTMzNTA2NTAzMDMgNjMuM0MxNjIuNDIzOTMzNTA2NTAzMDMgODQuMSAxNzQuNDIzOTMzNTA2NTAzMDMgMTAxLjAgMTk2LjQyMzkzMzUwNjUwMzAzIDEwMS4wQzIwOS42MjM5MzM1MDY1MDMwMiAxMDEuMCAyMTQuNTIzOTMzNTA2NTAzMDMgOTYuMCAyMTUuOTIzOTMzNTA2NTAzMDMgOTQuM0MyMTguMzIzOTMzNTA2NTAzIDkxLjQgMjE3LjUyMzkzMzUwNjUwMzAzIDg2LjkgMjE0LjYyMzkzMzUwNjUwMzAyIDg1LjVDMjExLjcyMzkzMzUwNjUwMzAyIDg0LjIgMjA4LjkyMzkzMzUwNjUwMzAzIDg1LjcgMjA2LjkyMzkzMzUwNjUwMzAzIDg3LjJDMjAzLjUyMzkzMzUwNjUwMzAzIDg5LjUgMTk5LjQyMzkzMzUwNjUwMzAzIDkwLjYgMTk2LjQyMzkzMzUwNjUwMzAzIDkwLjJDMTgxLjQyMzkzMzUwNjUwMzAzIDg4LjEgMTc2LjYyMzkzMzUwNjUwMzAyIDc3LjggMTc2LjAyMzkzMzUwNjUwMzAzIDYzLjNDMTc1LjQyMzkzMzUwNjUwMzAzIDQ5LjA5OTk5OTk5OTk5OTk5NCAxODIuMzIzOTMzNTA2NTAzIDM3LjU5OTk5OTk5OTk5OTk5NCAxOTYuNDIzOTMzNTA2NTAzMDMgMzcuMEMyMDEuMzIzOTMzNTA2NTAzIDM2LjggMjA0LjIyMzkzMzUwNjUwMzAyIDM4LjU5OTk5OTk5OTk5OTk5NCAyMDcuNDIzOTMzNTA2NTAzMDMgNDAuM0MyMTAuMTIzOTMzNTA2NTAzMDIgNDEuNjk5OTk5OTk5OTk5OTk2IDIxMy40MjM5MzM1MDY1MDMwMyA0Mi45IDIxNS43MjM5MzM1MDY1MDMwMiA0MC42OTk5OTk5OTk5OTk5OTZDMjE4LjYyMzkzMzUwNjUwMzAyIDM4LjA5OTk5OTk5OTk5OTk5NCAyMTcuODIzOTMzNTA2NTAzIDM0LjA5OTk5OTk5OTk5OTk5NCAyMTUuNzIzOTMzNTA2NTAzMDIgMzIuM1oiIGZpbGw9IiMxZjI5MzMiIHN0cm9rZT0iIzFmMjkzMyIgc3Ryb2tlLXdpZHRoPSI0LjUwIiBzdHJva2UtbGluZWpvaW49InJvdW5kIi8+PHBhdGggZD0iTTI0Mi45NzM5MzM1MDY1MDMwMiA1Ni41VjMzLjJDMjQyLjk3MzkzMzUwNjUwMzAyIDI4LjM5OTk5OTk5OTk5OTk5IDIzOS45NzM5MzM1MDY1MDMwMiAyNS44OTk5OTk5OTk5OTk5OSAyMzYuMjczOTMzNTA2NTAzMDMgMjUuODk5OTk5OTk5OTk5OTlDMjMyLjU3MzkzMzUwNjUwMyAyNS44OTk5OTk5OTk5OTk5OSAyMjkuNDczOTMzNTA2NTAzMDIgMjguMzk5OTk5OTk5OTk5OTkgMjI5LjQ3MzkzMzUwNjUwMzAyIDMzLjJWOTMuN0MyMjkuNDczOTMzNTA2NTAzMDIgOTguNiAyMzIuNTczOTMzNTA2NTAzIDEwMS4wIDIzNi4yNzM5MzM1MDY1MDMwMyAxMDEuMEMyMzkuOTczOTMzNTA2NTAzMDIgMTAxLjAgMjQyLjk3MzkzMzUwNjUwMzAyIDk4LjYgMjQyLjk3MzkzMzUwNjUwMzAyIDkzLjdWNjguM0gyNzcuMTczOTMzNTA2NTAzMDNWOTMuN0MyNzcuMTczOTMzNTA2NTAzMDMgOTguNiAyODAuMjczOTMzNTA2NTAzIDEwMS4wIDI4My45NzM5MzM1MDY1MDMwNCAxMDEuMEMyODcuNjczOTMzNTA2NTAzMDMgMTAxLjAgMjkwLjU3MzkzMzUwNjUwMyA5OC42IDI5MC41NzM5MzM1MDY1MDMgOTMuN1YzMy4yQzI5MC41NzM5MzM1MDY1MDMgMjguMzk5OTk5OTk5OTk5OTkgMjg3LjY3MzkzMzUwNjUwMzAzIDI1Ljg5OTk5OTk5OTk5OTk5IDI4My45NzM5MzM1MDY1MDMwNCAyNS44OTk5OTk5OTk5OTk5OUMyODAuMjczOTMzNTA2NTAzIDI1Ljg5OTk5OTk5OTk5OTk5IDI3Ny4xNzM5MzM1MDY1MDMwMyAyOC4zOTk5OTk5OTk5OTk5OSAyNzcuMTczOTMzNTA2NTAzMDMgMzMuMlY1Ni41WiIgZmlsbD0iIzFmMjkzMyIgc3Ryb2tlPSIjMWYyOTMzIiBzdHJva2Utd2lkdGg9IjQuNTAiIHN0cm9rZS1saW5lam9pbj0icm91bmQiLz48cGF0aCBkPSJNMTExLjM3IDI5LjQxIEMxNDcuMTkgMjguNDEgMTczLjA3IDIxLjY2IDE5Ni45NSA2LjkzIiBmaWxsPSJub25lIiBzdHJva2U9IiNlODU5MGMiIHN0cm9rZS13aWR0aD0iMy4zNSIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIi8+PHJlY3QgeD0iMi4zNSIgeT0iMTE2LjAwIiB3aWR0aD0iMjkwLjQ3IiBoZWlnaHQ9IjM0IiByeD0iNSIgZmlsbD0iI2U4NTkwYyIvPjxwYXRoIGQ9Ik0yMC45NDYwMjIwNzI3MjUwNDcgMTQwLjYzNjUzMDQzNzU5MzhDMjIuMjQ2MDIyMDcyNzI1MDQ3IDE0MS44MzY1MzA0Mzc1OTM3OCAyNC4xNDYwMjIwNzI3MjUwNSAxNDIuMTExNTMwNDM3NTkzNzkgMjQuOTcxMDIyMDcyNzI1MDUgMTQyLjE4NjUzMDQzNzU5Mzc3QzI2Ljk0NjAyMjA3MjcyNTA1IDE0Mi4zNjE1MzA0Mzc1OTM3OSAyOS4zMjEwMjIwNzI3MjUwNSAxNDIuMTM2NTMwNDM3NTkzOCAzMC45OTYwMjIwNzI3MjUwNDcgMTQwLjE4NjUzMDQzNzU5Mzc3QzMyLjQ0NjAyMjA3MjcyNTA1IDEzOC40NjE1MzA0Mzc1OTM3OCAzMi42OTYwMjIwNzI3MjUwNSAxMzYuNDExNTMwNDM3NTkzOCAzMi4yNzEwMjIwNzI3MjUwNDYgMTM0Ljk2MTUzMDQzNzU5Mzc4QzMxLjc5NjAyMjA3MjcyNTA0OCAxMzIuOTExNTMwNDM3NTkzOCAyOS45MjEwMjIwNzI3MjUwNDggMTMyLjAzNjUzMDQzNzU5MzggMjguMDIxMDIyMDcyNzI1MDQ2IDEzMS4xMTE1MzA0Mzc1OTM3OUwyNS44MjEwMjIwNzI3MjUwNSAxMzAuMTExNTMwNDM3NTkzNzlDMjMuNjQ2MDIyMDcyNzI1MDUgMTI5LjExMTUzMDQzNzU5Mzc5IDI0LjA0NjAyMjA3MjcyNTA0OCAxMjYuODg2NTMwNDM3NTkzNzkgMjUuODIxMDIyMDcyNzI1MDUgMTI2LjQxMTUzMDQzNzU5Mzc4QzI3LjMyMTAyMjA3MjcyNTA1IDEyNS45MzY1MzA0Mzc1OTM3OSAyOC44OTYwMjIwNzI3MjUwNDYgMTI2Ljk4NjUzMDQzNzU5Mzc5IDI5LjM3MTAyMjA3MjcyNTA0NyAxMjcuMzM2NTMwNDM3NTkzNzhDMzAuMTQ2MDIyMDcyNzI1MDUgMTI3LjgxMTUzMDQzNzU5Mzc5IDMxLjE0NjAyMjA3MjcyNTA1IDEyNy4yODY1MzA0Mzc1OTM3OCAzMS41MjEwMjIwNzI3MjUwNSAxMjYuNjExNTMwNDM3NTkzNzlDMzEuODcxMDIyMDcyNzI1MDQ3IDEyNS44MzY1MzA0Mzc1OTM3OCAzMS41MjEwMjIwNzI3MjUwNSAxMjQuODYxNTMwNDM3NTkzNzkgMzAuNzcxMDIyMDcyNzI1MDUgMTI0LjQ2MTUzMDQzNzU5Mzc4QzI5LjMyMTAyMjA3MjcyNTA1IDEyMy42MzY1MzA0Mzc1OTM3OSAyNy40OTYwMjIwNzI3MjUwNDcgMTIzLjQ2MTUzMDQzNzU5Mzc4IDI2LjI0NjAyMjA3MjcyNTA0NyAxMjMuNDYxNTMwNDM3NTkzNzhDMjMuMDk2MDIyMDcyNzI1MDUgMTIzLjQ2MTUzMDQzNzU5Mzc4IDIxLjA3MTAyMjA3MjcyNTA0NyAxMjUuNDExNTMwNDM3NTkzNzggMjAuOTIxMDIyMDcyNzI1MDQ4IDEyOC4xODY1MzA0Mzc1OTM3N0MyMC43NzEwMjIwNzI3MjUwNSAxMzAuOTYxNTMwNDM3NTkzNzggMjMuMDIxMDIyMDcyNzI1MDUgMTMyLjUxMTUzMDQzNzU5MzggMjUuNjQ2MDIyMDcyNzI1MDUgMTMzLjUxMTUzMDQzNzU5MzhDMjcuMTcxMDIyMDcyNzI1MDQ4IDEzNC4xODY1MzA0Mzc1OTM3NyAyOC40OTYwMjIwNzI3MjUwNDcgMTM0LjYxMTUzMDQzNzU5Mzc5IDI4Ljk0NjAyMjA3MjcyNTA1IDEzNS44NjE1MzA0Mzc1OTM3OUMyOS4zMjEwMjIwNzI3MjUwNSAxMzYuODYxNTMwNDM3NTkzNzkgMjguNjcxMDIyMDcyNzI1MDQ4IDEzOS4xNjE1MzA0Mzc1OTM4IDI2LjA5NjAyMjA3MjcyNTA1IDEzOS4xODY1MzA0Mzc1OTM3N0MyNS40NzEwMjIwNzI3MjUwNSAxMzkuMTYxNTMwNDM3NTkzOCAyNC4yOTYwMjIwNzI3MjUwNDggMTM5LjA4NjUzMDQzNzU5Mzc4IDIyLjg5NjAyMjA3MjcyNTA1IDEzOC4xNjE1MzA0Mzc1OTM4QzIyLjA3MTAyMjA3MjcyNTA0NyAxMzcuNjYxNTMwNDM3NTkzOCAyMS4wOTYwMjIwNzI3MjUwNSAxMzcuNzYxNTMwNDM3NTkzOCAyMC42MjEwMjIwNzI3MjUwNDcgMTM4LjUxMTUzMDQzNzU5MzhDMjAuMTQ2MDIyMDcyNzI1MDUgMTM5LjE4NjUzMDQzNzU5Mzc3IDIwLjMyMTAyMjA3MjcyNTA0NyAxMzkuOTg2NTMwNDM3NTkzNzkgMjAuOTQ2MDIyMDcyNzI1MDQ3IDE0MC42MzY1MzA0Mzc1OTM4WiIgZmlsbD0iI2ZmZmZmZiIvPjxwYXRoIGQ9Ik04NC43Njg2NjAzMDkyMDM0IDEyMy42MzY1MzA0Mzc1OTM3OUg4MC42OTM2NjAzMDkyMDM0Qzc5Ljc2ODY2MDMwOTIwMzQgMTIzLjYzNjUzMDQzNzU5Mzc5IDc4Ljk5MzY2MDMwOTIwMzQgMTI0LjI2MTUzMDQzNzU5Mzc5IDc4Ljk5MzY2MDMwOTIwMzQgMTI1LjQzNjUzMDQzNzU5Mzc5VjE0MC40MTE1MzA0Mzc1OTM4Qzc4Ljk5MzY2MDMwOTIwMzQgMTQxLjYzNjUzMDQzNzU5MzggNzkuNzY4NjYwMzA5MjAzNCAxNDIuMjM2NTMwNDM3NTkzNzkgODAuNjkzNjYwMzA5MjAzNCAxNDIuMjM2NTMwNDM3NTkzNzlDODEuNjE4NjYwMzA5MjAzNCAxNDIuMjM2NTMwNDM3NTkzNzkgODIuMzY4NjYwMzA5MjAzNCAxNDEuNjM2NTMwNDM3NTkzOCA4Mi4zNjg2NjAzMDkyMDM0IDE0MC40MTE1MzA0Mzc1OTM4VjEzNS40NjE1MzA0Mzc1OTM3OEg4NC4yOTM2NjAzMDkyMDM0Qzg2Ljg5MzY2MDMwOTIwMzQgMTM1LjQ2MTUzMDQzNzU5Mzc4IDg5LjA5MzY2MDMwOTIwMzQgMTM1LjUzNjUzMDQzNzU5MzggOTAuNzE4NjYwMzA5MjAzNCAxMzIuNzM2NTMwNDM3NTkzNzlDOTEuNjkzNjYwMzA5MjAzNDEgMTMxLjAzNjUzMDQzNzU5MzggOTEuNzkzNjYwMzA5MjAzNCAxMjguNDExNTMwNDM3NTkzOCA5MC43NDM2NjAzMDkyMDM0IDEyNi41NjE1MzA0Mzc1OTM3OUM4OS4yNDM2NjAzMDkyMDM0IDEyMy45MTE1MzA0Mzc1OTM3OCA4Ni43OTM2NjAzMDkyMDM0IDEyMy42MzY1MzA0Mzc1OTM3OSA4NC43Njg2NjAzMDkyMDM0IDEyMy42MzY1MzA0Mzc1OTM3OVpNODIuMzY4NjYwMzA5MjAzNCAxMjYuNTExNTMwNDM3NTkzNzlIODUuMTE4NjYwMzA5MjAzNEM4Ni44NDM2NjAzMDkyMDM0IDEyNi41MTE1MzA0Mzc1OTM3OSA4OC4xOTM2NjAzMDkyMDM0MSAxMjcuODg2NTMwNDM3NTkzNzkgODguMTkzNjYwMzA5MjAzNDEgMTI5LjU4NjUzMDQzNzU5Mzc4Qzg4LjE5MzY2MDMwOTIwMzQxIDEzMS4yNjE1MzA0Mzc1OTM4IDg2Ljc5MzY2MDMwOTIwMzQgMTMyLjYzNjUzMDQzNzU5MzggODUuMTE4NjYwMzA5MjAzNCAxMzIuNjM2NTMwNDM3NTkzOEg4Mi4zNjg2NjAzMDkyMDM0WiIgZmlsbD0iI2ZmZmZmZiIvPjxwYXRoIGQ9Ik0xNDYuNTI3MTQ5NjIzMDU0OSAxMjMuNDYxNTMwNDM3NTkzNzhDMTQxLjE3NzE0OTYyMzA1NDkgMTIzLjQ2MTUzMDQzNzU5Mzc4IDEzOC4wMjcxNDk2MjMwNTQ5IDEyNy42MTE1MzA0Mzc1OTM3OSAxMzguMDI3MTQ5NjIzMDU0OSAxMzIuODExNTMwNDM3NTkzNzdDMTM4LjAyNzE0OTYyMzA1NDkgMTM4LjAxMTUzMDQzNzU5MzggMTQxLjAyNzE0OTYyMzA1NDkgMTQyLjIzNjUzMDQzNzU5Mzc5IDE0Ni41MjcxNDk2MjMwNTQ5IDE0Mi4yMzY1MzA0Mzc1OTM3OUMxNTEuODI3MTQ5NjIzMDU0ODggMTQyLjIzNjUzMDQzNzU5Mzc5IDE1NS4wNTIxNDk2MjMwNTQ5IDEzOC4wMTE1MzA0Mzc1OTM4IDE1NS4wNTIxNDk2MjMwNTQ5IDEzMi44MTE1MzA0Mzc1OTM3N0MxNTUuMDUyMTQ5NjIzMDU0OSAxMjcuNjExNTMwNDM3NTkzNzkgMTUxLjcwMjE0OTYyMzA1NDg4IDEyMy40NjE1MzA0Mzc1OTM3OCAxNDYuNTI3MTQ5NjIzMDU0OSAxMjMuNDYxNTMwNDM3NTkzNzhaTTE0MS40MjcxNDk2MjMwNTQ5IDEzMi44MTE1MzA0Mzc1OTM3N0MxNDEuNDI3MTQ5NjIzMDU0OSAxMjkuMTYxNTMwNDM3NTkzOCAxNDMuMzUyMTQ5NjIzMDU0ODggMTI2LjI4NjUzMDQzNzU5Mzc4IDE0Ni41MjcxNDk2MjMwNTQ5IDEyNi4yODY1MzA0Mzc1OTM3OEMxNDkuNjUyMTQ5NjIzMDU0OSAxMjYuMjg2NTMwNDM3NTkzNzggMTUxLjY1MjE0OTYyMzA1NDkgMTI5LjE2MTUzMDQzNzU5MzggMTUxLjY1MjE0OTYyMzA1NDkgMTMyLjgxMTUzMDQzNzU5Mzc3QzE1MS42NTIxNDk2MjMwNTQ5IDEzNi40MzY1MzA0Mzc1OTM3NyAxNDkuNzAyMTQ5NjIzMDU0ODggMTM5LjQxMTUzMDQzNzU5MzggMTQ2LjUyNzE0OTYyMzA1NDkgMTM5LjQxMTUzMDQzNzU5MzhDMTQzLjI1MjE0OTYyMzA1NDkgMTM5LjQxMTUzMDQzNzU5MzggMTQxLjQyNzE0OTYyMzA1NDkgMTM2LjQzNjUzMDQzNzU5Mzc3IDE0MS40MjcxNDk2MjMwNTQ5IDEzMi44MTE1MzA0Mzc1OTM3N1oiIGZpbGw9IiNmZmZmZmYiLz48cGF0aCBkPSJNMjEwLjA4ODA0MTU2NDc3ODk2IDEyMy40NjE1MzA0Mzc1OTM3OEMyMDQuNzM4MDQxNTY0Nzc4OTcgMTIzLjQ2MTUzMDQzNzU5Mzc4IDIwMS41ODgwNDE1NjQ3Nzg5NiAxMjcuNjExNTMwNDM3NTkzNzkgMjAxLjU4ODA0MTU2NDc3ODk2IDEzMi44MTE1MzA0Mzc1OTM3N0MyMDEuNTg4MDQxNTY0Nzc4OTYgMTM4LjAxMTUzMDQzNzU5MzggMjA0LjU4ODA0MTU2NDc3ODk2IDE0Mi4yMzY1MzA0Mzc1OTM3OSAyMTAuMDg4MDQxNTY0Nzc4OTYgMTQyLjIzNjUzMDQzNzU5Mzc5QzIxNS4zODgwNDE1NjQ3Nzg5NCAxNDIuMjM2NTMwNDM3NTkzNzkgMjE4LjYxMzA0MTU2NDc3ODk3IDEzOC4wMTE1MzA0Mzc1OTM4IDIxOC42MTMwNDE1NjQ3Nzg5NyAxMzIuODExNTMwNDM3NTkzNzdDMjE4LjYxMzA0MTU2NDc3ODk3IDEyNy42MTE1MzA0Mzc1OTM3OSAyMTUuMjYzMDQxNTY0Nzc4OTQgMTIzLjQ2MTUzMDQzNzU5Mzc4IDIxMC4wODgwNDE1NjQ3Nzg5NiAxMjMuNDYxNTMwNDM3NTkzNzhaTTIwNC45ODgwNDE1NjQ3Nzg5NyAxMzIuODExNTMwNDM3NTkzNzdDMjA0Ljk4ODA0MTU2NDc3ODk3IDEyOS4xNjE1MzA0Mzc1OTM4IDIwNi45MTMwNDE1NjQ3Nzg5NSAxMjYuMjg2NTMwNDM3NTkzNzggMjEwLjA4ODA0MTU2NDc3ODk2IDEyNi4yODY1MzA0Mzc1OTM3OEMyMTMuMjEzMDQxNTY0Nzc4OTYgMTI2LjI4NjUzMDQzNzU5Mzc4IDIxNS4yMTMwNDE1NjQ3Nzg5NiAxMjkuMTYxNTMwNDM3NTkzOCAyMTUuMjEzMDQxNTY0Nzc4OTYgMTMyLjgxMTUzMDQzNzU5Mzc3QzIxNS4yMTMwNDE1NjQ3Nzg5NiAxMzYuNDM2NTMwNDM3NTkzNzcgMjEzLjI2MzA0MTU2NDc3ODk0IDEzOS40MTE1MzA0Mzc1OTM4IDIxMC4wODgwNDE1NjQ3Nzg5NiAxMzkuNDExNTMwNDM3NTkzOEMyMDYuODEzMDQxNTY0Nzc4OTYgMTM5LjQxMTUzMDQzNzU5MzggMjA0Ljk4ODA0MTU2NDc3ODk3IDEzNi40MzY1MzA0Mzc1OTM3NyAyMDQuOTg4MDQxNTY0Nzc4OTcgMTMyLjgxMTUzMDQzNzU5Mzc3WiIgZmlsbD0iI2ZmZmZmZiIvPjxwYXRoIGQ9Ik0yNzMuMzQ4OTMzNTA2NTAzMDQgMTM4Ljk4NjUzMDQzNzU5Mzc5SDI2OC41OTg5MzM1MDY1MDMwNFYxMjUuMjg2NTMwNDM3NTkzNzhDMjY4LjU5ODkzMzUwNjUwMzA0IDEyNC4xMTE1MzA0Mzc1OTM3OSAyNjcuNzczOTMzNTA2NTAzIDEyMy40NjE1MzA0Mzc1OTM3OCAyNjYuODQ4OTMzNTA2NTAzMDQgMTIzLjQ2MTUzMDQzNzU5Mzc4QzI2NS45MjM5MzM1MDY1MDMwMyAxMjMuNDYxNTMwNDM3NTkzNzggMjY1LjE0ODkzMzUwNjUwMyAxMjQuMTExNTMwNDM3NTkzNzkgMjY1LjE0ODkzMzUwNjUwMyAxMjUuMjg2NTMwNDM3NTkzNzhWMTQwLjE2MTUzMDQzNzU5MzhDMjY1LjE0ODkzMzUwNjUwMyAxNDEuMjYxNTMwNDM3NTkzOCAyNjUuOTIzOTMzNTA2NTAzMDMgMTQxLjk4NjUzMDQzNzU5Mzc5IDI2Ni44NDg5MzM1MDY1MDMwNCAxNDEuOTg2NTMwNDM3NTkzNzlIMjczLjI0ODkzMzUwNjUwM0MyNzQuMDczOTMzNTA2NTAzIDE0MS45ODY1MzA0Mzc1OTM3OSAyNzQuODIzOTMzNTA2NTAzIDE0MS4zMzY1MzA0Mzc1OTM3OCAyNzQuODIzOTMzNTA2NTAzIDE0MC41MzY1MzA0Mzc1OTM4QzI3NC44MjM5MzM1MDY1MDMgMTM5LjcxMTUzMDQzNzU5Mzc4IDI3NC4xNzM5MzM1MDY1MDMwMyAxMzguOTg2NTMwNDM3NTkzNzkgMjczLjM0ODkzMzUwNjUwMzA0IDEzOC45ODY1MzA0Mzc1OTM3OVoiIGZpbGw9IiNmZmZmZmYiLz48L3N2Zz4K")


def _devices():
    """What is plugged in and who talks to the station – nothing secret: the weight on the scale now, but no tag contents, no key.
    Each row: (name, ok, text) in English and Danish."""
    sc = read_scale(0.8)
    rd = READER.info()
    ago = time.time() - _LAST_APP.get("t", 0)
    ip = _LAST_APP.get("ip", "")
    reader = (rd.get("readers") or [""])[0]
    app_en = (f"connected – {ip}, last contact {int(ago)} s ago" if ago < 120 else f"last contact {int(ago // 60)} min ago from {ip}") \
        if _LAST_APP.get("t") else "not connected yet – put this station's address and key into the app"
    app_da = (f"forbundet – {ip}, sidste kontakt for {int(ago)} s siden" if ago < 120 else f"sidste kontakt for {int(ago // 60)} min siden fra {ip}") \
        if _LAST_APP.get("t") else "ikke forbundet endnu – skriv stationens adresse og nøgle ind i appen"
    app_en = (f"{ip} · {int(ago)} s ago" if ago < 120 else f"{ip} · {int(ago // 60)} min ago") if _LAST_APP.get("t") else "put this station's address and key into the app"
    app_da = (f"{ip} · for {int(ago)} s siden" if ago < 120 else f"{ip} · for {int(ago // 60)} min siden") if _LAST_APP.get("t") else "skriv stationens adresse og nøgle ind i appen"
    ok_app = bool(_LAST_APP.get("t")) and ago < 300
    g = sc.get("grams")
    w = " · ".join(x for x in (SCALE_MODEL.get("m", ""), (f"{g:.0f} g" if isinstance(g, (int, float)) else "") + ("" if sc.get("stable", True) else " …")) if x.strip())
    return [{"ok": bool(sc.get("ok")), "en": ("DYMO scale", "connected" if sc.get("ok") else "not found", w.strip() if sc.get("ok") else "plugged in and switched on?"),
             "da": ("DYMO-vægt", "tilsluttet" if sc.get("ok") else "ikke fundet", w.strip() if sc.get("ok") else "er den sat i og tændt?")},
            {"ok": bool(rd.get("ok")), "en": ("NFC reader", "connected" if rd.get("ok") else "not found", reader if rd.get("ok") else ""),
             "da": ("NFC-læser", "tilsluttet" if rd.get("ok") else "ikke fundet", reader if rd.get("ok") else "")},
            {"ok": ok_app, "en": ("App server", "connected" if ok_app else "not connected", app_en),
             "da": ("App-server", "forbundet" if ok_app else "ikke forbundet", app_da)}]


def _vnum(v):
    try:
        return int(str(v).strip().lstrip("v"))
    except (TypeError, ValueError):
        return 0


def _sw(lang):
    """The version box and, when the app has told us the newest station version, whether this is it."""
    da = lang == "da"
    lat = _LAST_APP.get("latest")
    out = f'<span class="v">v{html.escape(VERSION)}</span>'
    if lat and _vnum(lat) > _vnum(VERSION):
        out += f'<span class="p up">↑ v{html.escape(str(lat))} {"klar – appen installerer den" if da else "ready – the app installs it"}</span>'
    elif lat:
        out += f'<span class="p">{MARK_OK}{"nyeste version" if da else "latest version"}</span>'
    return out


# a check or a cross drawn as a line icon – the same thickness in every browser and font
MARK_OK = '<svg class="d" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>'
MARK_BAD = '<svg class="d" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/></svg>'


def _rows(devs, lang):
    return "".join(f'<b>{html.escape(d[lang][0])}</b><span class="p{"" if d["ok"] else " off"}">{MARK_OK if d["ok"] else MARK_BAD}{html.escape(d[lang][1])}</span>'
                   f'<span class="t">{html.escape(d[lang][2])}</span>' for d in devs)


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
        _LAST_APP.update(t=time.time(), ip=self.client_address[0])   # the app (the server) reached us with the right key
        lat = self.headers.get("X-Station-Latest", "")
        if re.fullmatch(r"\d{1,4}", lat):
            _LAST_APP["latest"] = lat                                   # … and told us the newest station version
        lang = self.headers.get("X-App-Lang")
        if lang in ("da", "en") and lang != _app_lang():
            _LAST_APP["lang"] = lang                                    # … and told us its language: kept across restarts
            try:
                with open(LANG_FILE, "w") as f:
                    f.write(lang)
            except OSError:
                pass
        return True

    def do_GET(self):
        if self.path in ("/", "/index.html"):          # someone opened the station's address in a browser
            da = _app_lang() == "da"                    # one rule: the language set in the app (English until the app has called)
            lang = "da" if da else "en"
            dev = _rows(_devices(), lang)
            b = (INFO_DA if da else INFO_PAGE).replace("{sw}", _sw(lang)).replace("{devices}", dev).replace("{lang}", lang).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            return self.wfile.write(b)
        if self.path == "/devices":                    # for the station's own page, which refreshes itself
            lang = "da" if _app_lang() == "da" else "en"
            return self._send(200, {"version": VERSION, "devices": _devices(), "sw_html": _sw(lang)})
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


# the updater the hourly timer (and the app's Update button) runs. The station keeps it up to date itself, so a better
# updater reaches stations without a new install. It asks GitHub for the newest commit and fetches the program from
# exactly that commit – GitHub's plain 'main' address is cached for up to 5 minutes, whatever is added to it.
UPDATE_SH = r"""#!/bin/sh
# fetch the newest KOCH Spool station program; restart the station only if it changed
cd /opt/koch-station || exit 1
REPO=KOCH-Engineering/koch-spool
SHA=$(curl -fsS -H "Accept: application/vnd.github.sha" "https://api.github.com/repos/$REPO/commits/main" 2>/dev/null)
case "$SHA" in *[!0-9a-f]*|"") SHA=main ;; esac
curl -fsSL "https://raw.githubusercontent.com/$REPO/$SHA/station/koch_station.py" -o new.py || { echo "download failed"; exit 1; }
python3 -c 'import ast, sys; ast.parse(open(sys.argv[1]).read())' new.py || { rm -f new.py; echo "damaged download"; exit 1; }
if cmp -s new.py koch_station.py; then rm -f new.py; echo "already the newest ($SHA)"; exit 0; fi
mv new.py koch_station.py
systemctl restart koch-station
echo "updated ($SHA)"
"""

INFO_DA = INFO_PAGE.replace("{intro}", "Bruges fra KOCH Spool Tracker-appen:") \
    .replace("{path}", "<span>Indstillinger →</span> <span>Printere og udstyr →</span> <span>KOCH Spool-station</span>") \
    .replace("{guide}", "Vejledning ↗")
INFO_PAGE = INFO_PAGE.replace("{intro}", "Used from the KOCH Spool Tracker app:") \
    .replace("{path}", "<span>Settings →</span> <span>Printers &amp; devices →</span> <span>KOCH Spool station</span>") \
    .replace("{guide}", "Setup guide ↗")


def _refresh_updater(path="/opt/koch-station/update.sh"):
    try:
        if os.path.exists(os.path.dirname(path)) and (not os.path.exists(path) or open(path).read() != UPDATE_SH):
            with open(path, "w") as f:
                f.write(UPDATE_SH)
            os.chmod(path, 0o755)
            log("the updater was brought up to date")
    except OSError as e:
        log(f"could not update the updater: {e}")


def main():
    _refresh_updater()
    if not _key():
        sys.exit(f"Stationsnøglen mangler i {KEY_FILE}")
    log(f"KOCH Spool station {VERSION} lytter på port {PORT}")
    # the plain address (http://koch-station/, port 80) shows the station's page too – if port 80 is free
    try:
        web = ThreadingHTTPServer(("0.0.0.0", 80), H)
        threading.Thread(target=web.serve_forever, daemon=True).start()
        log("siden vises også på port 80")
    except OSError as e:
        log(f"port 80 er optaget ({e}) – siden ses på port {PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()


if __name__ == "__main__":
    main()
