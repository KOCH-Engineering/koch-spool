"""Print straight to a Brother P-touch PT-P900 series tape printer (PT-P900W) over the network (raw TCP port 9100),
without a printer driver. Follows Brother's "Raster Command Reference PT-P900/P900W/P950NW/P910BT" v1.02:
the printer reports which tape is loaded, so labels are made for that tape automatically.

The print head has 560 pins (360 dpi). Each raster line is one column across the tape: 70 bytes = 560 bits,
and only the pins over the tape print (the table below)."""
import socket, time

PORT = 9100
HEAD_PINS = 560
LINE_BYTES = 70
DPI = 360
# TZe tape width (mm) -> (pins left of the print area, print area pins), from the reference's table 2.3.5
PINS = {4: (248, 48), 6: (240, 64), 9: (219, 106), 12: (197, 150), 18: (155, 234), 24: (112, 320), 36: (45, 454)}
WIDTH_MM = {4: 3.5}            # the printer reports 3.5 mm tape as 4

MEDIA = {0x00: "ingen tape", 0x01: "lamineret", 0x03: "ikke-lamineret", 0x04: "stof", 0x11: "krympeflex 2:1",
         0x13: "Flexi", 0x17: "krympeflex 3:1", 0xFF: "ukendt tape"}
# status bytes 24/25 – tape and text colour (Brother raster command reference, PT-P900 series)
TAPE_COLOR = {0x01: "hvid", 0x02: "anden farve", 0x03: "klar", 0x04: "rød", 0x05: "blå", 0x06: "gul", 0x07: "grøn", 0x08: "sort",
              0x09: "klar (hvid tekst)", 0x20: "mat hvid", 0x21: "mat klar", 0x22: "mat sølv", 0x23: "satin guld", 0x24: "satin sølv",
              0x30: "blå (D)", 0x31: "rød (D)", 0x40: "fluorescerende orange", 0x41: "fluorescerende gul", 0x50: "bær-pink", 0x51: "lysegrå",
              0x52: "limegrøn", 0x60: "gul (F)", 0x61: "pink (F)", 0x62: "blå (F)", 0x70: "hvid (krympeflex)", 0x90: "hvid (Flexi)", 0x91: "gul (Flexi)",
              0xF0: "rensetape", 0xF1: "stencil", 0xFF: "ingen kassette / ukompatibel"}
TEXT_COLOR = {0x01: "hvid", 0x02: "anden farve", 0x04: "rød", 0x05: "blå", 0x08: "sort", 0x0A: "guld", 0x62: "blå (F)",
              0xF0: "rensetape", 0xF1: "stencil", 0xFF: "ingen kassette / ukompatibel"}
# colours as #rrggbb for drawing the label preview in the loaded tape's colours
COLOR_HEX = {"hvid": "#ffffff", "klar": "#f4f6f8", "klar (hvid tekst)": "#f4f6f8", "rød": "#d32f2f", "blå": "#1e5bc6", "gul": "#ffd600",
             "grøn": "#2e9d4b", "sort": "#000000", "mat hvid": "#fafafa", "mat klar": "#f0f2f4", "mat sølv": "#c0c4c8", "satin guld": "#c9a43c",
             "satin sølv": "#b8bcc0", "guld": "#c9a43c", "fluorescerende orange": "#ff7a1a", "fluorescerende gul": "#f4ff3a",
             "blå (D)": "#1e5bc6", "rød (D)": "#d32f2f", "gul (F)": "#ffd600", "pink (F)": "#ff7eb3", "blå (F)": "#1e5bc6", "bær-pink": "#d6336c", "lysegrå": "#cfd3d6", "limegrøn": "#9ad23c", "pink": "#ff7eb3", "hvid (krympeflex)": "#ffffff",
             "hvid (Flexi)": "#ffffff", "gul (Flexi)": "#ffd600"}

ERR1 = {0x01: "ingen tape", 0x02: "tapen er sluppet op", 0x04: "kniven sidder fast", 0x08: "svagt batteri",
        0x40: "forkert strømforsyning"}
ERR2 = {0x01: "forkert tape", 0x04: "kommunikationsfejl", 0x08: "bufferen er fuld", 0x10: "låget er åbent",
        0x20: "printeren er for varm", 0x40: "sort markering ikke fundet", 0x80: "systemfejl"}


