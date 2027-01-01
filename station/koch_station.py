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

VERSION = "26"
_AUTO_UPD = {}          # when the station last started its own update because the app told of a newer version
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
@font-face{font-family:"DSEG7";src:url(data:font/woff2;base64,{dseg}) format("woff2");font-weight:700}
.lcdb{background:#1b2027;border-radius:12px;padding:.55rem .8rem;margin:0 0 1rem;color:#9aa4ae;font-size:.8rem;width:13.2rem;box-sizing:border-box;display:flex;flex-direction:column;gap:.25rem}.lcdb>div:not(.lcd){white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lcdb .lcd{display:flex;align-items:baseline;justify-content:flex-end;gap:.35rem;font-family:"DSEG7",monospace;font-weight:700;font-size:2.6rem;line-height:1.1}.lcdb .digs{position:relative}.lcdb .ghost{position:absolute;right:0;top:0;color:#2a323c}.lcdb .dig{position:relative;color:#ff8a3d;text-shadow:0 0 .35rem rgba(255,138,61,.45)}.lcdb .u{font-family:system-ui,sans-serif;font-size:1.1rem;font-weight:700;color:#ff8a3d}
@font-face{font-family:"B612 Mono";src:url(data:font/woff2;base64,{b612}) format("woff2");font-weight:700}
.v{display:inline-flex;align-items:center;box-sizing:border-box;height:20px;padding:2px 7px 0;line-height:1;font-family:"B612 Mono",ui-monospace,monospace;font-weight:700;font-size:12.5px;letter-spacing:.03em;background:#1f2933;color:#fff;border-radius:6px;white-space:nowrap}
.p{display:inline-flex;align-items:center;gap:.3rem;border-radius:99px;padding:.05rem .55rem;font-size:.8rem;font-weight:600;white-space:nowrap;background:#e6f6ea;color:#2b8a3e;justify-self:start}.p.off{background:#fde8ef;color:#a61e4d}.p.up{background:#fff3e0;color:#b35c00}
.dev{display:grid;grid-template-columns:max-content max-content minmax(0,1fr);gap:.45rem .7rem;align-items:center;margin:0 0 1rem}.dev b{white-space:nowrap;font-weight:600}.dev .t{color:#6b7682;font-size:.9rem;min-width:0;overflow-wrap:anywhere}.d{flex:0 0 auto;width:.95em;height:.95em}
.dev .t{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.path{white-space:nowrap}
@media (max-width:520px){body{place-items:start center}.c{padding:1.1rem 1rem;margin:.6rem}.path{font-size:.86rem}.dev{gap:.45rem .5rem}}
p{margin:.5rem 0;line-height:1.45}.path{display:inline-block;margin-top:.15rem}.path span{white-space:nowrap}.m{color:#6b7682;font-size:.9rem}a{color:#b8470a}</style></head><body><div class="c">
<img class="logo" alt="KOCH Spool" src="data:image/svg+xml;base64,{logo}">
<h1>KOCH Spool station</h1>
<div class="sw" id="sw">{sw}</div>
<div class="dev" id="dev">{devices}</div>
<div id="lcd">{lcd}</div>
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
    document.getElementById("lcd").innerHTML = r.lcd_html;
  } catch (e) { /* the station is restarting */ }
}, 3000);
</script></body></html>""".replace("{dseg}", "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").replace("{b612}", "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").replace("{logo}", "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9Ii01LjY1IC00LjA3IDMwNi40NyAxNjIuMDciIHJvbGU9ImltZyIgYXJpYS1sYWJlbD0iS09DSCBTcG9vbCI+PHRpdGxlPktPQ0ggU3Bvb2w8L3RpdGxlPjxwYXRoIGQ9Ik0xOC4xIDY3LjMgNTAuMiA5OS4zQzUyLjYgMTAxLjQgNTYuNDAwMDAwMDAwMDAwMDA2IDEwMS41IDU4LjYgOTkuNUM2MC43IDk3LjQgNjEuMCA5My4yIDU4LjgwMDAwMDAwMDAwMDAwNCA5MS4xTDMwLjQwMDAwMDAwMDAwMDAwMiA2MS4zTDU1LjgwMDAwMDAwMDAwMDAwNCAzNy4wOTk5OTk5OTk5OTk5OTRDNTguMiAzNS4wIDU4LjEgMzEuMCA1NS45MDAwMDAwMDAwMDAwMDYgMjguNTk5OTk5OTk5OTk5OTk0QzUzLjYgMjYuMjAwMDAwMDAwMDAwMDAzIDQ5LjgwMDAwMDAwMDAwMDAwNCAyNi4zOTk5OTk5OTk5OTk5OSA0Ny40MDAwMDAwMDAwMDAwMDYgMjguNUwxOC4xIDU2LjU5OTk5OTk5OTk5OTk5NFYzMy4yQzE4LjEgMjguNSAxNS4xMDAwMDAwMDAwMDAwMDEgMjUuODk5OTk5OTk5OTk5OTkgMTEuNCAyNS44OTk5OTk5OTk5OTk5OUM3LjcgMjUuODk5OTk5OTk5OTk5OTkgNC42MDAwMDAwMDAwMDAwMDA1IDI4LjUgNC42MDAwMDAwMDAwMDAwMDA1IDMzLjJWOTMuN0M0LjYwMDAwMDAwMDAwMDAwMDUgOTguNiA3LjcgMTAxLjAgMTEuNCAxMDEuMEMxNS4xMDAwMDAwMDAwMDAwMDEgMTAxLjAgMTguMSA5OC42IDE4LjEgOTMuN1oiIGZpbGw9IiMxZjI5MzMiIHN0cm9rZT0iIzFmMjkzMyIgc3Ryb2tlLXdpZHRoPSI0LjUwIiBzdHJva2UtbGluZWpvaW49InJvdW5kIi8+PGNpcmNsZSBjeD0iMTExLjM3IiBjeT0iNjMuNDUiIHI9IjM5LjgwIiBmaWxsPSIjMWYyOTMzIi8+PGNpcmNsZSBjeD0iMTExLjM3IiBjeT0iNjMuNDUiIHI9IjM2LjE0IiBmaWxsPSIjZTg1OTBjIi8+PGNpcmNsZSBjeD0iMTExLjM3IiBjeT0iNjMuNDUiIHI9IjI2LjcxIiBmaWxsPSJub25lIiBzdHJva2U9IiNhODQzMGEiIHN0cm9rZS13aWR0aD0iMi4zMCIvPjxjaXJjbGUgY3g9IjExMS4zNyIgY3k9IjYzLjQ1IiByPSIzMS40MiIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjYTg0MzBhIiBzdHJva2Utd2lkdGg9IjIuMzAiLz48Y2lyY2xlIGN4PSIxMTEuMzciIGN5PSI2My40NSIgcj0iMjIuMDAiIGZpbGw9IiMxZjI5MzMiLz48cGF0aCBkPSJNMTE2Ljg3IDQ2LjUxQTE3LjgxIDE3LjgxIDAgMCAxIDEyOC43OSA2Ny4xNUwxMjIuMTMgNjUuNzRBMTEuMDAgMTEuMDAgMCAwIDAgMTE0Ljc3IDUyLjk5WiIgZmlsbD0iI2ZmZmZmZiIvPjxwYXRoIGQ9Ik0xMjMuMjkgNzYuNjhBMTcuODEgMTcuODEgMCAwIDEgOTkuNDYgNzYuNjhMMTA0LjAxIDcxLjYyQTExLjAwIDExLjAwIDAgMCAwIDExOC43MyA3MS42MloiIGZpbGw9IiNmZmZmZmYiLz48cGF0aCBkPSJNOTMuOTUgNjcuMTVBMTcuODEgMTcuODEgMCAwIDEgMTA1Ljg3IDQ2LjUxTDEwNy45NyA1Mi45OUExMS4wMCAxMS4wMCAwIDAgMCAxMDAuNjEgNjUuNzRaIiBmaWxsPSIjZmZmZmZmIi8+PGNpcmNsZSBjeD0iMTExLjM3IiBjeT0iNjMuNDUiIHI9IjcuMzMiIGZpbGw9IiNmZmZmZmYiLz48cGF0aCBkPSJNMjE1LjcyMzkzMzUwNjUwMzAyIDMyLjNDMjExLjgyMzkzMzUwNjUwMyAyOC43MDAwMDAwMDAwMDAwMDMgMjA3LjAyMzkzMzUwNjUwMzAzIDI2LjA5OTk5OTk5OTk5OTk5NCAxOTYuNDIzOTMzNTA2NTAzMDMgMjUuODk5OTk5OTk5OTk5OTlDMTc1LjAyMzkzMzUwNjUwMzAzIDI2LjA5OTk5OTk5OTk5OTk5NCAxNjIuNDIzOTMzNTA2NTAzMDMgNDIuNSAxNjIuNDIzOTMzNTA2NTAzMDMgNjMuM0MxNjIuNDIzOTMzNTA2NTAzMDMgODQuMSAxNzQuNDIzOTMzNTA2NTAzMDMgMTAxLjAgMTk2LjQyMzkzMzUwNjUwMzAzIDEwMS4wQzIwOS42MjM5MzM1MDY1MDMwMiAxMDEuMCAyMTQuNTIzOTMzNTA2NTAzMDMgOTYuMCAyMTUuOTIzOTMzNTA2NTAzMDMgOTQuM0MyMTguMzIzOTMzNTA2NTAzIDkxLjQgMjE3LjUyMzkzMzUwNjUwMzAzIDg2LjkgMjE0LjYyMzkzMzUwNjUwMzAyIDg1LjVDMjExLjcyMzkzMzUwNjUwMzAyIDg0LjIgMjA4LjkyMzkzMzUwNjUwMzAzIDg1LjcgMjA2LjkyMzkzMzUwNjUwMzAzIDg3LjJDMjAzLjUyMzkzMzUwNjUwMzAzIDg5LjUgMTk5LjQyMzkzMzUwNjUwMzAzIDkwLjYgMTk2LjQyMzkzMzUwNjUwMzAzIDkwLjJDMTgxLjQyMzkzMzUwNjUwMzAzIDg4LjEgMTc2LjYyMzkzMzUwNjUwMzAyIDc3LjggMTc2LjAyMzkzMzUwNjUwMzAzIDYzLjNDMTc1LjQyMzkzMzUwNjUwMzAzIDQ5LjA5OTk5OTk5OTk5OTk5NCAxODIuMzIzOTMzNTA2NTAzIDM3LjU5OTk5OTk5OTk5OTk5NCAxOTYuNDIzOTMzNTA2NTAzMDMgMzcuMEMyMDEuMzIzOTMzNTA2NTAzIDM2LjggMjA0LjIyMzkzMzUwNjUwMzAyIDM4LjU5OTk5OTk5OTk5OTk5NCAyMDcuNDIzOTMzNTA2NTAzMDMgNDAuM0MyMTAuMTIzOTMzNTA2NTAzMDIgNDEuNjk5OTk5OTk5OTk5OTk2IDIxMy40MjM5MzM1MDY1MDMwMyA0Mi45IDIxNS43MjM5MzM1MDY1MDMwMiA0MC42OTk5OTk5OTk5OTk5OTZDMjE4LjYyMzkzMzUwNjUwMzAyIDM4LjA5OTk5OTk5OTk5OTk5NCAyMTcuODIzOTMzNTA2NTAzIDM0LjA5OTk5OTk5OTk5OTk5NCAyMTUuNzIzOTMzNTA2NTAzMDIgMzIuM1oiIGZpbGw9IiMxZjI5MzMiIHN0cm9rZT0iIzFmMjkzMyIgc3Ryb2tlLXdpZHRoPSI0LjUwIiBzdHJva2UtbGluZWpvaW49InJvdW5kIi8+PHBhdGggZD0iTTI0Mi45NzM5MzM1MDY1MDMwMiA1Ni41VjMzLjJDMjQyLjk3MzkzMzUwNjUwMzAyIDI4LjM5OTk5OTk5OTk5OTk5IDIzOS45NzM5MzM1MDY1MDMwMiAyNS44OTk5OTk5OTk5OTk5OSAyMzYuMjczOTMzNTA2NTAzMDMgMjUuODk5OTk5OTk5OTk5OTlDMjMyLjU3MzkzMzUwNjUwMyAyNS44OTk5OTk5OTk5OTk5OSAyMjkuNDczOTMzNTA2NTAzMDIgMjguMzk5OTk5OTk5OTk5OTkgMjI5LjQ3MzkzMzUwNjUwMzAyIDMzLjJWOTMuN0MyMjkuNDczOTMzNTA2NTAzMDIgOTguNiAyMzIuNTczOTMzNTA2NTAzIDEwMS4wIDIzNi4yNzM5MzM1MDY1MDMwMyAxMDEuMEMyMzkuOTczOTMzNTA2NTAzMDIgMTAxLjAgMjQyLjk3MzkzMzUwNjUwMzAyIDk4LjYgMjQyLjk3MzkzMzUwNjUwMzAyIDkzLjdWNjguM0gyNzcuMTczOTMzNTA2NTAzMDNWOTMuN0MyNzcuMTczOTMzNTA2NTAzMDMgOTguNiAyODAuMjczOTMzNTA2NTAzIDEwMS4wIDI4My45NzM5MzM1MDY1MDMwNCAxMDEuMEMyODcuNjczOTMzNTA2NTAzMDMgMTAxLjAgMjkwLjU3MzkzMzUwNjUwMyA5OC42IDI5MC41NzM5MzM1MDY1MDMgOTMuN1YzMy4yQzI5MC41NzM5MzM1MDY1MDMgMjguMzk5OTk5OTk5OTk5OTkgMjg3LjY3MzkzMzUwNjUwMzAzIDI1Ljg5OTk5OTk5OTk5OTk5IDI4My45NzM5MzM1MDY1MDMwNCAyNS44OTk5OTk5OTk5OTk5OUMyODAuMjczOTMzNTA2NTAzIDI1Ljg5OTk5OTk5OTk5OTk5IDI3Ny4xNzM5MzM1MDY1MDMwMyAyOC4zOTk5OTk5OTk5OTk5OSAyNzcuMTczOTMzNTA2NTAzMDMgMzMuMlY1Ni41WiIgZmlsbD0iIzFmMjkzMyIgc3Ryb2tlPSIjMWYyOTMzIiBzdHJva2Utd2lkdGg9IjQuNTAiIHN0cm9rZS1saW5lam9pbj0icm91bmQiLz48cmVjdCB4PSIyLjM1IiB5PSIxMTYuMDAiIHdpZHRoPSIyOTAuNDciIGhlaWdodD0iMzQiIHJ4PSI1IiBmaWxsPSIjZTg1OTBjIi8+PHBhdGggZD0iTTIwLjk0NjAyMjA3MjcyNTA0NyAxNDAuNjM2NTMwNDM3NTkzOEMyMi4yNDYwMjIwNzI3MjUwNDcgMTQxLjgzNjUzMDQzNzU5Mzc4IDI0LjE0NjAyMjA3MjcyNTA1IDE0Mi4xMTE1MzA0Mzc1OTM3OSAyNC45NzEwMjIwNzI3MjUwNSAxNDIuMTg2NTMwNDM3NTkzNzdDMjYuOTQ2MDIyMDcyNzI1MDUgMTQyLjM2MTUzMDQzNzU5Mzc5IDI5LjMyMTAyMjA3MjcyNTA1IDE0Mi4xMzY1MzA0Mzc1OTM4IDMwLjk5NjAyMjA3MjcyNTA0NyAxNDAuMTg2NTMwNDM3NTkzNzdDMzIuNDQ2MDIyMDcyNzI1MDUgMTM4LjQ2MTUzMDQzNzU5Mzc4IDMyLjY5NjAyMjA3MjcyNTA1IDEzNi40MTE1MzA0Mzc1OTM4IDMyLjI3MTAyMjA3MjcyNTA0NiAxMzQuOTYxNTMwNDM3NTkzNzhDMzEuNzk2MDIyMDcyNzI1MDQ4IDEzMi45MTE1MzA0Mzc1OTM4IDI5LjkyMTAyMjA3MjcyNTA0OCAxMzIuMDM2NTMwNDM3NTkzOCAyOC4wMjEwMjIwNzI3MjUwNDYgMTMxLjExMTUzMDQzNzU5Mzc5TDI1LjgyMTAyMjA3MjcyNTA1IDEzMC4xMTE1MzA0Mzc1OTM3OUMyMy42NDYwMjIwNzI3MjUwNSAxMjkuMTExNTMwNDM3NTkzNzkgMjQuMDQ2MDIyMDcyNzI1MDQ4IDEyNi44ODY1MzA0Mzc1OTM3OSAyNS44MjEwMjIwNzI3MjUwNSAxMjYuNDExNTMwNDM3NTkzNzhDMjcuMzIxMDIyMDcyNzI1MDUgMTI1LjkzNjUzMDQzNzU5Mzc5IDI4Ljg5NjAyMjA3MjcyNTA0NiAxMjYuOTg2NTMwNDM3NTkzNzkgMjkuMzcxMDIyMDcyNzI1MDQ3IDEyNy4zMzY1MzA0Mzc1OTM3OEMzMC4xNDYwMjIwNzI3MjUwNSAxMjcuODExNTMwNDM3NTkzNzkgMzEuMTQ2MDIyMDcyNzI1MDUgMTI3LjI4NjUzMDQzNzU5Mzc4IDMxLjUyMTAyMjA3MjcyNTA1IDEyNi42MTE1MzA0Mzc1OTM3OUMzMS44NzEwMjIwNzI3MjUwNDcgMTI1LjgzNjUzMDQzNzU5Mzc4IDMxLjUyMTAyMjA3MjcyNTA1IDEyNC44NjE1MzA0Mzc1OTM3OSAzMC43NzEwMjIwNzI3MjUwNSAxMjQuNDYxNTMwNDM3NTkzNzhDMjkuMzIxMDIyMDcyNzI1MDUgMTIzLjYzNjUzMDQzNzU5Mzc5IDI3LjQ5NjAyMjA3MjcyNTA0NyAxMjMuNDYxNTMwNDM3NTkzNzggMjYuMjQ2MDIyMDcyNzI1MDQ3IDEyMy40NjE1MzA0Mzc1OTM3OEMyMy4wOTYwMjIwNzI3MjUwNSAxMjMuNDYxNTMwNDM3NTkzNzggMjEuMDcxMDIyMDcyNzI1MDQ3IDEyNS40MTE1MzA0Mzc1OTM3OCAyMC45MjEwMjIwNzI3MjUwNDggMTI4LjE4NjUzMDQzNzU5Mzc3QzIwLjc3MTAyMjA3MjcyNTA1IDEzMC45NjE1MzA0Mzc1OTM3OCAyMy4wMjEwMjIwNzI3MjUwNSAxMzIuNTExNTMwNDM3NTkzOCAyNS42NDYwMjIwNzI3MjUwNSAxMzMuNTExNTMwNDM3NTkzOEMyNy4xNzEwMjIwNzI3MjUwNDggMTM0LjE4NjUzMDQzNzU5Mzc3IDI4LjQ5NjAyMjA3MjcyNTA0NyAxMzQuNjExNTMwNDM3NTkzNzkgMjguOTQ2MDIyMDcyNzI1MDUgMTM1Ljg2MTUzMDQzNzU5Mzc5QzI5LjMyMTAyMjA3MjcyNTA1IDEzNi44NjE1MzA0Mzc1OTM3OSAyOC42NzEwMjIwNzI3MjUwNDggMTM5LjE2MTUzMDQzNzU5MzggMjYuMDk2MDIyMDcyNzI1MDUgMTM5LjE4NjUzMDQzNzU5Mzc3QzI1LjQ3MTAyMjA3MjcyNTA1IDEzOS4xNjE1MzA0Mzc1OTM4IDI0LjI5NjAyMjA3MjcyNTA0OCAxMzkuMDg2NTMwNDM3NTkzNzggMjIuODk2MDIyMDcyNzI1MDUgMTM4LjE2MTUzMDQzNzU5MzhDMjIuMDcxMDIyMDcyNzI1MDQ3IDEzNy42NjE1MzA0Mzc1OTM4IDIxLjA5NjAyMjA3MjcyNTA1IDEzNy43NjE1MzA0Mzc1OTM4IDIwLjYyMTAyMjA3MjcyNTA0NyAxMzguNTExNTMwNDM3NTkzOEMyMC4xNDYwMjIwNzI3MjUwNSAxMzkuMTg2NTMwNDM3NTkzNzcgMjAuMzIxMDIyMDcyNzI1MDQ3IDEzOS45ODY1MzA0Mzc1OTM3OSAyMC45NDYwMjIwNzI3MjUwNDcgMTQwLjYzNjUzMDQzNzU5MzhaIiBmaWxsPSIjZmZmZmZmIi8+PHBhdGggZD0iTTg0Ljc2ODY2MDMwOTIwMzQgMTIzLjYzNjUzMDQzNzU5Mzc5SDgwLjY5MzY2MDMwOTIwMzRDNzkuNzY4NjYwMzA5MjAzNCAxMjMuNjM2NTMwNDM3NTkzNzkgNzguOTkzNjYwMzA5MjAzNCAxMjQuMjYxNTMwNDM3NTkzNzkgNzguOTkzNjYwMzA5MjAzNCAxMjUuNDM2NTMwNDM3NTkzNzlWMTQwLjQxMTUzMDQzNzU5MzhDNzguOTkzNjYwMzA5MjAzNCAxNDEuNjM2NTMwNDM3NTkzOCA3OS43Njg2NjAzMDkyMDM0IDE0Mi4yMzY1MzA0Mzc1OTM3OSA4MC42OTM2NjAzMDkyMDM0IDE0Mi4yMzY1MzA0Mzc1OTM3OUM4MS42MTg2NjAzMDkyMDM0IDE0Mi4yMzY1MzA0Mzc1OTM3OSA4Mi4zNjg2NjAzMDkyMDM0IDE0MS42MzY1MzA0Mzc1OTM4IDgyLjM2ODY2MDMwOTIwMzQgMTQwLjQxMTUzMDQzNzU5MzhWMTM1LjQ2MTUzMDQzNzU5Mzc4SDg0LjI5MzY2MDMwOTIwMzRDODYuODkzNjYwMzA5MjAzNCAxMzUuNDYxNTMwNDM3NTkzNzggODkuMDkzNjYwMzA5MjAzNCAxMzUuNTM2NTMwNDM3NTkzOCA5MC43MTg2NjAzMDkyMDM0IDEzMi43MzY1MzA0Mzc1OTM3OUM5MS42OTM2NjAzMDkyMDM0MSAxMzEuMDM2NTMwNDM3NTkzOCA5MS43OTM2NjAzMDkyMDM0IDEyOC40MTE1MzA0Mzc1OTM4IDkwLjc0MzY2MDMwOTIwMzQgMTI2LjU2MTUzMDQzNzU5Mzc5Qzg5LjI0MzY2MDMwOTIwMzQgMTIzLjkxMTUzMDQzNzU5Mzc4IDg2Ljc5MzY2MDMwOTIwMzQgMTIzLjYzNjUzMDQzNzU5Mzc5IDg0Ljc2ODY2MDMwOTIwMzQgMTIzLjYzNjUzMDQzNzU5Mzc5Wk04Mi4zNjg2NjAzMDkyMDM0IDEyNi41MTE1MzA0Mzc1OTM3OUg4NS4xMTg2NjAzMDkyMDM0Qzg2Ljg0MzY2MDMwOTIwMzQgMTI2LjUxMTUzMDQzNzU5Mzc5IDg4LjE5MzY2MDMwOTIwMzQxIDEyNy44ODY1MzA0Mzc1OTM3OSA4OC4xOTM2NjAzMDkyMDM0MSAxMjkuNTg2NTMwNDM3NTkzNzhDODguMTkzNjYwMzA5MjAzNDEgMTMxLjI2MTUzMDQzNzU5MzggODYuNzkzNjYwMzA5MjAzNCAxMzIuNjM2NTMwNDM3NTkzOCA4NS4xMTg2NjAzMDkyMDM0IDEzMi42MzY1MzA0Mzc1OTM4SDgyLjM2ODY2MDMwOTIwMzRaIiBmaWxsPSIjZmZmZmZmIi8+PHBhdGggZD0iTTE0Ni41MjcxNDk2MjMwNTQ5IDEyMy40NjE1MzA0Mzc1OTM3OEMxNDEuMTc3MTQ5NjIzMDU0OSAxMjMuNDYxNTMwNDM3NTkzNzggMTM4LjAyNzE0OTYyMzA1NDkgMTI3LjYxMTUzMDQzNzU5Mzc5IDEzOC4wMjcxNDk2MjMwNTQ5IDEzMi44MTE1MzA0Mzc1OTM3N0MxMzguMDI3MTQ5NjIzMDU0OSAxMzguMDExNTMwNDM3NTkzOCAxNDEuMDI3MTQ5NjIzMDU0OSAxNDIuMjM2NTMwNDM3NTkzNzkgMTQ2LjUyNzE0OTYyMzA1NDkgMTQyLjIzNjUzMDQzNzU5Mzc5QzE1MS44MjcxNDk2MjMwNTQ4OCAxNDIuMjM2NTMwNDM3NTkzNzkgMTU1LjA1MjE0OTYyMzA1NDkgMTM4LjAxMTUzMDQzNzU5MzggMTU1LjA1MjE0OTYyMzA1NDkgMTMyLjgxMTUzMDQzNzU5Mzc3QzE1NS4wNTIxNDk2MjMwNTQ5IDEyNy42MTE1MzA0Mzc1OTM3OSAxNTEuNzAyMTQ5NjIzMDU0ODggMTIzLjQ2MTUzMDQzNzU5Mzc4IDE0Ni41MjcxNDk2MjMwNTQ5IDEyMy40NjE1MzA0Mzc1OTM3OFpNMTQxLjQyNzE0OTYyMzA1NDkgMTMyLjgxMTUzMDQzNzU5Mzc3QzE0MS40MjcxNDk2MjMwNTQ5IDEyOS4xNjE1MzA0Mzc1OTM4IDE0My4zNTIxNDk2MjMwNTQ4OCAxMjYuMjg2NTMwNDM3NTkzNzggMTQ2LjUyNzE0OTYyMzA1NDkgMTI2LjI4NjUzMDQzNzU5Mzc4QzE0OS42NTIxNDk2MjMwNTQ5IDEyNi4yODY1MzA0Mzc1OTM3OCAxNTEuNjUyMTQ5NjIzMDU0OSAxMjkuMTYxNTMwNDM3NTkzOCAxNTEuNjUyMTQ5NjIzMDU0OSAxMzIuODExNTMwNDM3NTkzNzdDMTUxLjY1MjE0OTYyMzA1NDkgMTM2LjQzNjUzMDQzNzU5Mzc3IDE0OS43MDIxNDk2MjMwNTQ4OCAxMzkuNDExNTMwNDM3NTkzOCAxNDYuNTI3MTQ5NjIzMDU0OSAxMzkuNDExNTMwNDM3NTkzOEMxNDMuMjUyMTQ5NjIzMDU0OSAxMzkuNDExNTMwNDM3NTkzOCAxNDEuNDI3MTQ5NjIzMDU0OSAxMzYuNDM2NTMwNDM3NTkzNzcgMTQxLjQyNzE0OTYyMzA1NDkgMTMyLjgxMTUzMDQzNzU5Mzc3WiIgZmlsbD0iI2ZmZmZmZiIvPjxwYXRoIGQ9Ik0yMTAuMDg4MDQxNTY0Nzc4OTYgMTIzLjQ2MTUzMDQzNzU5Mzc4QzIwNC43MzgwNDE1NjQ3Nzg5NyAxMjMuNDYxNTMwNDM3NTkzNzggMjAxLjU4ODA0MTU2NDc3ODk2IDEyNy42MTE1MzA0Mzc1OTM3OSAyMDEuNTg4MDQxNTY0Nzc4OTYgMTMyLjgxMTUzMDQzNzU5Mzc3QzIwMS41ODgwNDE1NjQ3Nzg5NiAxMzguMDExNTMwNDM3NTkzOCAyMDQuNTg4MDQxNTY0Nzc4OTYgMTQyLjIzNjUzMDQzNzU5Mzc5IDIxMC4wODgwNDE1NjQ3Nzg5NiAxNDIuMjM2NTMwNDM3NTkzNzlDMjE1LjM4ODA0MTU2NDc3ODk0IDE0Mi4yMzY1MzA0Mzc1OTM3OSAyMTguNjEzMDQxNTY0Nzc4OTcgMTM4LjAxMTUzMDQzNzU5MzggMjE4LjYxMzA0MTU2NDc3ODk3IDEzMi44MTE1MzA0Mzc1OTM3N0MyMTguNjEzMDQxNTY0Nzc4OTcgMTI3LjYxMTUzMDQzNzU5Mzc5IDIxNS4yNjMwNDE1NjQ3Nzg5NCAxMjMuNDYxNTMwNDM3NTkzNzggMjEwLjA4ODA0MTU2NDc3ODk2IDEyMy40NjE1MzA0Mzc1OTM3OFpNMjA0Ljk4ODA0MTU2NDc3ODk3IDEzMi44MTE1MzA0Mzc1OTM3N0MyMDQuOTg4MDQxNTY0Nzc4OTcgMTI5LjE2MTUzMDQzNzU5MzggMjA2LjkxMzA0MTU2NDc3ODk1IDEyNi4yODY1MzA0Mzc1OTM3OCAyMTAuMDg4MDQxNTY0Nzc4OTYgMTI2LjI4NjUzMDQzNzU5Mzc4QzIxMy4yMTMwNDE1NjQ3Nzg5NiAxMjYuMjg2NTMwNDM3NTkzNzggMjE1LjIxMzA0MTU2NDc3ODk2IDEyOS4xNjE1MzA0Mzc1OTM4IDIxNS4yMTMwNDE1NjQ3Nzg5NiAxMzIuODExNTMwNDM3NTkzNzdDMjE1LjIxMzA0MTU2NDc3ODk2IDEzNi40MzY1MzA0Mzc1OTM3NyAyMTMuMjYzMDQxNTY0Nzc4OTQgMTM5LjQxMTUzMDQzNzU5MzggMjEwLjA4ODA0MTU2NDc3ODk2IDEzOS40MTE1MzA0Mzc1OTM4QzIwNi44MTMwNDE1NjQ3Nzg5NiAxMzkuNDExNTMwNDM3NTkzOCAyMDQuOTg4MDQxNTY0Nzc4OTcgMTM2LjQzNjUzMDQzNzU5Mzc3IDIwNC45ODgwNDE1NjQ3Nzg5NyAxMzIuODExNTMwNDM3NTkzNzdaIiBmaWxsPSIjZmZmZmZmIi8+PHBhdGggZD0iTTI3My4zNDg5MzM1MDY1MDMwNCAxMzguOTg2NTMwNDM3NTkzNzlIMjY4LjU5ODkzMzUwNjUwMzA0VjEyNS4yODY1MzA0Mzc1OTM3OEMyNjguNTk4OTMzNTA2NTAzMDQgMTI0LjExMTUzMDQzNzU5Mzc5IDI2Ny43NzM5MzM1MDY1MDMgMTIzLjQ2MTUzMDQzNzU5Mzc4IDI2Ni44NDg5MzM1MDY1MDMwNCAxMjMuNDYxNTMwNDM3NTkzNzhDMjY1LjkyMzkzMzUwNjUwMzAzIDEyMy40NjE1MzA0Mzc1OTM3OCAyNjUuMTQ4OTMzNTA2NTAzIDEyNC4xMTE1MzA0Mzc1OTM3OSAyNjUuMTQ4OTMzNTA2NTAzIDEyNS4yODY1MzA0Mzc1OTM3OFYxNDAuMTYxNTMwNDM3NTkzOEMyNjUuMTQ4OTMzNTA2NTAzIDE0MS4yNjE1MzA0Mzc1OTM4IDI2NS45MjM5MzM1MDY1MDMwMyAxNDEuOTg2NTMwNDM3NTkzNzkgMjY2Ljg0ODkzMzUwNjUwMzA0IDE0MS45ODY1MzA0Mzc1OTM3OUgyNzMuMjQ4OTMzNTA2NTAzQzI3NC4wNzM5MzM1MDY1MDMgMTQxLjk4NjUzMDQzNzU5Mzc5IDI3NC44MjM5MzM1MDY1MDMgMTQxLjMzNjUzMDQzNzU5Mzc4IDI3NC44MjM5MzM1MDY1MDMgMTQwLjUzNjUzMDQzNzU5MzhDMjc0LjgyMzkzMzUwNjUwMyAxMzkuNzExNTMwNDM3NTkzNzggMjc0LjE3MzkzMzUwNjUwMzAzIDEzOC45ODY1MzA0Mzc1OTM3OSAyNzMuMzQ4OTMzNTA2NTAzMDQgMTM4Ljk4NjUzMDQzNzU5Mzc5WiIgZmlsbD0iI2ZmZmZmZiIvPjxkZWZzPjxtYXNrIGlkPSJ0aCIgbWFza1VuaXRzPSJ1c2VyU3BhY2VPblVzZSIgeD0iLTEwIiB5PSItMTAiIHdpZHRoPSIzMzAiIGhlaWdodD0iMTgwIj48cmVjdCB4PSItMTAiIHk9Ii0xMCIgd2lkdGg9IjMzMCIgaGVpZ2h0PSIxODAiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSIxMTEuMzciIGN5PSI2My40NSIgcj0iMzkuODAiIGZpbGw9IiMwMDAiLz48L21hc2s+PC9kZWZzPjxwYXRoIGQ9Ik0xMTEuMzcgMjcuOTAgQzExMS41NCAyNy44OSAxMTIuMDQgMjcuODkgMTEyLjM3IDI3Ljg3IEMxMTIuNzAgMjcuODUgMTEzLjA0IDI3LjgxIDExMy4zNyAyNy43NyBDMTEzLjcwIDI3LjczIDExNC4wNCAyNy42OCAxMTQuMzcgMjcuNjIgQzExNC43MCAyNy41NiAxMTUuMDQgMjcuNDggMTE1LjM3IDI3LjQxIEMxMTUuNzAgMjcuMzMgMTE2LjA0IDI3LjI0IDExNi4zNyAyNy4xNSBDMTE2LjcwIDI3LjA1IDExNy4wNCAyNi45NSAxMTcuMzcgMjYuODQgQzExNy43MCAyNi43MyAxMTguMDQgMjYuNjEgMTE4LjM3IDI2LjQ4IEMxMTguNzAgMjYuMzYgMTE5LjA0IDI2LjIzIDExOS4zNyAyNi4wOSBDMTE5LjcwIDI1Ljk2IDEyMC4wNCAyNS44MSAxMjAuMzcgMjUuNjcgQzEyMC43MCAyNS41MiAxMjEuMDQgMjUuMzcgMTIxLjM3IDI1LjIxIEMxMjEuNzAgMjUuMDUgMTIyLjA0IDI0Ljg5IDEyMi4zNyAyNC43MiBDMTIyLjcwIDI0LjU2IDEyMy4wNCAyNC4zOSAxMjMuMzcgMjQuMjEgQzEyMy43MCAyNC4wNCAxMjQuMDQgMjMuODYgMTI0LjM3IDIzLjY4IEMxMjQuNzAgMjMuNTEgMTI1LjA0IDIzLjMyIDEyNS4zNyAyMy4xNCBDMTI1LjcwIDIyLjk2IDEyNi4wNCAyMi43NyAxMjYuMzcgMjIuNTggQzEyNi43MCAyMi4zOSAxMjcuMDQgMjIuMjAgMTI3LjM3IDIyLjAxIEMxMjcuNzAgMjEuODEgMTI4LjA0IDIxLjYyIDEyOC4zNyAyMS40MiBDMTI4LjcwIDIxLjIyIDEyOS4wNCAyMS4wMSAxMjkuMzcgMjAuODEgQzEyOS43MCAyMC42MCAxMzAuMDQgMjAuMzkgMTMwLjM3IDIwLjE4IEMxMzAuNzAgMTkuOTcgMTMxLjA0IDE5Ljc2IDEzMS4zNyAxOS41NCBDMTMxLjcwIDE5LjMyIDEzMi4wNCAxOS4xMSAxMzIuMzcgMTguODkgQzEzMi43MCAxOC42NyAxMzMuMDQgMTguNDUgMTMzLjM3IDE4LjIzIEMxMzMuNzAgMTguMDEgMTM0LjA0IDE3Ljc5IDEzNC4zNyAxNy41OCBDMTM0LjcwIDE3LjM2IDEzNS4wNCAxNy4xNSAxMzUuMzcgMTYuOTQgQzEzNS43MCAxNi43MyAxMzYuMDQgMTYuNTMgMTM2LjM3IDE2LjMzIEMxMzYuNzAgMTYuMTMgMTM3LjA0IDE1LjkzIDEzNy4zNyAxNS43NSBDMTM3LjcwIDE1LjU3IDEzOC4wNCAxNS4zOSAxMzguMzcgMTUuMjIgQzEzOC43MCAxNS4wNiAxMzkuMDQgMTQuOTAgMTM5LjM3IDE0Ljc2IEMxMzkuNzAgMTQuNjIgMTQwLjA0IDE0LjQ4IDE0MC4zNyAxNC4zNyBDMTQwLjcwIDE0LjI1IDE0MS4wNCAxNC4xNSAxNDEuMzcgMTQuMDYgQzE0MS43MCAxMy45OCAxNDIuMDQgMTMuOTEgMTQyLjM3IDEzLjg2IEMxNDIuNzAgMTMuODEgMTQzLjA0IDEzLjc3IDE0My4zNyAxMy43NSBDMTQzLjcwIDEzLjc0IDE0NC4wNCAxMy43NCAxNDQuMzcgMTMuNzYgQzE0NC43MCAxMy43OSAxNDUuMDQgMTMuODMgMTQ1LjM3IDEzLjg5IEMxNDUuNzAgMTMuOTUgMTQ2LjA0IDE0LjAyIDE0Ni4zNyAxNC4xMCBDMTQ2LjcwIDE0LjE4IDE0Ny4wNCAxNC4yNyAxNDcuMzcgMTQuMzYgQzE0Ny43MCAxNC40NSAxNDguMDQgMTQuNTYgMTQ4LjM3IDE0LjY2IEMxNDguNzAgMTQuNzcgMTQ5LjA0IDE0Ljg4IDE0OS4zNyAxNS4wMCBDMTQ5LjcwIDE1LjEyIDE1MC4wNCAxNS4yNCAxNTAuMzcgMTUuMzYgQzE1MC43MCAxNS40OSAxNTEuMDQgMTUuNjEgMTUxLjM3IDE1Ljc0IEMxNTEuNzAgMTUuODYgMTUyLjA0IDE1Ljk5IDE1Mi4zNyAxNi4xMiBDMTUyLjcwIDE2LjI0IDE1My4wNCAxNi4zNiAxNTMuMzcgMTYuNDggQzE1My43MCAxNi42MCAxNTQuMDQgMTYuNzEgMTU0LjM3IDE2LjgyIEMxNTQuNzAgMTYuOTMgMTU1LjA0IDE3LjAzIDE1NS4zNyAxNy4xMiBDMTU1LjcwIDE3LjIxIDE1Ni4wNCAxNy4zMCAxNTYuMzcgMTcuMzggQzE1Ni43MCAxNy40NiAxNTcuMDQgMTcuNTMgMTU3LjM3IDE3LjYwIEMxNTcuNzAgMTcuNjYgMTU4LjA0IDE3LjcyIDE1OC4zNyAxNy43NyBDMTU4LjcwIDE3LjgyIDE1OS4wNCAxNy44NiAxNTkuMzcgMTcuOTAgQzE1OS43MCAxNy45MyAxNjAuMDQgMTcuOTYgMTYwLjM3IDE3Ljk3IEMxNjAuNzAgMTcuOTkgMTYxLjA0IDE4LjAwIDE2MS4zNyAxOC4wMCBDMTYxLjcwIDE4LjAwIDE2Mi4wNCAxNy45OSAxNjIuMzcgMTcuOTcgQzE2Mi43MCAxNy45NiAxNjMuMDQgMTcuOTMgMTYzLjM3IDE3LjkwIEMxNjMuNzAgMTcuODYgMTY0LjA0IDE3LjgyIDE2NC4zNyAxNy43NyBDMTY0LjcwIDE3LjcyIDE2NS4wNCAxNy42NiAxNjUuMzcgMTcuNjAgQzE2NS43MCAxNy41MyAxNjYuMDQgMTcuNDYgMTY2LjM3IDE3LjM4IEMxNjYuNzAgMTcuMzAgMTY3LjA0IDE3LjIxIDE2Ny4zNyAxNy4xMiBDMTY3LjcwIDE3LjAzIDE2OC4wNCAxNi45MyAxNjguMzcgMTYuODMgQzE2OC43MCAxNi43MiAxNjkuMDQgMTYuNjEgMTY5LjM3IDE2LjUwIEMxNjkuNzAgMTYuMzkgMTcwLjA0IDE2LjI3IDE3MC4zNyAxNi4xNSBDMTcwLjcwIDE2LjAzIDE3MS4wNCAxNS45MCAxNzEuMzcgMTUuNzggQzE3MS43MCAxNS42NSAxNzIuMDQgMTUuNTIgMTcyLjM3IDE1LjM5IEMxNzIuNzAgMTUuMjYgMTczLjA0IDE1LjEzIDE3My4zNyAxNS4wMCBDMTczLjcwIDE0Ljg3IDE3NC4wNCAxNC43NCAxNzQuMzcgMTQuNjEgQzE3NC43MCAxNC40OCAxNzUuMDQgMTQuMzUgMTc1LjM3IDE0LjIyIEMxNzUuNzAgMTQuMTAgMTc2LjA0IDEzLjk3IDE3Ni4zNyAxMy44NSBDMTc2LjcwIDEzLjczIDE3Ny4wNCAxMy42MSAxNzcuMzcgMTMuNTAgQzE3Ny43MCAxMy4zOSAxNzguMDQgMTMuMjggMTc4LjM3IDEzLjE3IEMxNzguNzAgMTMuMDcgMTc5LjA0IDEyLjk3IDE3OS4zNyAxMi44OCBDMTc5LjcwIDEyLjc5IDE4MC4wNCAxMi43MCAxODAuMzcgMTIuNjIgQzE4MC43MCAxMi41NCAxODEuMDQgMTIuNDcgMTgxLjM3IDEyLjQwIEMxODEuNzAgMTIuMzQgMTgyLjA0IDEyLjI4IDE4Mi4zNyAxMi4yMyBDMTgyLjcwIDEyLjE4IDE4My4wNCAxMi4xNCAxODMuMzcgMTIuMTAgQzE4My43MCAxMi4wNyAxODQuMDQgMTIuMDQgMTg0LjM3IDEyLjAzIEMxODQuNzAgMTIuMDEgMTg1LjA0IDEyLjAwIDE4NS4zNyAxMi4wMCBDMTg1LjcwIDEyLjAwIDE4Ni4wNCAxMi4wMSAxODYuMzcgMTIuMDMgQzE4Ni43MCAxMi4wNCAxODcuMDQgMTIuMDcgMTg3LjM3IDEyLjEwIEMxODcuNzAgMTIuMTQgMTg4LjA0IDEyLjE4IDE4OC4zNyAxMi4yMyBDMTg4LjcwIDEyLjI4IDE4OS4wNCAxMi4zNCAxODkuMzcgMTIuNDAgQzE4OS43MCAxMi40NyAxOTAuMDQgMTIuNTQgMTkwLjM3IDEyLjYyIEMxOTAuNzAgMTIuNzAgMTkxLjA0IDEyLjc5IDE5MS4zNyAxMi44OCBDMTkxLjcwIDEyLjk3IDE5Mi4wNCAxMy4wNyAxOTIuMzcgMTMuMTcgQzE5Mi43MCAxMy4yOCAxOTMuMDQgMTMuMzkgMTkzLjM3IDEzLjUwIEMxOTMuNzAgMTMuNjEgMTk0LjA0IDEzLjczIDE5NC4zNyAxMy44NSBDMTk0LjcwIDEzLjk3IDE5NS4wNCAxNC4xMCAxOTUuMzcgMTQuMjIgQzE5NS43MCAxNC4zNSAxOTYuMDQgMTQuNDggMTk2LjM3IDE0LjYxIEMxOTYuNzAgMTQuNzQgMTk3LjA0IDE0Ljg3IDE5Ny4zNyAxNS4wMCBDMTk3LjcwIDE1LjEzIDE5OC4wNCAxNS4yNiAxOTguMzcgMTUuMzkgQzE5OC43MCAxNS41MiAxOTkuMDQgMTUuNjUgMTk5LjM3IDE1Ljc4IEMxOTkuNzAgMTUuOTAgMjAwLjA0IDE2LjAzIDIwMC4zNyAxNi4xNSBDMjAwLjcwIDE2LjI3IDIwMS4wNCAxNi4zOSAyMDEuMzcgMTYuNTAgQzIwMS43MCAxNi42MSAyMDIuMDQgMTYuNzIgMjAyLjM3IDE2LjgzIEMyMDIuNzAgMTYuOTMgMjAzLjA0IDE3LjAzIDIwMy4zNyAxNy4xMiBDMjAzLjcwIDE3LjIxIDIwNC4wNCAxNy4zMCAyMDQuMzcgMTcuMzggQzIwNC43MCAxNy40NiAyMDUuMDQgMTcuNTMgMjA1LjM3IDE3LjYwIEMyMDUuNzAgMTcuNjYgMjA2LjA0IDE3LjcyIDIwNi4zNyAxNy43NyBDMjA2LjcwIDE3LjgyIDIwNy4wNCAxNy44NiAyMDcuMzcgMTcuOTAgQzIwNy43MCAxNy45MyAyMDguMDQgMTcuOTYgMjA4LjM3IDE3Ljk3IEMyMDguNzAgMTcuOTkgMjA5LjA0IDE4LjAwIDIwOS4zNyAxOC4wMCBDMjA5LjcwIDE4LjAwIDIxMC4wNCAxNy45OSAyMTAuMzcgMTcuOTcgQzIxMC43MCAxNy45NiAyMTEuMDQgMTcuOTMgMjExLjM3IDE3LjkwIEMyMTEuNzAgMTcuODYgMjEyLjA0IDE3LjgyIDIxMi4zNyAxNy43NyBDMjEyLjcwIDE3LjcyIDIxMy4wNCAxNy42NiAyMTMuMzcgMTcuNjAgQzIxMy43MCAxNy41MyAyMTQuMDQgMTcuNDYgMjE0LjM3IDE3LjM4IEMyMTQuNzAgMTcuMzAgMjE1LjA0IDE3LjIxIDIxNS4zNyAxNy4xMiBDMjE1LjcwIDE3LjAzIDIxNi4wNCAxNi45MyAyMTYuMzcgMTYuODMgQzIxNi43MCAxNi43MiAyMTcuMDQgMTYuNjEgMjE3LjM3IDE2LjUwIEMyMTcuNzAgMTYuMzkgMjE4LjA0IDE2LjI3IDIxOC4zNyAxNi4xNSBDMjE4LjcwIDE2LjAzIDIxOS4wNCAxNS45MCAyMTkuMzcgMTUuNzggQzIxOS43MCAxNS42NSAyMjAuMDQgMTUuNTIgMjIwLjM3IDE1LjM5IEMyMjAuNzAgMTUuMjYgMjIxLjEyIDE1LjEwIDIyMS4zNyAxNS4wMCBDMjIxLjYyIDE0LjkwIDIyMS43OSAxNC44NCAyMjEuODcgMTQuODAiIGZpbGw9Im5vbmUiIHN0cm9rZT0iI2U4NTkwYyIgc3Ryb2tlLXdpZHRoPSIzLjM1IiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiIG1hc2s9InVybCgjdGgpIi8+PC9zdmc+Cg==")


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
    w = SCALE_MODEL.get("m", "")       # the weight itself is in the display below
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


def _lcd(lang):
    """The weight on the scale now, in the same seven-segment display as the app: in the unit the scale is set to
    (g, kg, oz or lb – grams from 1000 g shown as kg with three decimals), "----" and a word when the scale is off."""
    sc = read_scale(0.8)
    da = lang == "da"
    model = " ".join(x for x in ("DYMO", SCALE_MODEL.get("m", "")) if x)
    if sc.get("ok") and sc.get("grams") is not None:
        u = sc.get("unit") or "g"
        v = sc.get("value") if sc.get("value") is not None else sc.get("grams")
        if u == "g" and abs(v) >= 1000:
            u, dig = "kg", f"{v / 1000:.3f}"
        elif u == "g":
            dig = f"{v:.0f}"
        elif u == "kg":
            dig = f"{v:.3f}"
        else:
            dig = f"{v:.2f}" if u == "lb" else f"{v:.1f}"
        st = ("stabil" if da else "stable") if sc.get("stable", True) else ("bevæger sig …" if da else "moving …")
    else:
        u, dig = (_LAST_UNIT.get("u") or ("g", 1.0))[0], "----"       # the unit of the last weighing, as the app does
        e = str(sc.get("error") or "")
        st = (("for tungt" if da else "too heavy") if "capacity" in e
              else ("tryk på vægtens tænd-knap" if da else "press the scale's power button") if "sender ikke" in e
              else ("vægten er slukket" if da else "the scale is off"))
        model = model if SCALE_MODEL.get("m") else "DYMO"
    return (f'<div class="lcdb"><div>{"På vægten nu" if da else "On the scale now"}</div><div class="lcd"><span class="digs"><span class="ghost">8888</span>'
            f'<span class="dig">{html.escape(dig)}</span></span><span class="u">{html.escape(u)}</span></div><div>{html.escape(model)} · {st}</div></div>')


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
            # a newer station program exists: fetch it now instead of waiting for the hourly timer (at most every 10 minutes)
            if VERSION.isdigit() and int(lat) > int(VERSION) and time.time() - _AUTO_UPD.get("t", 0) > 600:
                _AUTO_UPD["t"] = time.time()
                try:
                    subprocess.Popen(["systemctl", "start", "--no-block", "koch-station-update.service"])
                    log(f"v{lat} is out (this is v{VERSION}) – updating by itself")
                except Exception as e:  # noqa: BLE001
                    log("self-update could not start:", e)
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
            b = (INFO_DA if da else INFO_PAGE).replace("{sw}", _sw(lang)).replace("{lcd}", _lcd(lang)).replace("{devices}", dev).replace("{lang}", lang).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            return self.wfile.write(b)
        if self.path == "/devices":                    # for the station's own page, which refreshes itself
            lang = "da" if _app_lang() == "da" else "en"
            return self._send(200, {"version": VERSION, "devices": _devices(), "sw_html": _sw(lang), "lcd_html": _lcd(lang)})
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

INFO_DA = INFO_PAGE.replace("{intro}", "Sættes op i KOCH Spool Tracker-appen under:") \
    .replace("{path}", "<span>Indstillinger →</span> <span>Printere og udstyr →</span> <span>KOCH Spool-station</span>") \
    .replace("{guide}", "Vejledning ↗")
INFO_PAGE = INFO_PAGE.replace("{intro}", "Set up in the KOCH Spool Tracker app under:") \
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