def _talk(host, payload, want=32, timeout=8):
    with socket.create_connection((host, PORT), timeout=timeout) as s:
        s.sendall(payload)
        if not want:
            return b""
        buf, t0 = b"", time.time()
        while len(buf) < want and time.time() - t0 < timeout:
            try:
                chunk = s.recv(want - len(buf))
            except socket.timeout:
                break
            if not chunk:
                break
            buf += chunk
        return buf


def _talk_steps(host, steps, want=32, timeout=4):
    """Send a list of byte strings, with pauses (numbers, seconds) between them, then read the reply."""
    with socket.create_connection((host, PORT), timeout=timeout) as s:
        for st in steps:
            if isinstance(st, (int, float)):
                time.sleep(st)
            else:
                s.sendall(st)
        buf, t0 = b"", time.time()
        while len(buf) < want and time.time() - t0 < timeout:
            try:
                chunk = s.recv(want - len(buf))
            except socket.timeout:
                break
            if not chunk:
                break
            buf += chunk
        return buf


INV = b"\x00" * 200
# ways to ask for the status – printers in P-touch Template mode differ; probe() tries them and remembers the one that works
VARIANTS = [
    ("nulstil → raster → status", [INV + b"\x1b@" + b"\x1bia\x01" + b"\x1biS"]),
    ("kun status", [b"\x1biS"]),
    ("nulstil, pause, status", [INV + b"\x1b@", 0.5, b"\x1biS"]),
    ("nulstil → raster, pause, status", [INV + b"\x1b@" + b"\x1bia\x01", 0.5, b"\x1biS"]),
    ("raster → status (uden nulstil)", [b"\x1bia\x01" + b"\x1biS"]),
    ("raster → nulstil → status", [INV + b"\x1bia\x01" + b"\x1b@" + b"\x1biS"]),
]
_variant = {}     # host -> index into VARIANTS that answered


def _snmp_get(host, oids, community=b"public", timeout=2.0, pdu_type=0xA0, raw=False):
    """Minimal SNMPv1 GET (no library): returns {oid: value as text}. Used only to see what the printer tells over SNMP."""
    def enc_len(n):
        return bytes([n]) if n < 128 else (lambda b: bytes([0x80 | len(b)]) + b)(n.to_bytes((n.bit_length() + 7) // 8, "big"))
    def tlv(t, v):
        return bytes([t]) + enc_len(len(v)) + v
    def enc_oid(o):
        p = [int(x) for x in o.split(".")]
        out = bytes([40 * p[0] + p[1]])
        for n in p[2:]:
            b = [n & 0x7F]
            n >>= 7
            while n:
                b.insert(0, 0x80 | (n & 0x7F)); n >>= 7
            out += bytes(b)
        return out
    vbs = b"".join(tlv(0x30, tlv(0x06, enc_oid(o)) + b"\x05\x00") for o in oids)
    pdu = tlv(pdu_type, tlv(0x02, b"\x01") + tlv(0x02, b"\x00") + tlv(0x02, b"\x00") + tlv(0x30, vbs))
    msg = tlv(0x30, tlv(0x02, b"\x00") + tlv(0x04, community) + pdu)
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(timeout)
    try:
        s.sendto(msg, (host, 161)); data = s.recv(4096)
    finally:
        s.close()
    def rd(b, i):
        t = b[i]; n = b[i + 1]; i += 2
        if n & 0x80:
            k = n & 0x7F; n = int.from_bytes(b[i:i + k], "big"); i += k
        return t, b[i:i + n], i + n
    def dec_oid(v):
        p = [v[0] // 40, v[0] % 40]; n = 0
        for x in v[1:]:
            n = (n << 7) | (x & 0x7F)
            if not x & 0x80:
                p.append(n); n = 0
        return ".".join(map(str, p))
    out = {}
    _, msgv, _ = rd(data, 0)
    i = 0
    for _ in range(2):
        _, _, i = rd(msgv, i)
    _, pduv, _ = rd(msgv, i)
    j = 0
    for _ in range(3):
        _, _, j = rd(pduv, j)
    _, vbl, _ = rd(pduv, j)
    k = 0
    while k < len(vbl):
        _, vb, k = rd(vbl, k)
        _, ov, m = rd(vb, 0)
        t, val, _ = rd(vb, m)
        if raw:
            out[dec_oid(ov)] = (t, val)
            continue
        out[dec_oid(ov)] = (val.decode("latin-1", "replace") if t == 0x04 else str(int.from_bytes(val, "big")) if t in (0x02, 0x41, 0x42, 0x43) else val.hex())
    return out


# Printer-MIB (RFC 3805) input tray 1: media name, type, colour, width – what a printer may report over SNMP
SNMP_OIDS = {"1.3.6.1.2.1.1.1.0": "sysDescr", "1.3.6.1.2.1.43.8.2.1.12.1.1": "prtInputMediaName", "1.3.6.1.2.1.43.8.2.1.21.1.1": "prtInputMediaType",
             "1.3.6.1.2.1.43.8.2.1.22.1.1": "prtInputMediaColor", "1.3.6.1.2.1.43.8.2.1.4.1.1": "prtInputMediaDimXFeedDir"}


def _snmp_try(host, oids, tries=2, **k):
    for i in range(tries):
        try:
            return _snmp_get(host, oids, **k)
        except (TimeoutError, socket.timeout):
            if i == tries - 1:
                raise
    return {}


def snmp_walk(host, root="1.3.6.1.4.1.2435", limit=600, seconds=20):
    """GETNEXT through a subtree (Brother's own, by default): [(oid, type, bytes)]. Each request is retried once."""
    out, oid, t0 = [], root, time.time()
    while len(out) < limit and time.time() - t0 < seconds:
        got = _snmp_try(host, [oid], pdu_type=0xA1, raw=True, timeout=3.0)
        if not got:
            break
        nxt, (t, val) = next(iter(got.items()))
        if not nxt.startswith(root + ".") or nxt == oid or t in (0x80, 0x81, 0x82):
            break
        out.append((nxt, t, val)); oid = nxt
    return out


# Brother OIDs where label printers are known to keep their status/media info (tried with a plain GET)
BROTHER_OIDS = ["1.3.6.1.4.1.2435.3.3.9.1.6.1.0", "1.3.6.1.4.1.2435.2.3.9.4.2.1.5.5.8.0", "1.3.6.1.4.1.2435.2.3.9.1.1.7.0",
                "1.3.6.1.4.1.2435.2.4.3.2435.5.36.1.0"]
WALK_ROOTS = ["1.3.6.1.2.1.43.8.2.1", "1.3.6.1.4.1.2435.3.3.9", "1.3.6.1.4.1.2435.2.3.9", "1.3.6.1.4.1.2435"]


def _snmp_interesting(walk):
    """From a walk: anything that is a 32-byte status (starts 0x80), or text about tape, media or colour."""
    hits = []
    for oid, t, v in walk:
        if t == 0x04 and len(v) >= 32 and v[0] == 0x80:
            hits.append((oid, "status", v))
        elif t == 0x04:
            txt = v.decode("latin-1", "replace")
            if any(w in txt.lower() for w in ("mm", "tape", "media", "color", "colour", "laminat", "white", "black", "tze")) or (len(v) >= 16 and b"\x80" in v[:4]):
                hits.append((oid, "text", v))
    return hits


def probe(host):
    """Try every way of asking for the status and report exactly what came back – for the log, and to remember what works."""
    lines, found = [], None
    for i, (how, steps) in enumerate(VARIANTS):
        try:
            b = _talk_steps(host, steps, timeout=2)
        except Exception as e:  # noqa: BLE001
            lines.append(f"{how}: {e.__class__.__name__}: {e}"); continue
        if len(b) >= 32 and b[0] == 0x80:
            st = parse_status(b)
            lines.append(f"{how}: SVAR {len(b)} byte – {st['tape_mm']} mm {st['media_name']}, {st.get('text_color')} på {st.get('tape_color')} (bytes 24/25 = {b[24]:#04x}/{b[25]:#04x})")
            _variant[host] = i; _silent.pop(host, None); found = st
            break
        lines.append(f"{how}: {len(b)} byte" + (f" ({b[:32].hex(' ')})" if b else " – intet svar"))
    try:
        got = _snmp_get(host, list(SNMP_OIDS))
        lines.append("SNMP: " + "; ".join(f"{SNMP_OIDS.get(k, k)} = {v}" for k, v in got.items()))
    except Exception as e:  # noqa: BLE001
        lines.append(f"SNMP: intet svar ({e.__class__.__name__})")
    if not found:
        hits = []
        for oid in BROTHER_OIDS:                       # plain GETs first – they work even where GETNEXT doesn't
            try:
                got = _snmp_try(host, [oid], raw=True, timeout=3.0)
                t, v = next(iter(got.values()))
                if t in (0x80, 0x81, 0x82):
                    lines.append(f"Brother-SNMP {oid}: findes ikke"); continue
                lines.append(f"Brother-SNMP {oid}: {len(v)} byte"); hits.append((oid, "text", v))
            except Exception as e:  # noqa: BLE001
                lines.append(f"Brother-SNMP {oid}: {e.__class__.__name__}")
        for root in WALK_ROOTS:
            try:
                walk = snmp_walk(host, root, seconds=8)
                lines.append(f"SNMP-gennemgang {root}: {len(walk)} felter")
                hits += _snmp_interesting(walk)
            except Exception as e:  # noqa: BLE001
                lines.append(f"SNMP-gennemgang {root}: stoppede ({e.__class__.__name__})")
        seen = set()
        for oid, kind, v in hits:
            if oid in seen or len(seen) >= 30:
                continue
            seen.add(oid)
            if len(v) >= 32 and v[0] == 0x80:
                try:
                    st = parse_status(v[:32])
                    lines.append(f"  {oid}: STATUS – {st['tape_mm']} mm {st['media_name']}, {st.get('text_color')} på {st.get('tape_color')} ({v[:32].hex(' ')})")
                    _snmp_status_oid[host] = oid; found = dict(st, source="snmp")
                    continue
                except NoStatus:
                    pass
            txt = v.decode("latin-1", "replace")
            lines.append(f"  {oid}: {txt[:120]!r}" + (f" [{v[:40].hex(' ')}]" if any(c < 32 and c not in (9, 10, 13) for c in v[:120]) else ""))
    return found, lines


_snmp_status_oid = {}     # host -> Brother OID that held the 32-byte status


class NoStatus(Exception):
    """The printer took the connection but sent no status back (some network setups only print, one way)."""


def parse_status(b):
    if len(b) < 32 or b[0] != 0x80:
        raise NoStatus(f"svarede med {len(b)} byte" + (f": {b[:32].hex(' ')}" if b else ""))
    errs = [t for k, t in ERR1.items() if b[8] & k] + [t for k, t in ERR2.items() if b[9] & k]
    tape_c, text_c = TAPE_COLOR.get(b[24]), TEXT_COLOR.get(b[25])
    return {"model": chr(b[4]), "width_mm": b[10], "tape_mm": WIDTH_MM.get(b[10], b[10]), "media": b[11],
            "media_name": MEDIA.get(b[11], f"type {b[11]:#04x}"), "errors": errs, "status_type": b[18],
            "tape_color": tape_c, "text_color": text_c, "tape_hex": COLOR_HEX.get(tape_c or ""), "text_hex": COLOR_HEX.get(text_c or ""),
            "color_codes": [b[24], b[25]], "source": "printer"}


_silent = {}      # host -> time it last gave no status on port 9100 (then the web page is asked straight away)


def status(host):
    """Which tape is loaded, and any errors (cover open, no tape …).
    Some printers (Henrik's PT-P900W in P-touch Template mode) never answer on port 9100; waiting for that costs
    seconds on every print, so after one silent answer the web page is used for 10 minutes."""
    if time.time() - _silent.get(host, 0) > 600:
        try:
            # initialise FIRST, then switch to raster mode – the other way round ESC @ puts a printer in
            # P-touch Template mode straight back into it, and it never answers the status request
            return parse_status(_talk_steps(host, VARIANTS[_variant.get(host, 0)][1], timeout=3))
        except NoStatus:
            _silent[host] = time.time()
    if host in _snmp_status_oid:
        try:
            t, v = next(iter(_snmp_get(host, [_snmp_status_oid[host]], raw=True).values()))
            return dict(parse_status(v[:32]), source="snmp")
        except Exception:  # noqa: BLE001
            pass
    web = web_status(host)              # the printer's own web page also shows the tape ("Media Type 12mm")
    if web:
        return web
    raise NoStatus("intet svar")


_web_cache = {}


def web_status(host):
    """Read tape width and state from the printer's web page (Status: Device Status / Media Type). Cached 15 s."""
    hit = _web_cache.get(host)
    if hit and time.time() - hit[0] < 15:
        return hit[1]
    res = _web_status(host)
    _web_cache[host] = (time.time(), res)
    return res


def _web_status(host):
    import re, html, urllib.request
    for path in ("/home/status.html", "/general/status.html", "/"):
        try:
            with urllib.request.urlopen(f"http://{host}{path}", timeout=5) as r:
                page = r.read(300000).decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            continue
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))
        m = re.search(r"Media Type\s*:?\s*([\d.]+)\s*mm", text, re.I)
        if not m:
            continue
        w = float(m.group(1))
        state = re.search(r"Device Status\s*:?\s*([A-Za-z][A-Za-z ]{1,30}?)\s+(?:Automatic|Emulation|Media|$)", text)
        st = (state.group(1).strip() if state else "")
        width = 4 if w == 3.5 else int(round(w))
        errs = [] if (not st or st.upper().startswith(("READY", "SLEEP"))) else [st.lower()]
        if re.search(r"Media Status\s*:?\s*Empty", text, re.I):
            errs.append("ingen tape")
        return {"model": "o", "width_mm": width, "tape_mm": w if w % 1 else int(w), "media": 0x01, "media_name": "lamineret (fra printerens webside)",
                "errors": errs, "status_type": 0, "source": "web"}
    return None


def _packbits(row):
    out, i, n = bytearray(), 0, len(row)
    while i < n:
        j = i
        while j + 1 < n and row[j + 1] == row[i] and j - i < 127:
            j += 1
        if j > i:                                   # a run of 2..128 equal bytes
            out += bytes([(257 - (j - i + 1)) & 0xFF, row[i]])
            i = j + 1
            continue
        j = i                                       # literal bytes until the next run
        while j + 1 < n and j - i < 127 and not (j + 2 < n and row[j + 1] == row[j + 2]):
            j += 1
        out += bytes([j - i]) + bytes(row[i:j + 1])
        i = j + 1
    return bytes(out)


def raster_lines(img, width_mm, flip=False, shift_mm=0.0):
    """A label picture (PIL, any mode; height = across the tape, width = along it) -> raster lines.
    The picture is scaled to the print area of the tape and turned black/white."""
    from PIL import Image
    left, pins = PINS[width_mm]
    g = img.convert("L")
    if g.height != pins:
        g = g.resize((max(1, round(g.width * pins / g.height)), pins), Image.LANCZOS)
    if flip:
        g = g.transpose(Image.FLIP_TOP_BOTTOM)
    bw = g.point(lambda v: 255 if v < 128 else 0, "1")        # 1 = ink
    px = bw.load()
    shift = round(shift_mm * DPI / 25.4)          # calibration: + moves the print down on the tape
    lines = []
    for x in range(bw.width):                     # one raster line per column along the tape
        bits = bytearray(LINE_BYTES)
        for y in range(pins):
            if px[x, y]:
                p = left + y + shift
                if p < 0 or p >= HEAD_PINS:
                    continue
                bits[p >> 3] |= 0x80 >> (p & 7)
        lines.append(bytes(bits))
    return lines


def job(pages, width_mm, media=0x01, margin_dots=14, cut_each=True, flip=False, shift_mm=0.0, chain=False, half_cut=False):
    """Bytes for a print job: one label per picture, cut after each, feed and cut after the last.
    half_cut: perforate (cut through the tape but not the backing) between the labels and cut only after the last,
    so a row of labels comes out as one strip that is easy to peel one by one."""
    out = bytearray(b"\x00" * 200 + b"\x1b@" + b"\x1bia\x01")
    for i, img in enumerate(pages):
        lines = raster_lines(img, width_mm, flip, shift_mm)
        n = len(lines)
        page_flag = 0 if (i == 0 and len(pages) > 1) else (2 if i == len(pages) - 1 else 1)
        out += b"\x1biz" + bytes([0x02 | 0x04 | 0x80, media, width_mm, 0]) + n.to_bytes(4, "little") + bytes([page_flag, 0])
        out += b"\x1biM" + bytes([0x40 if cut_each else 0x00])           # auto cut
        out += b"\x1biA" + bytes([min(255, len(pages)) if half_cut else 1])  # full cut after every label – or only after the last
        # chain printing on: the last label stays in the printer and is cut off when the next job starts – no tape wasted
        # on feeding it out; off: feed and cut after the last label
        out += b"\x1biK" + bytes([(0x00 if chain else 0x08) | (0x04 if half_cut else 0x00)])
        out += b"\x1bid" + int(margin_dots).to_bytes(2, "little")
        out += b"M\x02"                                                   # TIFF PackBits
        for ln in lines:
            if not any(ln):
                out += b"Z"
            else:
                c = _packbits(ln)
                out += b"G" + len(c).to_bytes(2, "little") + c
        out += b"\x1a" if i == len(pages) - 1 else b"\x0c"
    return bytes(out)


def print_pages(host, pages, width_mm, media=0x01, flip=False, shift_mm=0.0, margin_mm=1.0, chain=False, half_cut=False):
    data = job(pages, width_mm, media, margin_dots=max(14, round(margin_mm * DPI / 25.4)), flip=flip, shift_mm=shift_mm,
               chain=chain, half_cut=half_cut)
    _talk(host, data, want=0, timeout=30)
    return len(data)
