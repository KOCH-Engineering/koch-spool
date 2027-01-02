"""Filament inventory server – KOCH Engineering, Henrik J. Koch, Denmark.

FastAPI + SQLite. Keeps filaments (products), spools (physical rolls), storage locations,
printers and print jobs (multi-filament), with images, product/buy links, compatibility
checks, label PDFs and an API for the NFC/scale station.
"""
import os, re, io, json, gzip, time, uuid, sqlite3, threading, urllib.request, urllib.parse, urllib.error, base64, hashlib
from contextlib import contextmanager
from fastapi import FastAPI, UploadFile, File, Header, HTTPException, Body, Request
from fastapi.responses import FileResponse, JSONResponse, Response, RedirectResponse, HTMLResponse
import mimetypes
import html as html_lib
mimetypes.add_type("application/wasm", ".wasm")   # the barcode reader (zxing-wasm) is streamed only with the right type
from fastapi.staticfiles import StaticFiles

APP_NAME = os.environ.get("APP_NAME", "KOCH Spool Tracker")
APP_REPO = os.environ.get("APP_REPO", "KOCH-Engineering/koch-spool")
ACCESS_CODE = os.environ.get("ACCESS_CODE", "").strip()
PUBLIC_URL_ENV = os.environ.get("PUBLIC_URL", "").rstrip("/")
PUBLIC_URL = PUBLIC_URL_ENV      # an address typed in the app (meta 'public_url') wins – see _public_url_load()
DATA = os.environ.get("DATA_DIR", "/data")
DB_PATH = os.path.join(DATA, "filament.db")
IMG_DIR = os.path.join(DATA, "images")
HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")
CATALOG_PATH = os.environ.get("CATALOG", os.path.join(HERE, "catalog.json.gz"))
SHA = os.environ.get("APP_SHA", "dev")
_SHA12 = re.sub(r"[^0-9A-Za-z]", "", SHA)[:12] or "dev"      # in picture links, so a new logo is never served from a cache
os.makedirs(IMG_DIR, exist_ok=True)

app = FastAPI(title=APP_NAME)
_lock = threading.RLock()

# ------------------------------------------------------------------ database
SCHEMA = """
CREATE TABLE IF NOT EXISTS filaments(
  id INTEGER PRIMARY KEY, catalog_slug TEXT, brand TEXT NOT NULL DEFAULT '', name TEXT NOT NULL DEFAULT '',
  type TEXT NOT NULL DEFAULT '', color TEXT DEFAULT '', colors2 TEXT DEFAULT '[]', tags TEXT DEFAULT '[]',
  diameter REAL DEFAULT 1.75, density REAL, nozzle_min INTEGER, nozzle_max INTEGER, bed_min INTEGER, bed_max INTEGER,
  chamber INTEGER, chamber_min INTEGER, chamber_max INTEGER, preheat INTEGER, dry_temp INTEGER, dry_time INTEGER,
  shore_a INTEGER, shore_d INTEGER, nominal_g REAL, empty_g REAL, gtin TEXT, low_g REAL, notes TEXT DEFAULT '',
  created REAL, updated REAL);
CREATE TABLE IF NOT EXISTS images(
  id INTEGER PRIMARY KEY, filament_id INTEGER NOT NULL REFERENCES filaments(id) ON DELETE CASCADE,
  url TEXT, file TEXT, sort INTEGER DEFAULT 0, created REAL);
CREATE TABLE IF NOT EXISTS links(
  id INTEGER PRIMARY KEY, filament_id INTEGER NOT NULL REFERENCES filaments(id) ON DELETE CASCADE,
  kind TEXT NOT NULL DEFAULT 'buy', label TEXT DEFAULT '', url TEXT NOT NULL, price REAL, currency TEXT DEFAULT 'DKK',
  created REAL);
CREATE TABLE IF NOT EXISTS locations(id INTEGER PRIMARY KEY, name TEXT NOT NULL, notes TEXT DEFAULT '', wled_url TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS printers(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, model TEXT DEFAULT '', tools INTEGER DEFAULT 1, nozzle_d REAL DEFAULT 0.4,
  hardened INTEGER DEFAULT 0, max_nozzle INTEGER DEFAULT 290, max_bed INTEGER DEFAULT 120, enclosed INTEGER DEFAULT 1,
  filter INTEGER DEFAULT 0, diameter REAL DEFAULT 1.75, notes TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS spools(
  id INTEGER PRIMARY KEY, filament_id INTEGER NOT NULL REFERENCES filaments(id), location_id INTEGER REFERENCES locations(id),
  nfc_uid TEXT UNIQUE, remaining_g REAL, empty_g REAL, gross_g REAL, status TEXT DEFAULT 'active',
  opened_at TEXT, dried_at TEXT, price REAL, notes TEXT DEFAULT '', slot TEXT DEFAULT '', led INTEGER, created REAL, updated REAL);
CREATE TABLE IF NOT EXISTS fil_events(
  id INTEGER PRIMARY KEY, filament_id INTEGER NOT NULL REFERENCES filaments(id) ON DELETE CASCADE, ts REAL,
  kind TEXT, src TEXT DEFAULT '', changes TEXT DEFAULT '[]');
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY, spool_id INTEGER NOT NULL REFERENCES spools(id) ON DELETE CASCADE, ts REAL,
  kind TEXT, delta_g REAL, remaining_g REAL, note TEXT DEFAULT '', job_id INTEGER);
CREATE TABLE IF NOT EXISTS print_runs(
  id INTEGER PRIMARY KEY, printer_id INTEGER REFERENCES printers(id) ON DELETE SET NULL, ts REAL, file TEXT DEFAULT '',
  state TEXT DEFAULT 'done', progress REAL, duration_s REAL, grams TEXT DEFAULT '[]', settings TEXT DEFAULT '{}', meta TEXT DEFAULT '{}',
  spools TEXT DEFAULT '[]', job_id INTEGER, rating INTEGER, issues TEXT DEFAULT '[]', note TEXT DEFAULT '', photo TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS areas(id INTEGER PRIMARY KEY, room_id INTEGER, name TEXT NOT NULL, notes TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS pool_members(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, key TEXT NOT NULL, created REAL, seen REAL, generated TEXT, items TEXT DEFAULT '[]');
CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY, who TEXT DEFAULT '', created REAL, text TEXT DEFAULT '', seen INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS pool_invites(code TEXT PRIMARY KEY, name TEXT DEFAULT '', email TEXT DEFAULT '', created REAL, used REAL);
CREATE TABLE IF NOT EXISTS jobs(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, printer_id INTEGER REFERENCES printers(id), ts REAL,
  status TEXT DEFAULT 'done', notes TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS job_lines(
  id INTEGER PRIMARY KEY, job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE, tool INTEGER,
  spool_id INTEGER REFERENCES spools(id), grams REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS pairs(
  id INTEGER PRIMARY KEY, type_a TEXT NOT NULL, type_b TEXT NOT NULL, relation TEXT NOT NULL, note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS ai_lookups(id INTEGER PRIMARY KEY, ts REAL, model TEXT, web INTEGER, kind TEXT, offered INTEGER DEFAULT 0,
  used INTEGER, cost REAL, secs REAL, error TEXT DEFAULT '', warned INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS mounted(printer_id INTEGER NOT NULL, tool INTEGER NOT NULL DEFAULT 1, spool_id INTEGER NOT NULL, since TEXT,
  PRIMARY KEY(printer_id, tool));
CREATE TABLE IF NOT EXISTS ocr_samples(id INTEGER PRIMARY KEY, ch TEXT NOT NULL, vec TEXT NOT NULL, created TEXT);
CREATE TABLE IF NOT EXISTS ocr_reads(id INTEGER PRIMARY KEY, read TEXT, answer TEXT, ok INTEGER, created TEXT);
CREATE TABLE IF NOT EXISTS rooms(id INTEGER PRIMARY KEY, name TEXT NOT NULL, notes TEXT DEFAULT '');
"""

# Starting points for material pairs in multi-material prints (editable in the app)
SEED_PAIRS = [
    ("PLA", "PETG", "weak", "Hæfter dårligt til hinanden – godt som slip-lag mellem støtte og emne"),
    ("PLA", "PVA", "soluble", "PVA som vandopløselig støtte til PLA"),
    ("PLA", "BVOH", "soluble", "BVOH som vandopløselig støtte til PLA"),
    ("ABS", "HIPS", "soluble", "HIPS som støtte til ABS (opløses i limonen)"),
    ("ABS", "ASA", "bonds", "Hæfter godt sammen"),
    ("PLA", "TPU", "bonds", "Hæfter godt – blødt/hårdt-kombinationer"),
    ("PETG", "TPU", "bonds", "Hæfter godt – blødt/hårdt-kombinationer"),
    ("PETG", "PCTG", "bonds", "Beslægtede materialer, hæfter godt"),
]
# more starting points (added once to existing installations too; rules of thumb – adjust to your experience)
SEED_PAIRS_2 = [
    ("PETG", "BVOH", "soluble", "BVOH som vandopløselig støtte til PETG"),
    ("ASA", "HIPS", "soluble", "HIPS som støtte til ASA (opløses i limonen)"),
    ("PA", "BVOH", "soluble", "BVOH som vandopløselig støtte til nylon"),
    ("ABS", "PC", "bonds", "Hæfter godt – PC/ABS-blandinger findes netop derfor"),
    ("ASA", "PC", "bonds", "Hæfter godt"),
    ("PLA", "ABS", "weak", "Hæfter dårligt og meget forskellige temperaturer – kun som slip-lag"),
    ("PETG", "PC", "weak", "Hæfter dårligt – kan bruges som slip-lag/støtteflade"),
    ("PLA", "PLA", "bonds", "Samme materiale – hæfter godt (fx to farver)"),
    ("PETG", "PETG", "bonds", "Samme materiale – hæfter godt (fx to farver)"),
    ("TPU", "ABS", "bonds", "Hæfter rimeligt – blødt/hårdt"),
    ("PLA", "PC", "avoid", "For stor forskel i temperatur"),
]
SEED_PRINTERS = [
    ("Prusa CORE One INDX", "CORE One INDX", 8, 0.4, 0, 290, 120, 1, 0, "Tjek antal værktøjer, dyser og temperaturer"),
    ("Prusa CORE One+", "CORE One+ Gen2", 1, 0.4, 0, 290, 120, 1, 0, "Tjek dyse og temperaturer"),
]


MIGRATE = [("spools", "full_g", "REAL"), ("pool_members", "email", "TEXT DEFAULT ''"), ("spools", "connect_instance", "TEXT DEFAULT ''"), ("spools", "nfc_k", "INTEGER DEFAULT 0"), ("spools", "currency", "TEXT DEFAULT 'DKK'"), ("locations", "wled_url", "TEXT DEFAULT ''"), ("spools", "slot", "TEXT DEFAULT ''"), ("spools", "led", "INTEGER"),
           ("printers", "link_url", "TEXT DEFAULT ''"), ("printers", "link_auth", "TEXT DEFAULT 'apikey'"),
           ("printers", "link_user", "TEXT DEFAULT 'maker'"), ("printers", "link_secret", "TEXT DEFAULT ''"),
           ("printers", "link_info", "TEXT DEFAULT ''"), ("printers", "auto_config", "INTEGER DEFAULT 1"),
           ("printers", "max_chamber", "INTEGER"), ("printers", "connect_uuid", "TEXT DEFAULT ''"), ("locations", "room_id", "INTEGER"), ("spools", "ext_id", "TEXT"), ("spools", "nfc", "TEXT DEFAULT ''"), ("spools", "nfc_info", "TEXT DEFAULT ''"),
           ("spools", "label_q", "INTEGER DEFAULT 0"), ("print_runs", "shared", "REAL"),
           ("spools", "loan_to", "TEXT DEFAULT ''"), ("spools", "loan_since", "REAL"), ("spools", "loan_out_g", "REAL"), ("locations", "area_id", "INTEGER"), ("spools", "batch", "TEXT DEFAULT ''")]   # label print queue: 0 = no, 1 = queued and ticked, 2 = queued, not ticked


def _meta(c, k):
    r = c.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
    return r[0] if r else None


def _set_meta(c, k, v):
    c.execute("INSERT OR REPLACE INTO meta(k,v) VALUES(?,?)", (k, v))


_lang_cache = [0.0, "en"]


def ui_lang():
    """The app's language (meta 'lang', set under Settings; default English or DEFAULT_LANG)."""
    if time.time() - _lang_cache[0] > 3:
        try:
            c = db()
            try:
                _lang_cache[1] = _meta(c, "lang") or os.environ.get("DEFAULT_LANG", "en")
            finally:
                c.close()
        except Exception:  # noqa: BLE001
            pass
        _lang_cache[0] = time.time()
    return "da" if _lang_cache[1] == "da" else "en"


def T(da, en):
    """Text for PDFs and files made by the server, in the app's language."""
    return da if ui_lang() == "da" else en


def db():
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c


@contextmanager
def tx():
    with _lock:
        c = db()
        try:
            yield c
            c.commit()
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()


def _host(u):
    m = re.match(r"^https?://(?:www\.)?([^/:?#]+)", u or "")
    return m.group(1).lower() if m else ""


def _is_maker_site(url, brand):
    """True if the address belongs to the brand itself (creality.com for Creality, prusa3d.com for Prusament):
    the host shares a piece of at least 5 letters (or the whole short brand) with the brand name."""
    h = re.sub(r"[^a-z0-9]", "", _host(url).rsplit(".", 1)[0]) if _host(url) else ""
    b = re.sub(r"[^a-z0-9]", "", (brand or "").lower())
    if not h or not b:
        return False
    n = min(5, len(b))
    return any(b[i:i + n] in h for i in range(len(b) - n + 1))


def _fix_maker_links(c):
    """Links called "Producentens produktside" that point at a shop get the shop's name instead."""
    for r in c.execute("SELECT l.id, l.url, l.filament_id, f.brand FROM links l JOIN filaments f ON f.id=l.filament_id"
                       " WHERE l.label='Producentens produktside'").fetchall():
        if _is_maker_site(r["url"], r["brand"]):
            continue
        same = [o for o in c.execute("SELECT id, url FROM links WHERE filament_id=? AND id<>?", (r["filament_id"], r["id"]))
                if _host(o["url"]) == _host(r["url"])]
        if same:      # the shop is already linked (with its price) – the wrongly named copy goes
            c.execute("DELETE FROM links WHERE id=?", (r["id"],))
        else:
            c.execute("UPDATE links SET kind='buy', label=? WHERE id=?", (_host(r["url"]), r["id"]))


def init_db():
    with tx() as c:
        c.executescript(SCHEMA)
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("DROP TABLE IF EXISTS trusted")      # the old one-way share links – replaced by invitations (both ways)
        for t, col, typ in MIGRATE:
            if col not in [r[1] for r in c.execute(f"PRAGMA table_info({t})")]:
                c.execute(f"ALTER TABLE {t} ADD COLUMN {col} {typ}")
        if not c.execute("SELECT v FROM meta WHERE k='seeded'").fetchone():
            c.executemany("INSERT INTO pairs(type_a,type_b,relation,note) VALUES(?,?,?,?)", SEED_PAIRS)
            c.executemany("INSERT INTO printers(name,model,tools,nozzle_d,hardened,max_nozzle,max_bed,enclosed,filter,notes)"
                          " VALUES(?,?,?,?,?,?,?,?,?,?)", SEED_PRINTERS)
            c.execute("INSERT INTO meta VALUES('seeded','1')")
        if not c.execute("SELECT v FROM meta WHERE k='areas1'").fetchone():
            groups = {}
            for l in c.execute("SELECT id, name, notes, room_id FROM locations WHERE room_id IS NOT NULL AND area_id IS NULL"):
                groups.setdefault((l["room_id"], re.sub(r"\s+", " ", l["name"]).strip().lower()), []).append(dict(l))
            for (rid, _), ls in groups.items():
                if len(ls) < 2:
                    continue
                area = re.sub(r"^(på|i|ved|under)\s+", "", ls[0]["name"].strip(), flags=re.I)
                area = area[:1].upper() + area[1:]
                aid = c.execute("INSERT INTO areas(room_id,name) VALUES(?,?)", (rid, area)).lastrowid
                for n, l in enumerate(ls, 1):
                    nm = (l["notes"] or "").strip() or f"{area} {n}"
                    c.execute("UPDATE locations SET area_id=?, name=?, notes=? WHERE id=?", (aid, nm[:1].upper() + nm[1:], "", l["id"]))
            c.execute("INSERT INTO meta VALUES('areas1','1')")
        if not c.execute("SELECT v FROM meta WHERE k='pairs2'").fetchone():
            for a, b, rel, note in SEED_PAIRS_2:
                if not c.execute("SELECT 1 FROM pairs WHERE (type_a=? AND type_b=?) OR (type_a=? AND type_b=?)", (a, b, b, a)).fetchone():
                    c.execute("INSERT INTO pairs(type_a,type_b,relation,note) VALUES(?,?,?,?)", (a, b, rel, note))
            c.execute("INSERT INTO meta VALUES('pairs2','1')")
        if not c.execute("SELECT v FROM meta WHERE k='indxfix'").fetchone():
            c.execute("UPDATE printers SET tools=8 WHERE tools=1 AND (name LIKE '%INDX%' OR model LIKE '%INDX%')")
            c.execute("INSERT INTO meta VALUES('indxfix','1')")
        if not c.execute("SELECT v FROM meta WHERE k='makerlinks1'").fetchone():
            _fix_maker_links(c)
            c.execute("INSERT INTO meta VALUES('makerlinks1','1')")
        if not c.execute("SELECT v FROM meta WHERE k='chamber55'").fetchone():
            c.execute("UPDATE printers SET max_chamber=55 WHERE max_chamber IS NULL AND (model LIKE '%CORE One%' OR name LIKE '%CORE One%')")
            c.execute("INSERT INTO meta VALUES('chamber55','1')")


init_db()


def rows(cur):
    return [dict(r) for r in cur.fetchall()]


def one(c, sql, *a):
    r = c.execute(sql, a).fetchone()
    return dict(r) if r else None


def now():
    return time.time()


# ------------------------------------------------------------------ app log (what the integrations did, and why)
import collections as _collections
_LOG = _collections.deque(maxlen=3000)
_LOG_LOCK = threading.Lock()
LOG_PATH = os.path.join(DATA, "app.log")


def applog(area, msg, level="info", **data):
    """One line in the app's own log – shown under Settings → Log and kept in /data/app.log (about the last 2 MB)."""
    e = {"t": time.time(), "area": area, "level": level, "msg": str(msg)[:600]}
    if data:
        e["data"] = {k: (v if isinstance(v, (int, float, bool)) or v is None else str(v)[:300]) for k, v in data.items()}
    with _LOG_LOCK:
        _LOG.append(e)
        try:
            if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > 1_000_000:
                os.replace(LOG_PATH, LOG_PATH + ".1")
            with open(LOG_PATH, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(e, ensure_ascii=False) + "\n")
        except OSError:
            pass
    print(f"[{area}] {level}: {msg}", flush=True)


def _log_load():
    for pth in (LOG_PATH + ".1", LOG_PATH):
        try:
            with open(pth, encoding="utf-8") as fh:
                for line in fh:
                    try:
                        _LOG.append(json.loads(line))
                    except ValueError:
                        pass
        except OSError:
            pass


_log_load()


def next_spool_id(c):
    """The next spool number. Never reuses a number, even if the newest spool was deleted – it may already be
    written on a spool by hand."""
    hw = _meta(c, "spool_hw")
    n = (int(hw) if hw else c.execute("SELECT COALESCE(MAX(id),0) FROM spools").fetchone()[0]) + 1
    while c.execute("SELECT 1 FROM spools WHERE id=?", (n,)).fetchone():   # a spool moved to a higher number by hand: skip it
        n += 1
    return n


def spool_code(i):
    """Short spool id that is easy to write on a spool by hand: K001, K002 … (older labels say S-0001 – both are understood)."""
    return f"K{int(i):03d}"


# ------------------------------------------------------------------ access
def code_ok(request: Request):
    if not ACCESS_CODE:
        return True
    c = request.headers.get("x-access-code") or request.cookies.get("ac") or request.query_params.get("ac") or ""
    return c.strip() == ACCESS_CODE


# ------------------------------------------------------------------ demo: the real app with your filaments, read-only
# Everything that arrives on the demo address (e.g. demo.kocheng.dk – a second public hostname on the same
# Cloudflare tunnel) is a demo visitor, whatever cookies or headers they send. A visitor may look at a fixed list
# of read-only pages; nothing can be changed, and prices, values, notes, who a spool is lent to, printer and
# shelf-light addresses never leave the server. Each visitor has a request limit, and answers are cached briefly
# so many visitors cost the Pi little.
DEMO_GET = re.compile(r"^/api/(version|overview|filaments|filaments/\d+|filaments/\d+/printers|spools|spools/\d+|stock|locations|"
                      r"locations/\d+|rooms|areas|search|catalog|catalog/facets|catalog/item/[^/]+|next-code|pairs|pairs/for|printers|"
                      r"printers/status|runs|runs/summary|runs/\d+|packaging|labels/queue|community|lookup|system|health|brother|ai/credit|demo/partdb|jobs)$")
DEMO_POST = {"/api/scan/resolve", "/api/demo/leave"}   # reading a code is a look-up, not a change; leave frees the place
DEMO_STRIP = {"price", "value", "value_dkk", "list_price", "per_kg", "cost", "notes", "loan_to", "loaned_to", "loan", "nfc_uid",
              "wled_url", "link_url", "link_user", "link_auth", "link_info", "host", "ip", "serial", "token", "key", "fx",
              "missing_price", "batch", "key_error", "flip", "shift", "margin", "chain", "half_cut", "mgmt_set", "key_set"}
_demo_hits, _demo_cache = {}, {}
DEMO_MAX = int(os.environ.get("DEMO_MAX", "10"))     # visitors inside at the same time
DEMO_IDLE = int(os.environ.get("DEMO_IDLE", "180"))  # a visitor who does nothing for 3 minutes gives the place on
_demo_in, _demo_wait = {}, {}                         # sid -> last seen (inside) / (joined, last seen) (waiting)


def _demo_queue_pos(sid, now):
    """0 = inside; otherwise the place in the queue (1 = next)."""
    for d in (_demo_in,):
        for k in [k for k, t in d.items() if now - t > DEMO_IDLE]:
            d.pop(k, None)
    for k in [k for k, (j, t) in _demo_wait.items() if now - t > 30]:     # left the queue page
        _demo_wait.pop(k, None)
    if sid in _demo_in:
        _demo_in[sid] = now
        return 0
    order = sorted(_demo_wait, key=lambda k: _demo_wait[k][0])
    free = _demo_max_cur - len(_demo_in)
    if free > 0 and (sid not in _demo_wait and not order or sid in order[:free]):
        _demo_wait.pop(sid, None)
        _demo_in[sid] = now
        return 0
    joined = _demo_wait.get(sid, (now, now))[0]
    _demo_wait[sid] = (joined, now)
    order = sorted(_demo_wait, key=lambda k: _demo_wait[k][0])
    return order.index(sid) + 1


DEMO_QUEUE_PAGE = """<!doctype html><html lang="da"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="5"><title>KOCH Spool Tracker – demo</title><meta name="description" content="Free, self-hosted filament inventory for 3D printing: scan spools, find unknown filaments with AI, print labels, Prusa printers take off what they use."><meta property="og:type" content="website"><meta property="og:site_name" content="KOCH Spool Tracker"><meta property="og:title" content="KOCH Spool Tracker – know every spool"><meta property="og:description" content="Free, self-hosted filament inventory for 3D printing: scan spools, find unknown filaments with AI, print labels, Prusa printers take off what they use. Live demo with a real filament stock."><meta property="og:image" content="https://koch-engineering.github.io/koch-spool/docs/brochure/img/share.png?v=7"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image"><link rel="icon" href="/static/icon.svg">
<style>body{font:17px/1.5 system-ui,sans-serif;background:#f4f5f7;color:#1f2933;display:grid;place-items:center;min-height:100vh;margin:0}
.c{background:#fff;border:1px solid #e3e6ea;border-radius:14px;padding:2rem 2.4rem;text-align:center;max-width:26rem}
.n{font-size:3.2rem;font-weight:800;color:#e8590c;line-height:1.1}img{height:54px;margin-bottom:.8rem}.m{color:#6b7682;font-size:.9rem}</style></head>
<body><div class="c"><img src="/static/logo.svg?v={_SHA12}" alt="KOCH Spool"><div>Der er mange i demoen lige nu.<br>Du er i kø som nummer</div><div class="n">{pos}</div>
<div class="m">Siden åbner af sig selv, når det er din tur.<br>You are number {pos} in the queue – the page opens by itself.</div></div></body></html>"""
DEMO_QUEUE_PAGE = DEMO_QUEUE_PAGE.replace("{_SHA12}", _SHA12)


def _demo_conf():
    global _demo_max_cur
    with tx() as c:
        try:
            _demo_max_cur = max(1, min(100, int(_meta(c, "demo_max") or DEMO_MAX)))
        except ValueError:
            _demo_max_cur = DEMO_MAX
        return {"on": (_meta(c, "demo_on") or "0") == "1", "host": (os.environ.get("DEMO_HOST") or _meta(c, "demo_host") or "").strip().lower(),
                "max": _demo_max_cur}


DEMO_BOT = re.compile(r"facebookexternalhit|Facebot|meta-externalagent|Twitterbot|LinkedInBot|Slackbot|Discordbot|TelegramBot|WhatsApp|"
                      r"redditbot|Discourse|SkypeUriPreview|Applebot|bingbot|Googlebot|embedly|bot\b|crawler|spider|preview", re.I)
_demo_max_cur = DEMO_MAX   # places at a time: set on the Demo card (meta demo_max), env DEMO_MAX is the default


def is_demo(request: Request):
    """Demo if ANY host header names the demo address. A visitor can add X-Forwarded-Host themselves, so a header
    can only ever make a request a demo – never turn a demo request into a full one."""
    d = _demo_conf()
    if not d["host"]:
        return False, d
    names = [request.headers.get(h, "") for h in ("host", "x-forwarded-host", "x-original-host")] + [request.url.hostname or ""]
    hit = any(d["host"] in [x.split(":")[0].strip().lower() for x in n.split(",")] for n in names if n)
    # the browser always knows the address it is on: on the demo address the page sets this cookie. If a tunnel
    # does not pass the address on, this still makes it a demo. Like the headers, it can only ever make a demo.
    hit = hit or request.cookies.get("ksdemoview") == "1" or request.headers.get("x-ks-demo") == "1"
    return hit, d


_demo_alias = {"t": 0, "map": {}}


def _demo_names():
    """Your room, area and place names never leave in the demo: each gets a plain stand-in that keeps the
    structure (Workshop → Rack A → Shelf 1). Same real name → same stand-in on every page. Cached 20 s."""
    if time.time() - _demo_alias["t"] < 20:
        return _demo_alias["map"]
    da = ui_lang() == "da"
    rooms = ["Værksted", "Lager", "Kontor", "Kælder", "Garage", "Loft", "Skur", "Værelse"] if da else ["Workshop", "Store room", "Office", "Basement", "Garage", "Attic", "Shed", "Room"]
    rack, shelf, spot, room_n = ("Reol", "Hylde", "Plads", "Rum") if da else ("Rack", "Shelf", "Spot", "Room")
    m = {}
    with tx() as c:
        rs = rows(c.execute("SELECT id, name FROM rooms ORDER BY id"))
        ar = rows(c.execute("SELECT id, room_id, name FROM areas ORDER BY id"))
        ls = rows(c.execute("SELECT id, room_id, area_id, name FROM locations ORDER BY id"))
    for i, r in enumerate(rs):
        m.setdefault(r["name"], rooms[i] if i < len(rooms) else f"{room_n} {i + 1}")
    for rid in {a["room_id"] for a in ar}:
        for j, a in enumerate([a for a in ar if a["room_id"] == rid]):
            m.setdefault(a["name"], f"{rack} {chr(65 + j % 26)}")
    groups = {}
    for l in ls:
        groups.setdefault((l["room_id"], l["area_id"]), []).append(l)
    for (rid, aid), g in groups.items():
        for j, l in enumerate(g):
            m.setdefault(l["name"], f"{shelf if aid else spot} {j + 1}")
    _demo_alias.update(t=time.time(), map=m)
    return m


def _alias(v, names):
    if v in names:
        return names[v]
    for sep in (" · ", " → ", " / ", " > "):         # "Kontor · ved printere" → "Kontor"'s and the place's stand-ins
        if sep in v:
            parts = v.split(sep)
            if any(p.strip() in names for p in parts):
                return sep.join(names.get(p.strip(), p) for p in parts)
    return v


def _scrub(o, names=None):
    names = _demo_names() if names is None else names
    if isinstance(o, dict):
        return {k: _scrub(v, names) for k, v in o.items() if k not in DEMO_STRIP}
    if isinstance(o, list):
        return [_scrub(v, names) for v in o]
    if isinstance(o, str):
        o = re.sub(r"\b\d{1,3}(\.\d{1,3}){3}(:\d+)?\b", "•••", o)      # no addresses of your own network in any text
        return _alias(o, names) if names else o
    return o


DEMO_BROTHER = {"configured": True, "demo": True, "host": "", "note": "Demo",
                "status": {"width_mm": 24, "tape_mm": 24, "media_name": "Laminated tape", "errors": [], "tape_color": "hvid",
                           "text_color": "sort", "tape_hex": "#ffffff", "text_hex": "#111111"}}


# ---- who looks at the demo: one row per visitor per day, the country from Cloudflare (CF-IPCountry) – no IP address is kept
_demo_vseen = {}
# Meta (Facebook) also checks links with an ordinary browser name; such a visit comes from one of its data-centre towns,
# looks at one page and clicks nothing – count that as a robot too
META_TOWNS = ("Altoona", "Columbus", "New Albany", "DeKalb", "Fort Worth", "Gallatin", "Los Lunas", "Social Circle", "Prineville",
              "Forest City", "Henrico", "Sandston", "Papillion", "Eagle Mountain", "Huntsville", "Mesa", "Kansas City", "Jeffersonville",
              "Temple", "Stanton Springs", "Richland Parish")
BOT_SQL = ("(bot = 1 OR (country = 'US' AND hits = 0 AND pages <= 1 AND city IN (" + ",".join("'" + t + "'" for t in META_TOWNS) + ")))")


def _demo_vdb(c):
    c.execute("""CREATE TABLE IF NOT EXISTS demo_visits(day TEXT, sid TEXT, country TEXT, first REAL, last REAL,
                 hits INTEGER DEFAULT 0, pages INTEGER DEFAULT 0, PRIMARY KEY(day, sid))""")
    cols = [r[1] for r in c.execute("PRAGMA table_info(demo_visits)")]
    if "city" not in cols:
        c.execute("ALTER TABLE demo_visits ADD COLUMN city TEXT DEFAULT ''")
    if "bot" not in cols:
        c.execute("ALTER TABLE demo_visits ADD COLUMN bot INTEGER DEFAULT 0")
        # visits counted before robots were told apart: Meta's link-preview robots come from its data-centre towns
        c.execute("""UPDATE demo_visits SET bot = 1 WHERE country = 'US' AND city IN ('Altoona','Columbus','New Albany','DeKalb','Fort Worth',
                     'Gallatin','Los Lunas','Social Circle','Prineville','Forest City','Henrico','Sandston','Papillion','Eagle Mountain',
                     'Huntsville','Mesa','Kansas City','Jeffersonville','Temple','Stanton Springs','Richland Parish')""")


def _demo_visit(sid, request, now, path):
    page = not path.startswith("/api/")
    last = _demo_vseen.get(sid, 0)
    if not page and now - last < 20:          # API calls are counted in batches, so the database is not written on every click
        _demo_vseen[sid + ":n"] = _demo_vseen.get(sid + ":n", 0) + 1
        return
    n = _demo_vseen.pop(sid + ":n", 0) + 1
    _demo_vseen[sid] = now
    if len(_demo_vseen) > 20000:
        _demo_vseen.clear()
    cc = re.sub(r"[^A-Z]", "", (request.headers.get("cf-ipcountry") or "").upper())[:2] or "??"
    # the city comes from Cloudflare's "Add visitor location headers" (cf-ipcity); only the town name is kept, never the IP
    city = request.headers.get("cf-ipcity") or ""
    try:
        city = city.encode("latin-1").decode("utf-8")      # headers arrive as latin-1; Cloudflare sends UTF-8 names
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    city = re.sub(r"[\x00-\x1f<>\"]", "", city).strip()[:60]
    day = time.strftime("%Y-%m-%d", time.localtime(now))
    try:
        with tx() as c:
            _demo_vdb(c)
            c.execute("""INSERT INTO demo_visits(day,sid,country,city,first,last,hits,pages,bot) VALUES(?,?,?,?,?,?,?,?,?)
                         ON CONFLICT(day,sid) DO UPDATE SET last=excluded.last, hits=hits+excluded.hits, pages=pages+excluded.pages,
                         country=CASE WHEN excluded.country != '??' THEN excluded.country ELSE country END,
                         city=CASE WHEN excluded.city != '' THEN excluded.city ELSE city END""",
                      (day, sid[:32], cc, city, now, now, 0 if page else n, 1 if page else 0,
                       1 if DEMO_BOT.search(request.headers.get("user-agent") or "") else 0))
            if int(now) % 97 == 0:
                c.execute("DELETE FROM demo_visits WHERE day < ?", (time.strftime("%Y-%m-%d", time.localtime(now - 365 * 86400)),))
    except Exception:  # noqa: BLE001 – counting visitors must never break the demo
        pass


_demo_load_mem = {"b": 0, "in": 0, "wait": 0, "saved": 0}


def _demo_load_note(now):
    """Remember how full the demo was: per 10-minute slot the most visitors inside at once, the longest queue and the cap."""
    b = int(now // 600 * 600)
    inside = sum(1 for t in _demo_in.values() if now - t <= DEMO_IDLE)
    waiting = sum(1 for j, t in _demo_wait.values() if now - t <= 30)
    m = _demo_load_mem
    if m["b"] != b:
        m.update(b=b, **{"in": 0, "wait": 0, "saved": 0})
    if inside <= m["in"] and waiting <= m["wait"] and now - m["saved"] < 300:
        return
    m["in"], m["wait"] = max(m["in"], inside), max(m["wait"], waiting)
    if now - m["saved"] < 15 and waiting == 0:
        return
    m["saved"] = now
    try:
        with tx() as c:
            c.execute("CREATE TABLE IF NOT EXISTS demo_load(slot INTEGER PRIMARY KEY, inside INTEGER, waiting INTEGER, cap INTEGER)")
            c.execute("""INSERT INTO demo_load(slot,inside,waiting,cap) VALUES(?,?,?,?) ON CONFLICT(slot) DO UPDATE SET
                         inside=MAX(inside,excluded.inside), waiting=MAX(waiting,excluded.waiting), cap=excluded.cap""",
                      (b, m["in"], m["wait"], _demo_max_cur))
            if b % 86400 == 0:
                c.execute("DELETE FROM demo_load WHERE slot < ?", (b - 400 * 86400,))
    except Exception:  # noqa: BLE001 – the statistics must never break the demo
        pass


@app.get("/api/demo/load")
def demo_load(day: str = ""):
    """For the owner: one day hour by hour (most inside at once, longest queue, cap), and the days the cap was reached."""
    day = day if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day or "") else time.strftime("%Y-%m-%d")
    t0 = time.mktime(time.strptime(day, "%Y-%m-%d"))
    with tx() as c:
        c.execute("CREATE TABLE IF NOT EXISTS demo_load(slot INTEGER PRIMARY KEY, inside INTEGER, waiting INTEGER, cap INTEGER)")
        rs = rows(c.execute("SELECT slot, inside, waiting, cap FROM demo_load WHERE slot >= ? AND slot < ?", (t0, t0 + 86400)))
        since = time.time() - 30 * 86400
        allr = rows(c.execute("SELECT slot, inside, waiting, cap FROM demo_load WHERE slot >= ? ORDER BY slot", (since,)))
        vdays = [r["day"] for r in rows(c.execute("SELECT DISTINCT day FROM demo_visits ORDER BY day DESC LIMIT 60"))] if \
            c.execute("SELECT 1 FROM sqlite_master WHERE name='demo_visits'").fetchone() else []
    hours = []
    for h in range(24):
        hs = [r for r in rs if t0 + h * 3600 <= r["slot"] < t0 + (h + 1) * 3600]
        hours.append({"h": h, "inside": max([r["inside"] for r in hs] or [0]), "waiting": max([r["waiting"] for r in hs] or [0]),
                      "cap": max([r["cap"] for r in hs] or [_demo_max_cur])})
    hit = {}
    for r in allr:                                    # a slot reached the cap when the demo was full or people waited
        if r["waiting"] > 0 or r["inside"] >= r["cap"]:
            d = time.strftime("%Y-%m-%d", time.localtime(r["slot"]))
            x = hit.setdefault(d, {"day": d, "slots": 0, "waiting": 0, "first": r["slot"], "last": r["slot"]})
            x["slots"] += 1; x["waiting"] = max(x["waiting"], r["waiting"]); x["last"] = r["slot"]
    return {"day": day, "hours": hours, "cap": _demo_max_cur, "hit": sorted(hit.values(), key=lambda x: x["day"], reverse=True),
            "days": sorted(set(vdays + [time.strftime("%Y-%m-%d")]), reverse=True)}


@app.get("/api/demo/queue-preview")
def demo_queue_preview(pos: int = 3):
    """For the owner: the queue page exactly as a waiting visitor sees it (it does not reload or join the queue)."""
    page = DEMO_QUEUE_PAGE.replace("{pos}", str(max(1, min(99, pos))))
    page = re.sub(r'<meta http-equiv="refresh"[^>]*>', "", page)
    return Response(page, media_type="text/html", headers={"Cache-Control": "no-store"})


@app.get("/api/demo/stats")
def demo_stats():
    """For the owner only (the demo cannot reach it): who is looking now, visits per period, countries and a visit log."""
    now = time.time()
    inside = sum(1 for t in _demo_in.values() if now - t <= DEMO_IDLE)
    waiting = sum(1 for j, t in _demo_wait.values() if now - t <= 30)
    d = lambda days: time.strftime("%Y-%m-%d", time.localtime(now - days * 86400))
    with tx() as c:
        _demo_vdb(c)
        cnt = lambda since: one(c, "SELECT COUNT(DISTINCT sid) n FROM demo_visits WHERE day >= ? AND NOT " + BOT_SQL + "", since)["n"]
        per = {"today": cnt(d(0)), "week": cnt(d(6)), "month": cnt(d(29)), "all": one(c, "SELECT COUNT(DISTINCT sid) n FROM demo_visits WHERE NOT " + BOT_SQL + "")["n"],
               "robots": one(c, "SELECT COUNT(DISTINCT sid) n FROM demo_visits WHERE day >= ? AND " + BOT_SQL + "", d(29))["n"]}
        countries = rows(c.execute("SELECT country, COUNT(DISTINCT sid) n FROM demo_visits WHERE day >= ? AND NOT " + BOT_SQL + " GROUP BY country ORDER BY n DESC", (d(29),)))
        days = rows(c.execute("SELECT day, COUNT(DISTINCT sid) n FROM demo_visits WHERE day >= ? AND NOT " + BOT_SQL + " GROUP BY day ORDER BY day", (d(29),)))
        cities = rows(c.execute("SELECT country, city, COUNT(DISTINCT sid) n FROM demo_visits WHERE day >= ? AND city != '' AND NOT " + BOT_SQL + " "
                                   "GROUP BY country, city ORDER BY n DESC LIMIT 30", (d(29),)))
        log = rows(c.execute("SELECT day, country, city, first, last, hits, pages, " + BOT_SQL + " AS bot FROM demo_visits ORDER BY last DESC LIMIT 100"))
    for v in log:
        v["minutes"] = max(1, round((v["last"] - v["first"]) / 60))
        v["live"] = now - v["last"] < DEMO_IDLE
    return {"now": {"inside": inside, "waiting": waiting, "max": _demo_max_cur}, "visitors": per, "countries": countries, "cities": cities, "days": days, "log": log}


async def _demo(request: Request, call_next, conf):
    p = request.url.path
    if not conf["on"]:
        return JSONResponse({"detail": "Demoen er slået fra"}, status_code=403) if p.startswith("/api/") else Response(
            "<!doctype html><meta charset=utf-8><title>KOCH Spool</title><body style='font:16px system-ui;padding:3rem'>Demoen er slået fra.</body>",
            media_type="text/html", status_code=403)
    ip = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "?")
    now = time.time()
    if p.startswith("/static/"):              # the page's own files: cached by the browser, never limited or queued
        return await call_next(request)
    # a queue: a fixed number of visitors at a time; the rest see their place in line and are let in by turns
    sid = request.cookies.get("ksdemo") or uuid.uuid4().hex
    pos = _demo_queue_pos(sid, now)
    if pos:
        _demo_load_note(now)                # a visitor had to wait: remember it
    if pos:
        if p.startswith("/api/"):
            return JSONResponse({"detail": f"Du er i kø som nummer {pos}", "queue": pos}, status_code=503)
        r = Response(DEMO_QUEUE_PAGE.replace("{pos}", str(pos)), media_type="text/html", headers={"Cache-Control": "no-store"})
        r.set_cookie("ksdemo", sid, max_age=86400, httponly=True, samesite="lax")
        return r
    _demo_visit(sid, request, now, p)
    if sid in _demo_in and DEMO_BOT.search(request.headers.get("user-agent") or ""):
        _demo_in[sid] = min(_demo_in[sid], now - DEMO_IDLE + 10)      # a link-preview robot frees its place after ~10 s
    _demo_load_note(now)
    if p.startswith("/api/"):
        hits = [t for t in _demo_hits.get(ip, []) if now - t < 60]
        if len(hits) >= 180:                  # 3 a second for a whole minute – far more than a person clicking
            return JSONResponse({"detail": "For mange forespørgsler – vent et øjeblik"}, status_code=429)
        _demo_hits[ip] = hits + [now]
        if len(_demo_hits) > 5000:
            _demo_hits.clear()
    if p == "/api/demo/leave":                # the tab was closed: the place goes on in 10 s unless they come back (a reload)
        if sid in _demo_in:
            _demo_in[sid] = now - DEMO_IDLE + 10
        return Response(status_code=204)
    if p.startswith("/api/"):
        # a label printer that is "there" in the demo: printing is shown, nothing is sent to a real printer
        if request.method == "POST" and p == "/api/brother/print":
            try:
                src = str((await request.json()).get("src") or "")
            except Exception:  # noqa: BLE001
                src = ""
            if "/label/location" in src:
                return JSONResponse({"detail": "Labels til placeringer er ikke med i demoen"}, status_code=403)
            m = re.search(r"ids=([\d,]+)", src)
            try:                                     # the tape that is really in the printer, as the status shows it
                with tx() as c:
                    host = _brother(c)["host"]
                import brother_pt
                tape = (brother_pt.status(host) or {}).get("width_mm") if host else None
            except Exception:  # noqa: BLE001
                tape = None
            return JSONResponse({"demo": True, "labels": len([x for x in m.group(1).split(",") if x]) if m else 1, "tape_mm": tape or 24})
        allowed = (request.method == "GET" and DEMO_GET.match(p)) or (request.method == "POST" and p in DEMO_POST)
        if not allowed:
            return JSONResponse({"detail": "Det er en demo – ændringer gemmes ikke" if request.method != "GET" else "Ikke med i demoen"}, status_code=403)
    elif p.startswith("/label/") or p.startswith("/img/"):
        if request.method != "GET" or p.startswith("/label/print"):
            return JSONResponse({"detail": "Det er en demo – der printes ikke"}, status_code=403)
        if p.startswith("/label/location"):           # these would show your own room and place names
            return JSONResponse({"detail": "Labels til placeringer er ikke med i demoen"}, status_code=403)
    elif not (p.startswith("/static/") or p in ("/", "/favicon.ico", "/manifest.webmanifest", "/sw.js")):
        return JSONResponse({"detail": "Ikke med i demoen"}, status_code=404)       # /mcp, shared links and the rest
    ck = (p, str(request.url.query)) if request.method == "GET" and p.startswith("/api/") else None
    if ck and ck in _demo_cache and now - _demo_cache[ck][0] < 20:
        return Response(_demo_cache[ck][1], media_type="application/json", headers={"X-Demo-Cache": "1"})   # sid already has its cookie
    resp = await call_next(request)
    if p.startswith("/api/") and resp.headers.get("content-type", "").startswith("application/json"):
        body = b"".join([chunk async for chunk in resp.body_iterator])
        try:
            data = json.loads(body or b"null")
            if p == "/api/version" and isinstance(data, dict):
                data.update(demo=True, update=False, building=False, coming=[], installing=False, can_install=False)
            body = json.dumps(_scrub(data), ensure_ascii=False).encode()
        except ValueError:
            pass
        if ck and resp.status_code == 200:
            if len(_demo_cache) > 500:
                _demo_cache.clear()
            _demo_cache[ck] = (now, body)
        resp = Response(body, status_code=resp.status_code, media_type="application/json")
    if request.cookies.get("ksdemo") != sid:
        resp.set_cookie("ksdemo", sid, max_age=86400, httponly=True, samesite="lax")
    return resp


_seen_hosts = {}      # the addresses the app is reached on (host -> last time) – shown in the Demo card


@app.middleware("http")
async def guard(request: Request, call_next):
    h = (request.headers.get("host") or "").split(":")[0].strip().lower()[:80]
    if h:
        _seen_hosts[h] = time.time()
        if len(_seen_hosts) > 30:
            _seen_hosts.pop(min(_seen_hosts, key=_seen_hosts.get), None)
    demo, conf = is_demo(request)
    if demo:
        return await _demo(request, call_next, conf)
    p = request.url.path
    open_paths = ("/api/version", "/api/login", "/api/health")
    # everything under /api/shared/ checks its own key (the sharing between apps) – the one path a login in front must let through
    if (p.startswith("/api/") or p.startswith("/img/") or p.startswith("/label/")) and p not in open_paths and not p.startswith("/api/shared/"):
        if not code_ok(request):
            return JSONResponse({"detail": "Adgangskode mangler eller er forkert"}, status_code=401)
    return await call_next(request)


@app.get("/api/demo")
def demo_settings():
    d = _demo_conf()
    seen = sorted(_seen_hosts, key=lambda k: -_seen_hosts[k])[:8]
    with tx() as c:
        pcat = _meta(c, "demo_partdb_cat") or ""
        pcat_name = _meta(c, "demo_partdb_cat_name") or ""
        try:   # the list above starts empty after every restart: a recorded demo visit also proves the demo address works
            lastv = c.execute("SELECT MAX(last) FROM demo_visits").fetchone()[0]
        except Exception:  # noqa: BLE001 – the table is made on the first visit
            lastv = None
    hosts = {k: _seen_hosts[k] for k in seen}
    if d["host"] and d["host"] not in hosts and lastv:
        hosts[d["host"]] = lastv
    return {**d, "url": f"https://{d['host']}/" if d["host"] else "", "from_env": bool(os.environ.get("DEMO_HOST")),
            "partdb_cat": pcat, "partdb_cat_name": pcat_name, "partdb_ready": bool(PARTDB_URL and PARTDB_TOKEN),
            "seen": [{"host": k, "ago": max(0, int(time.time() - v))} for k, v in sorted(hosts.items(), key=lambda kv: -kv[1])]}


_demo_pdb = {}   # the small Part-DB sample shown in the demo, kept 10 minutes so visitors never hammer Part-DB


@app.get("/api/demo/partdb")
def demo_partdb():
    """A small, read-only sample from ONE Part-DB category the owner chose: at most 5 filaments, name/brand/material
    and a public catalogue picture only – no ids, prices, stock, links or Part-DB pictures, and nothing can be imported."""
    with tx() as c:
        cat, last = _meta(c, "demo_partdb_cat") or "", _meta(c, "partdb_cat") or ""
        cname = (_meta(c, "demo_partdb_cat_name") or "").strip()   # the whole path, e.g. "3D Printing → Filament"
    if not cat or not PARTDB_URL or not PARTDB_TOKEN:
        return {"on": False, "items": []}
    hit = _demo_pdb.get(cat)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    failed = False
    try:
        r = partdb_preview(category=cat)
    except HTTPException:
        r, failed = {"items": []}, True
    finally:
        with tx() as c:                       # the owner's own import page keeps the category they last used
            _set_meta(c, "partdb_cat", last)
    items = [it for it in r.get("items", []) if it.get("filament_like")][:5]
    out = {"on": True, "category": cname, "items": [{"name": it.get("name") or "", "brand": it.get("brand") or "", "type": it.get("type") or "",
                                  "photo": ((it.get("catalog") or {}).get("photos") or [""])[0] if it.get("catalog") else "",
                                  "in_catalog": bool(it.get("catalog"))} for it in items]}
    if not failed:                            # a failed fetch is tried again next time, not kept for 10 minutes
        _demo_pdb[cat] = (time.time(), out)
    return out


@app.put("/api/demo")
def demo_save(body: dict = Body(...)):
    with tx() as c:
        if "on" in body:
            _set_meta(c, "demo_on", "1" if body["on"] else "0")
        if "host" in body:
            h = re.sub(r"^https?://", "", str(body.get("host") or "").strip().lower()).split("/")[0]
            if h and not re.fullmatch(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+", h):
                raise HTTPException(400, "Skriv en adresse som demo.ditdomæne.dk")
            _set_meta(c, "demo_host", h)
        if "max" in body:
            try:
                m = int(body.get("max"))
            except (TypeError, ValueError):
                raise HTTPException(400, "Skriv et tal mellem 1 og 100")
            if not 1 <= m <= 100:
                raise HTTPException(400, "Skriv et tal mellem 1 og 100")
            _set_meta(c, "demo_max", str(m))
        if "partdb_cat" in body:
            _set_meta(c, "demo_partdb_cat", str(body.get("partdb_cat") or "").strip()[:80])
            _set_meta(c, "demo_partdb_cat_name", str(body.get("partdb_cat_name") or "").strip()[:200])
            _demo_pdb.clear()
        if body.get("on") and not (os.environ.get("DEMO_HOST") or _meta(c, "demo_host")):
            raise HTTPException(400, "Skriv demo-adressen (fx demo.ditdomæne.dk), før demoen slås til")
    _demo_cache.clear()
    applog("demo", f"Demo {'slået til' if _demo_conf()['on'] else 'slået fra'} ({_demo_conf()['host'] or 'ingen adresse'})")
    return demo_settings()


@app.post("/api/login")
def login(body: dict = Body(...)):
    code = str(body.get("code", "")).strip()
    if ACCESS_CODE and code != ACCESS_CODE:
        raise HTTPException(401, "Forkert adgangskode")
    r = JSONResponse({"ok": True})
    r.set_cookie("ac", code, max_age=10 * 365 * 86400, httponly=True, samesite="lax")
    return r


@app.get("/api/health")
def health():
    return {"ok": True}


# ------------------------------------------------------------------ version / update check (as OnCue)
_latest = {"t": 0, "sha": "", "ok": 0, "pending": "", "pending_msg": "", "good": 0, "commits": []}


def _commits_feed():
    """Newest commits on main from GitHub's public Atom feed (no API rate limit): [(sha, first line of message)]."""
    import html as _h
    req = urllib.request.Request(f"https://github.com/{APP_REPO}/commits/main.atom?t={int(time.time())}", headers={"User-Agent": APP_NAME})
    xml = urllib.request.urlopen(req, timeout=8).read().decode("utf-8", "replace")
    out = []
    for e in re.findall(r"<entry>(.*?)</entry>", xml, re.S):
        sha = re.search(r"Commit/([0-9a-f]{40})", e)
        body = re.search(r"<content[^>]*>(.*?)</content>", e, re.S)
        msg = _h.unescape(_h.unescape(body.group(1))) if body else ""
        msg = re.sub(r"<[^>]+>", "", msg).strip().split("\n")[0]
        if sha:
            out.append((sha.group(1), msg))
    if not out:
        raise ValueError("tomt feed")
    return out


def _commits_api():
    req = urllib.request.Request(f"https://api.github.com/repos/{APP_REPO}/commits?sha=main&per_page=20",
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": APP_NAME,
                                          **({"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"} if os.environ.get("GITHUB_TOKEN") else {})})
    return [(c["sha"], c["commit"]["message"].split("\n")[0]) for c in json.loads(urllib.request.urlopen(req, timeout=6).read())]


# what a push changes decides if a new image comes: these paths are ignored by the build workflow (keep in step
# with paths-ignore in .github/workflows/docker.yml), so a commit touching only them is no new software
DOCS_ONLY = (re.compile(r"^docs/"), re.compile(r"\.md$"), re.compile(r"^docker-compose\.yml$"))
_docs_only = {}   # sha -> True/False, asked once per commit


def _is_docs_only(sha):
    """True if the commit changes only brochure/README-type files (no build follows). Unknown → False (assume code)."""
    if sha in _docs_only:
        return _docs_only[sha]
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{APP_REPO}/commits/{sha}",
                                     headers={"Accept": "application/vnd.github+json", "User-Agent": APP_NAME,
                                              **({"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"} if os.environ.get("GITHUB_TOKEN") else {})})
        files = [f["filename"] for f in json.loads(urllib.request.urlopen(req, timeout=6).read()).get("files", [])]
    except Exception as e:  # noqa: BLE001
        applog("update", f"Kunne ikke se filerne i {sha[:7]}: {e}", "warn")
        return False
    _docs_only[sha] = bool(files) and all(any(r.search(f) for r in DOCS_ONLY) for f in files)
    return _docs_only[sha]


def latest_built(fresh=False):
    """The newest built image (the bot's "Deploy image sha-…" commit) and the newest code change on main (maybe not built yet).
    Read from GitHub's public commit feed – it has no hourly limit – with the API as fallback. Cached 20 s;
    fresh=True (page (re)load) asks GitHub right away, at most every 5 s."""
    age = time.time() - _latest["t"]
    if age > (20 if _latest["ok"] else 10) or (fresh and age > 5):
        _latest["t"] = time.time()
        for get in (_commits_feed, _commits_api):
            try:
                commits = get()
            except Exception as e:  # noqa: BLE001
                applog("update", f"GitHub-tjek fejlede ({get.__name__}): {e}", "warn")
                continue
            built = next((m.group(1) for _, msg in commits for m in [re.search(r"^Deploy image sha-([0-9a-f]{7,40})", msg)] if m), None)
            # a code change is only "being built" if no Deploy commit has come after it (newest first). The weekly
            # catalogue build starts from a Deploy commit, so its image sha is not a code commit – that is not pending work
            # commits above the newest Deploy that only touch docs start no build – skip them (at most 5 looked up)
            code = None
            for sha, msg in commits[:5]:
                if not msg or msg.startswith("Deploy image"):
                    break
                if not _is_docs_only(sha):
                    code = (sha, msg)
                    break
            if built:
                _latest.update(sha=built, ok=1)
            _latest["pending"], _latest["pending_msg"] = code if code else ("", "")
            _latest["commits"] = [(sha, msg) for sha, msg in commits if not msg.startswith("Deploy image") and not _docs_only.get(sha)]
            _latest["good"] = time.time()
            break
        else:
            _latest["ok"] = 0
    return _latest["sha"]


def _changes_since(sha):
    """Code changes on GitHub newer than the running version (newest first)."""
    out = []
    for c, msg in _latest["commits"]:
        if c.startswith(sha[:7]):
            return out
        out.append({"sha": c[:7], "msg": msg})
    return []   # running version is older than the feed reaches – don't guess


# ------------------------------------------------------------------ the machine the app runs on (Raspberry Pi 5)
_started = time.time()


def _disk_kind(path):
    """Which kind of disk the data lives on, from the mount's device numbers (also seen inside a container):
    major 8 = SATA/USB disk (SSD), 259 = NVMe, 179 = SD card."""
    best = None
    try:
        with open("/proc/self/mountinfo") as fh:
            for line in fh:
                f = line.split()
                mp, dev = f[4], f[2]
                src = f[f.index("-") + 2] if "-" in f else ""
                if (path == mp or path.startswith(mp.rstrip("/") + "/")) and (best is None or len(mp) > len(best[0])):
                    best = (mp, dev, src)
    except (OSError, ValueError, IndexError):
        return {}
    if not best:
        return {}
    major = best[1].split(":")[0]
    src = best[2]
    kind = ("SD" if major == "179" or "mmcblk" in src else "NVMe" if major == "259" or "nvme" in src
            else "SSD/USB" if major == "8" or src.startswith("/dev/sd") else "")
    return {"disk_kind": kind, "disk_dev": src if src.startswith("/dev/") else ""}


def _read(path):
    try:
        with open(path) as fh:
            return fh.read().strip().strip("\x00")
    except OSError:
        return None


def system_status():
    """Health of the host as seen from the container: model, CPU temperature, fan, load, memory, disk, uptime,
    and the Pi's under-voltage alarm. /proc and /sys show the host's values, so no extra rights are needed."""
    import glob, shutil
    model = _read("/sys/firmware/devicetree/base/model") or _read("/proc/device-tree/model") or ""
    if not model:   # inside a container the device tree is often hidden; the Pi kernel also names the board here
        m = re.search(r"^Model\s*:\s*(.+)$", _read("/proc/cpuinfo") or "", re.M)
        model = m.group(1).strip() if m else ""
    out = {"model": model}
    temps = []
    for z in glob.glob("/sys/class/thermal/thermal_zone*"):
        t, kind = _read(z + "/temp"), (_read(z + "/type") or "")
        if t and t.lstrip("-").isdigit():
            temps.append((0 if "cpu" in kind.lower() else 1, int(t) / 1000))
    out["temp_c"] = round(sorted(temps)[0][1], 1) if temps else None
    for h in glob.glob("/sys/class/hwmon/hwmon*"):
        name = _read(h + "/name") or ""
        if _read(h + "/fan1_input") and out.get("fan_rpm") is None:
            try:
                out["fan_rpm"] = int(_read(h + "/fan1_input"))
            except ValueError:
                pass
        if name == "rpi_volt":
            out["undervoltage"] = _read(h + "/in0_lcrit_alarm") == "1"
    try:
        l1, l5, l15 = os.getloadavg()
        n = os.cpu_count() or 1
        out.update(load=[round(l1, 2), round(l5, 2), round(l15, 2)], cpus=n, cpu_pct=min(100, round(l1 / n * 100)))
    except OSError:
        pass
    mem = {}
    for line in (_read("/proc/meminfo") or "").splitlines():
        k, _, v = line.partition(":")
        if v.strip().split()[:1] and v.strip().split()[0].isdigit():
            mem[k] = int(v.split()[0]) * 1024
    if mem.get("MemTotal"):
        out["mem_total"], out["mem_used"] = mem["MemTotal"], mem["MemTotal"] - mem.get("MemAvailable", mem.get("MemFree", 0))
    try:
        du = shutil.disk_usage(DATA)
        out["disk_total"], out["disk_used"] = du.total, du.used
    except OSError:
        pass
    out.update(_disk_kind(DATA))
    up = _read("/proc/uptime")
    out["uptime_s"] = int(float(up.split()[0])) if up else None
    out["app_uptime_s"] = int(time.time() - _started)
    warn = []
    if out["temp_c"] is not None and out["temp_c"] >= 80:
        warn.append("CPU'en er meget varm – den skruer ned for farten")
    elif out["temp_c"] is not None and out["temp_c"] >= 70:
        warn.append("CPU'en er varm")
    if out.get("undervoltage"):
        warn.append("For lav spænding – tjek strømforsyningen / PoE")
    if out.get("disk_total") and out["disk_used"] / out["disk_total"] > 0.9:
        warn.append("Disken er næsten fuld")
    if out.get("mem_total") and out["mem_used"] / out["mem_total"] > 0.9:
        warn.append("Hukommelsen er næsten brugt op")
    out["warnings"] = warn
    return out


@app.get("/api/next-code")
def next_code():
    with tx() as c:
        return {"code": spool_code(next_spool_id(c))}


@app.get("/api/printers/{pid}/mounted")
def mounted_get(pid: int):
    with tx() as c:
        return [dict(tool=r["tool"], since=r["since"], spool=spool_out(c, one(c, "SELECT * FROM spools WHERE id=?", r["spool_id"])))
                for r in c.execute("SELECT * FROM mounted WHERE printer_id=? ORDER BY tool", (pid,)) if one(c, "SELECT id FROM spools WHERE id=?", r["spool_id"])]


@app.put("/api/printers/{pid}/mounted")
def mounted_set(pid: int, body: dict = Body(...)):
    """{"tool": 1, "spool_id": 7} puts a spool in the printer (tool 1–8); spool_id null takes it out."""
    tool = int(body.get("tool") or 1)
    with tx() as c:
        if not one(c, "SELECT id FROM printers WHERE id=?", pid):
            raise HTTPException(404, "Printeren findes ikke")
        c.execute("DELETE FROM mounted WHERE printer_id=? AND tool=?", (pid, tool))
        sid = body.get("spool_id")
        if sid:
            sid = int(sid)
            c.execute("DELETE FROM mounted WHERE spool_id=?", (sid,))        # a spool can only sit one place
            c.execute("INSERT INTO mounted(printer_id,tool,spool_id,since) VALUES(?,?,?,?)", (pid, tool, sid, now()))
            pn = one(c, "SELECT name FROM printers WHERE id=?", pid)["name"]
            _log(c, sid, "move", None, None, f"Sat i {pn}" + (f", værktøj {tool}" if tool > 1 else ""))
    return mounted_get(pid)


@app.post("/api/filaments/{fid}/prusa-price")
def filament_prusa_price(fid: int):
    """What Prusa's own shop asks for this filament: the price on its product page (the page's product:price tags,
    as Prusa shows it to this server's country), for the user to look at and transfer. Nothing is saved here."""
    with tx() as c:
        f = one(c, "SELECT * FROM filaments WHERE id=?", fid)
        if not f:
            raise HTTPException(404, "Filament findes ikke")
        urls = [r[0] for r in c.execute("SELECT url FROM links WHERE filament_id=? AND url LIKE '%prusa3d.com/%product/%' ORDER BY kind='buy' DESC, id", (fid,)).fetchall()]
    if not urls:
        raise HTTPException(404, "~Filamentet har intet link til Prusas produktside – tilføj det under Links (Hent oplysninger finder det)")
    url = re.sub(r"[?#].*$", "", urls[0])
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux aarch64) KOCH Spool", "Accept-Language": "da,en;q=0.8"})
        with urllib.request.urlopen(req, timeout=20) as r:
            html = r.read(3_000_000).decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, "~Prusas side svarede ikke")
    meta = lambda prop: (re.search(r'<meta[^>]+property="' + re.escape(prop) + r'"[^>]+content="([^"]*)"', html) or [None, None])[1]
    price, cur = meta("product:price:amount"), meta("product:price:currency")
    try:
        price = round(float(price), 2)
    except (TypeError, ValueError):
        raise HTTPException(404, "~Prusas side viser ingen pris lige nu (måske udsolgt eller flyttet)")
    title = html_lib.unescape(meta("og:title") or f.get("name") or "")
    return {"url": url, "price": price, "currency": (cur or "EUR").upper(), "title": re.sub(r"\s*\|\s*Prusa.*$", "", title)}


# ------------------------------------------------------------------ Prusa Connect (read only): what the printer's own NFC reader saw
CONNECT = "https://connect.prusa3d.com"


# Prusa has no official way for an app to read Prusa Connect, so this signs in the same way Prusa Connect's own web page
# does (OAuth with PKCE, the flow the open-source prusa-connect SDK uses). The user signs in on Prusa's real page and pastes
# the address they land on back into the app – the app never sees the password. Only the tokens are kept, on the server.
PRUSA_AUTH = "https://account.prusa3d.com/o/authorize/"
PRUSA_TOKEN = "https://account.prusa3d.com/o/token/"
PRUSA_CLIENT = "MRHTlZhZqkNrrQ6FUPtjyusAz8nc59ErHXP8XkS4"
PRUSA_REDIRECT = "https://connect.prusa3d.com/login/auth-callback"


def _oauth_post(data):
    """POST to Prusa's token endpoint. Returns (status, json or None)."""
    req = urllib.request.Request(PRUSA_TOKEN, data=urllib.parse.urlencode(data).encode(),
                                 headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json", "User-Agent": "KOCH Spool"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"null")
        except Exception:  # noqa: BLE001
            return e.code, None
    except Exception:  # noqa: BLE001
        return 0, None


def _jwt_exp(tok):
    try:
        part = tok.split(".")[1]
        return float(json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))).get("exp") or 0)
    except Exception:  # noqa: BLE001
        return 0.0


def _oauth_save(js):
    with tx() as c:
        old = json.loads(_meta(c, "connect_oauth") or "{}")
        old.update({k: js[k] for k in ("access_token", "refresh_token") if js.get(k)})
        old["exp"] = _jwt_exp(old.get("access_token", "")) or time.time() + float(js.get("expires_in") or 3000)
        old["rexp"] = _jwt_exp(old.get("refresh_token", "")) or old.get("rexp") or time.time() + 30 * 86400
        _set_meta(c, "connect_oauth", json.dumps(old))
    return old


def _connect_token():
    """A valid Prusa Connect access token – renewed with the refresh token when it is about to run out."""
    with tx() as c:
        o = json.loads(_meta(c, "connect_oauth") or "{}")
    if not o.get("access_token"):
        return os.environ.get("PRUSA_CONNECT_TOKEN", "")
    if o.get("exp", 0) - time.time() > 120:
        return o["access_token"]
    st, js = _oauth_post({"grant_type": "refresh_token", "client_id": PRUSA_CLIENT, "refresh_token": o.get("refresh_token", "")})
    if st == 200 and js and js.get("access_token"):
        return _oauth_save(js)["access_token"]
    applog("printer", f"Prusa Connect: login kunne ikke fornyes ({st}) – log ind igen under Indstillinger", "warn")
    raise HTTPException(401, "~Prusa-login er udløbet – log ind igen under Indstillinger → Printere og enheder")


def _connect_raw(path, token, timeout=10):
    req = urllib.request.Request(CONNECT + path, headers={"Authorization": f"Bearer {token}", "Accept": "application/json", "User-Agent": "KOCH Spool"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read(4_000_000) or b"null")
    except urllib.error.HTTPError as e:
        return e.code, None
    except Exception:  # noqa: BLE001
        return 0, None


def _connect_get(path, token=None, timeout=15):
    token = token or _connect_token()
    if not token:
        raise HTTPException(400, "~Prusa Connect er ikke sat op – log ind hos Prusa under Indstillinger → Printere og enheder")
    return _connect_raw(path, token, timeout)


def _connect_items(js):
    items = js.get("printers") if isinstance(js, dict) else js
    return items if isinstance(items, list) else None


def _connect_printers(token=None):
    st, js = _connect_get("/app/printers", token)
    items = _connect_items(js) if st == 200 else None
    if items is not None:
        return "/app/printers", items
    if st in (401, 403):
        raise HTTPException(401, "~Prusa Connect afviste login – log ind igen under Indstillinger → Printere og enheder")
    raise HTTPException(502, "~Prusa Connect svarede ikke på printerlisten")


def _pc_out(p):
    return {"uuid": str(p.get("uuid") or p.get("id") or ""), "name": str(p.get("name") or p.get("printer_name") or "?"), "sn": str(p.get("sn") or p.get("serial") or "")}


_connect_sn: dict = {}
_connect_fw: dict = {}   # Connect printer uuid → (time, Connect's "support": newest stable / pre-release firmware for that printer)   # Connect printer uuid → serial number (from its detail; the list doesn't carry it)


def _connect_mine(items):
    """Only the Connect printers that are also printers here (same serial number as PrusaLink reported) – the printers
    in the house. Others on the account (e.g. a workplace's) are left out. Returns (mine, others_count)."""
    with tx() as c:
        sns = set()
        for r in c.execute("SELECT link_info FROM printers"):
            try:
                sn = (json.loads(r["link_info"] or "{}").get("summary") or {}).get("serial")
            except Exception:  # noqa: BLE001
                sn = None
            if sn:
                sns.add(str(sn))
    for p in items:                 # the printer list has no serial number – it is in each printer's detail (cached)
        if not p.get("sn") and (p.get("uuid") or "") and sns:
            u = str(p["uuid"])
            if u not in _connect_sn:
                st, det = _connect_get(f"/app/printers/{u}")
                _connect_sn[u] = str((det or {}).get("sn") or "") if st == 200 and isinstance(det, dict) else None
                if st == 200 and isinstance(det, dict):
                    _connect_fw[u] = (time.time(), det.get("support") or {})
            if _connect_sn.get(u):
                p["sn"] = _connect_sn[u]
    mine = [p for p in items if str(p.get("sn") or "") in sns]
    return mine, len(items) - len(mine)


def _connect_answer(items, when):
    mine, others = _connect_mine(items)
    return {"set": True, "ok": True, "tested": when, "printers": [_pc_out(p)["name"] for p in mine], "others": others}


@app.get("/api/connect")
def connect_get():
    with tx() as c:
        o = json.loads(_meta(c, "connect_oauth") or "{}")
        return {"set": bool(o.get("refresh_token") or os.environ.get("PRUSA_CONNECT_TOKEN")), "renew_by": time.strftime("%Y-%m-%d", time.localtime(o["rexp"])) if o.get("rexp") else "",
                "tested": _meta(c, "connect_tested") or ""}


@app.post("/api/connect/login")
def connect_login_start():
    """Start signing in: a fresh PKCE pair; the browser opens Prusa's own login page with the challenge."""
    verifier = base64.urlsafe_b64encode(os.urandom(48)).rstrip(b"=").decode()
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    with tx() as c:
        _set_meta(c, "connect_pkce", json.dumps({"v": verifier, "t": time.time()}))
    q = urllib.parse.urlencode({"response_type": "code", "client_id": PRUSA_CLIENT, "redirect_uri": PRUSA_REDIRECT, "code_challenge_method": "S256", "code_challenge": challenge})
    return {"url": f"{PRUSA_AUTH}?{q}"}


@app.post("/api/connect/finish")
def connect_login_finish(body: dict = Body(...)):
    """Finish signing in with the address (or just the code) the browser landed on after Prusa's login page."""
    raw = str(body.get("url") or "").strip()
    code = (urllib.parse.parse_qs(urllib.parse.urlparse(raw).query).get("code") or [""])[0] if "code=" in raw else raw
    if not re.fullmatch(r"[A-Za-z0-9._~-]{6,200}", code or ""):
        raise HTTPException(400, "~Adressen indeholder ingen kode – kopiér hele adressen fra adresselinjen lige efter login")
    with tx() as c:
        pk = json.loads(_meta(c, "connect_pkce") or "{}")
    if not pk.get("v") or time.time() - pk.get("t", 0) > 900:
        raise HTTPException(400, "~Login er for gammelt – tryk Log ind hos Prusa igen")
    st, js = _oauth_post({"grant_type": "authorization_code", "client_id": PRUSA_CLIENT, "code": code, "code_verifier": pk["v"], "redirect_uri": PRUSA_REDIRECT})
    if st != 200 or not js or not js.get("access_token"):
        err = (js or {}).get("error") if isinstance(js, dict) else ""
        applog("printer", f"Prusa Connect: login fejlede ({st} {err or ''})".strip(), "warn")
        raise HTTPException(400, "~Prusa godtog ikke koden ({}) – tryk Log ind hos Prusa igen og kopiér adressen med det samme".replace("{}", f"{st} {err or ''}".strip()))
    _oauth_save(js)
    with tx() as c:
        _set_meta(c, "connect_pkce", "")
    _, items = _connect_printers()
    when = time.strftime("%H:%M")
    with tx() as c:
        _set_meta(c, "connect_tested", when)
    applog("printer", f"Prusa Connect: logget ind – {len(items)} printer(e)")
    return _connect_answer(items, when)


_signin: dict = {}   # one sign-in in progress (cookies and the 2FA page), kept in memory for a few minutes – never the password


class _StopAtCallback(urllib.request.HTTPRedirectHandler):
    """Follow Prusa's redirects, but stop at Connect's auth-callback: the code in it is ours to exchange."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if "/login/auth-callback" in newurl:
            raise _Callback(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _Callback(Exception):
    def __init__(self, url):
        self.url = url


def _signin_open(opener, url, data=None, referer=None):
    hdr = {"User-Agent": "Mozilla/5.0 (KOCH Spool)", "Accept": "text/html,application/xhtml+xml"}
    if referer:
        hdr.update(Referer=referer, Origin="https://account.prusa3d.com")
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data is not None else None, headers=hdr)
    try:
        with opener.open(req, timeout=20) as r:
            return r.geturl(), r.read(2_000_000).decode("utf-8", "replace"), None
    except _Callback as cb:
        return cb.url, "", cb.url


def _form_field(html, name):
    m = re.search(r'name="%s" value="([^"]*)"' % re.escape(name), html)
    return html_lib.unescape(urllib.parse.unquote(m.group(1))) if m else ""


def _signin_done(cb_url, verifier):
    code = (urllib.parse.parse_qs(urllib.parse.urlparse(cb_url).query).get("code") or [""])[0]
    if not code:
        raise HTTPException(400, "~Prusa sendte ingen kode tilbage – prøv igen")
    st, js = _oauth_post({"grant_type": "authorization_code", "client_id": PRUSA_CLIENT, "code": code, "code_verifier": verifier, "redirect_uri": PRUSA_REDIRECT})
    if st != 200 or not js or not js.get("access_token"):
        applog("printer", f"Prusa Connect: login fejlede ved kode-byttet ({st})", "warn")
        raise HTTPException(400, "~Prusa godtog ikke login – prøv igen")
    _oauth_save(js)
    _signin.clear()
    _, items = _connect_printers()
    when = time.strftime("%H:%M")
    with tx() as c:
        _set_meta(c, "connect_tested", when)
    applog("printer", f"Prusa Connect: logget ind – {len(items)} printer(e)")
    return _connect_answer(items, when)


@app.post("/api/connect/signin")
def connect_signin(body: dict = Body(...)):
    """Sign in to the Prusa account from the server, the way Prusa Connect's own web page does (OAuth with PKCE).
    Step 1: email + password. If Prusa asks for the 6-digit code, the answer says so, and step 2 sends {otp}.
    The password is passed on to account.prusa3d.com and never stored or logged."""
    otp = re.sub(r"\s+", "", str(body.get("otp") or ""))
    if otp and _signin.get("html") and time.time() - _signin.get("t", 0) < 300:
        html, url = _signin["html"], _signin["url"]
        fm = re.search(r'name="([^"]+)"[^>]*autocomplete="one-time-code"', html)
        url2, html2, cb = _signin_open(_signin["opener"], url, {"csrfmiddlewaretoken": _form_field(html, "csrfmiddlewaretoken"), "next": _form_field(html, "next"),
                                                                 (fm.group(1) if fm else "otp_token"): otp}, referer=url)
        if cb:
            return _signin_done(cb, _signin["verifier"])
        _signin.update(url=url2, html=html2, t=time.time())
        raise HTTPException(400, "~Koden blev ikke godtaget – skriv den nye kode fra din authenticator")
    email, pw = str(body.get("email") or "").strip(), str(body.get("password") or "")
    if not email or not pw:
        raise HTTPException(400, "~Skriv e-mail og adgangskode til din Prusa-konto")
    verifier = base64.urlsafe_b64encode(os.urandom(48)).rstrip(b"=").decode()
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    import http.cookiejar
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()), _StopAtCallback())
    q = urllib.parse.urlencode({"response_type": "code", "client_id": PRUSA_CLIENT, "redirect_uri": PRUSA_REDIRECT, "code_challenge_method": "S256", "code_challenge": challenge})
    try:
        url, html, cb = _signin_open(opener, f"{PRUSA_AUTH}?{q}")
        if cb:
            return _signin_done(cb, verifier)
        csrf = _form_field(html, "csrfmiddlewaretoken")
        if not csrf:
            applog("printer", f"Prusa Connect: Prusas loginside så anderledes ud end ventet ({url[:80]})", "warn")
            raise HTTPException(502, "~Prusas loginside så anderledes ud end ventet – login virker måske ikke længere")
        url2, html2, cb = _signin_open(opener, url, {"csrfmiddlewaretoken": csrf, "next": _form_field(html, "next"), "email": email, "password": pw}, referer=url)
    except urllib.error.URLError as e:
        raise HTTPException(502, "~Kunne ikke nå Prusas loginside") from e
    finally:
        pw = ""
    if cb:
        return _signin_done(cb, verifier)
    if "/login/totp" in url2 or 'autocomplete="one-time-code"' in html2:
        _signin.clear(); _signin.update(opener=opener, url=url2, html=html2, verifier=verifier, t=time.time())
        return {"ok": False, "need_otp": True}
    if 'invalid-feedback' in html2 or "/login" in url2:
        applog("printer", "Prusa Connect: Prusa afviste e-mail eller adgangskode", "warn")
        raise HTTPException(400, "~Prusa afviste e-mail eller adgangskode")
    applog("printer", f"Prusa Connect: login endte et uventet sted ({url2[:80]})", "warn")
    raise HTTPException(502, "~Login endte et uventet sted – login virker måske ikke længere")


@app.put("/api/connect")
def connect_put(body: dict = Body(...)):
    """Sign out of Prusa Connect (forget the tokens)."""
    if body.get("clear"):
        with tx() as c:
            for k in ("connect_oauth", "connect_pkce", "connect_tested", "connect_token", "connect_path", "connect_how"):
                _set_meta(c, k, "")
        applog("printer", "Prusa Connect: logget ud")
        return {"set": False, "ok": True}
    raise HTTPException(400, "~Log ind hos Prusa i stedet for at indsætte en nøgle")


@app.post("/api/connect/test")
def connect_test():
    path, items = _connect_printers()
    when = time.strftime("%H:%M")
    with tx() as c:
        _set_meta(c, "connect_tested", when)
    return _connect_answer(items, when)


@app.get("/api/connect/printers")
def connect_printer_list():
    """The printers in Prusa Connect (uuid, name, serial number) – for choosing which one a printer here is."""
    if not connect_get()["set"]:
        return {"set": False, "items": []}
    try:
        _, items = _connect_printers()
    except HTTPException as e:
        return {"set": True, "items": [], "error": e.detail}
    out = []
    for p in _connect_mine(items)[0]:
        o, u = _pc_out(p), str(p.get("uuid") or "")
        t, sup = _connect_fw.get(u, (0, {}))
        if time.time() - t > 3600:           # Connect knows the newest firmware for each printer – refreshed hourly
            st, det = _connect_get(f"/app/printers/{u}")
            sup = (det or {}).get("support") or {} if st == 200 and isinstance(det, dict) else sup
            _connect_fw[u] = (time.time(), sup)
        o["fw"] = {k: sup.get(k) for k in ("latest", "stable", "prerelease", "current", "release_url") if sup.get(k)}
        out.append(o)
    return {"set": True, "items": out}


# ------------------------------------------------------------------ what is loaded in each printer (Prusa Connect)
# Prusa Connect's list for PrusaSlicer (/slicer/v2/printers) carries, per tool, the "material package instance" the
# printer reports – from the spool's NFC tag (name, colour, GTIN, weights and the tag's own id) or chosen on the
# printer. It is not a documented API, so everything here fails soft: no answer = no "in the printer" section.
_slicer_cache = {"t": 0.0, "js": None}


def _connect_slicer():
    if time.time() - _slicer_cache["t"] < 60 and _slicer_cache["js"] is not None:
        return _slicer_cache["js"]
    st, js = _connect_get("/slicer/v2/printers")
    js = js if st == 200 and isinstance(js, dict) else {}
    _slicer_cache.update(t=time.time(), js=js)
    return js


def _tool_assign(c, pid):
    """The spools mounted in a printer here (the same "mounted" the print deduction uses): Connect's tool 0 = tool 1."""
    return {str(r["tool"] - 1): r["spool_id"] for r in c.execute("SELECT tool, spool_id FROM mounted WHERE printer_id=?", (pid,))}


def _mount(c, pid, tool1, sid, note):
    c.execute("DELETE FROM mounted WHERE printer_id=? AND tool=?", (pid, tool1))
    c.execute("DELETE FROM mounted WHERE spool_id=?", (sid,))        # a spool can only sit one place
    c.execute("INSERT INTO mounted(printer_id,tool,spool_id,since) VALUES(?,?,?,?)", (pid, tool1, sid, now()))
    pn = one(c, "SELECT name FROM printers WHERE id=?", pid)["name"]
    _log(c, sid, "move", None, None, f"Sat i {pn}" + (f", værktøj {tool1}" if tool1 > 1 else "") + note)


def _loaded_tool(c, pid, idx, mpi, assigned):
    """One tool: what the printer says is in it, and which of our spools it is (confirmed) or could be (candidates)."""
    pkg = (mpi or {}).get("package") or {}
    mat = pkg.get("material") or {}
    nfc = bool((mpi or {}).get("is_from_nfc"))
    full = mpi.get("actual_netto_full_weight") or pkg.get("nominal_netto_full_weight")
    used = ((mpi.get("dynamic_data") or {}).get("consumed_weight")) or 0
    inst = str(mpi.get("uuid") or "") if nfc else ""
    gtin = str(pkg.get("gtin") or "") if nfc else ""
    out = {"tool": idx, "nfc": nfc, "name": mat.get("name") or mat.get("abbreviation") or mat.get("type") or "",
           "type": mat.get("type") or mat.get("abbreviation") or "", "brand": (mat.get("brand") or {}).get("name") or "",
           "color": (mat.get("primary_color") or {}).get("color_rgba") or "", "gtin": gtin,
           "grams": round(full - used) if isinstance(full, (int, float)) else None, "instance": inst, "confirmed": None, "candidates": []}
    def sp(r):
        return {"id": r["id"], "code": spool_code(r["id"]), "remaining_g": r["remaining_g"], "name": f"{r['brand']} {r['name']}".strip()}
    q = "SELECT s.id, s.remaining_g, s.connect_instance, f.brand, f.name, f.type FROM spools s JOIN filaments f ON f.id=s.filament_id WHERE s.status='active'"
    if inst:
        r = c.execute(q + " AND s.connect_instance=?", (inst,)).fetchone()
        if r:
            out["confirmed"] = sp(r)
            if assigned.get(str(idx)) != r["id"]:     # the printer read this spool's own tag: it is in that tool – no button needed
                _mount(c, pid, idx + 1, r["id"], " (læst fra NFC-tagget)")
            return out
    if nfc:
        # the same filament: by the tag's EAN, else by brand and name (one filament here can hold 1 kg and 2 kg spools,
        # and its EAN may be the other size's) – and never a spool with more left than the tag's whole spool holds
        cands = c.execute(q + " AND f.gtin=? ORDER BY s.id", (gtin,)).fetchall() if gtin else []
        if not cands and out["name"]:
            cands = c.execute(q + " AND lower(trim(f.name))=lower(trim(?)) AND (?='' OR lower(trim(f.brand))=lower(trim(?))) ORDER BY s.id",
                              (out["name"], out["brand"], out["brand"])).fetchall()
        cap = (full + 30) if isinstance(full, (int, float)) else None
        out["candidates"] = [sp(r) for r in cands if not r["connect_instance"]          # a spool already tied to another tag is not this one
                             and (cap is None or r["remaining_g"] is None or r["remaining_g"] <= cap)]
        m = assigned.get(str(idx))
        hit = next((x for x in out["candidates"] if x["id"] == m), None)
        if hit and inst:                # the spool mounted here by hand is one that fits the tag: that is the user's choice – tie the tag to it
            c.execute("UPDATE spools SET connect_instance=? WHERE id=?", (inst, m))
            out["confirmed"], out["candidates"] = hit, []
            return out
    out["mounted_id"] = assigned.get(str(idx))      # what is mounted here now (may not be what the tag says)
    a = assigned.get(str(idx))
    if a and not inst:                  # mounted by hand in a tool without NFC: it stays until changed
        r = c.execute(q + " AND s.id=?", (a,)).fetchone()
        if r:
            out["confirmed"] = sp(r)
    return out


@app.get("/api/printers/loaded")
def printers_loaded():
    """Per printer here: each tool's filament as Prusa Connect reports it, tied to our spools. Read only."""
    if not connect_get()["set"]:
        return {"set": False, "items": []}
    try:
        _, items = _connect_printers()
        mine, _ = _connect_mine(items)
        sl = _connect_slicer()
    except HTTPException as e:
        return {"set": True, "items": [], "error": e.detail}
    by_uuid = {str(x.get("uuid")): x for x in (sl.get("printers") or []) if isinstance(x, dict)}
    out = []
    with tx() as c:
        ours = {}
        for r in c.execute("SELECT id, link_info FROM printers"):
            try:
                sn = (json.loads(r["link_info"] or "{}").get("summary") or {}).get("serial")
            except Exception:  # noqa: BLE001
                sn = None
            if sn:
                ours[str(sn)] = r["id"]
        for p in mine:
            pid, sl_p = ours.get(str(p.get("sn") or "")), by_uuid.get(str(p.get("uuid") or ""))
            if not pid or not sl_p:
                continue
            assigned = _tool_assign(c, pid)
            tools, empty = [], []
            for k, t in sorted((sl_p.get("tools") or {}).items(), key=lambda kv: int(kv[0]) if str(kv[0]).isdigit() else 99):
                mpi = (t or {}).get("material_package_instance")
                if mpi:
                    tools.append(_loaded_tool(c, pid, int(k), mpi, assigned))
                else:
                    empty.append(int(k))
            out.append({"printer_id": pid, "tools": tools, "empty": empty})
    return {"set": True, "items": out}


@app.post("/api/printers/{pid}/tool")
def printer_tool_set(pid: int, body: dict = Body(...)):
    """{"tool": 0, "spool_id": 34, "instance": "<the NFC tag's id, if the printer read one>"} – this spool is in that tool.
    With an NFC tag the tag's id is kept on the spool, so next time the app knows it by itself. spool_id null clears."""
    tool, sid, inst = int(body.get("tool", 0)), body.get("spool_id"), str(body.get("instance") or "")[:64]
    if not re.fullmatch(r"[0-9a-fA-F-]{0,64}", inst):
        raise HTTPException(400, "instance")
    with tx() as c:
        if not c.execute("SELECT 1 FROM printers WHERE id=?", (pid,)).fetchone():
            raise HTTPException(404)
        if inst:
            c.execute("UPDATE spools SET connect_instance='' WHERE connect_instance=?", (inst,))
        if sid:
            sid = int(sid)
            if not c.execute("SELECT 1 FROM spools WHERE id=?", (sid,)).fetchone():
                raise HTTPException(404, "~Rullen findes ikke")
            if inst:
                c.execute("UPDATE spools SET connect_instance=? WHERE id=?", (inst, sid))
            _mount(c, pid, tool + 1, sid, "")
        else:
            c.execute("DELETE FROM mounted WHERE printer_id=? AND tool=?", (pid, tool + 1))
    _slicer_cache["t"] = 0
    return printers_loaded()


@app.get("/api/diag/connect/get")
def diag_connect_get(path: str):
    """Read-only look at one Prusa Connect path (GET only, under /app/), with every key/token/secret/password field
    removed – to find where Connect keeps what the printer's NFC reader saw."""
    if not re.fullmatch(r"/(app|slicer)/[A-Za-z0-9/_.?=&-]{1,200}", path or ""):     # /slicer/v2/printers: PrusaSlicer's list, with each tool's NFC material
        raise HTTPException(400, "path")
    st, js = _connect_get(path)
    def clean(o):
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items() if not re.search(r"(?i)key|token|secret|pass|otp", k)}
        if isinstance(o, list):
            return [clean(v) for v in o[:20]]
        return o
    return {"status": st, "body": clean(js)}


@app.get("/api/diag/link/probe")
def diag_link_probe(id: int):
    """Read-only: what the printer itself (PrusaLink on the local network) answers on its known GET paths – to find
    whether firmware 8 shows what the NFC reader read from the spool (name, colour, weight). No key is returned."""
    with tx() as c:
        r = c.execute("SELECT * FROM printers WHERE id=?", (id,)).fetchone()
    if not r or not r["link_url"]:
        raise HTTPException(404, "~Printeren har ingen PrusaLink-adresse")
    p = dict(r)
    def clean(o):
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items() if not re.search(r"(?i)key|token|secret|pass|otp", k)}
        if isinstance(o, list):
            return [clean(v) for v in o[:20]]
        return o
    out = []
    for path in ("/api/v1/status", "/api/v1/info", "/api/v1/job", "/api/version", "/api/printer", "/api/v1/tools",
                 "/api/v1/filament", "/api/v1/filaments", "/api/v1/printer", "/api/v1/nfc", "/api/v1/spools", "/api/v1/materials"):
        try:
            js = _link_get(p, path)
            out.append({"path": path, "status": 200, "body": clean(js)})
        except urllib.error.HTTPError as e:
            out.append({"path": path, "status": e.code})
        except Exception as e:  # noqa: BLE001
            out.append({"path": path, "status": None, "error": type(e).__name__})
    return {"printer": p["name"], "paths": out}


@app.get("/api/diag/connect/probe")
def diag_connect_probe(uuid: str):
    """Read-only: which Prusa Connect paths answer for one printer, and the top keys of each answer – to find where
    Connect keeps what the printer's NFC reader saw. Only GET, only paths under this printer."""
    if not re.fullmatch(r"[0-9a-f-]{36}", uuid):
        raise HTTPException(400, "uuid")
    st, det = _connect_get(f"/app/printers/{uuid}")
    out = {"detail_keys": sorted(det.keys()) if isinstance(det, dict) else [], "team": (det or {}).get("team_id") if isinstance(det, dict) else None,
           "org": (det or {}).get("organization_id") if isinstance(det, dict) else None, "paths": []}
    for sub in ("materials", "slots", "tools", "filaments", "filament", "spools", "telemetry", "state", "status", "snapshot", "info"):
        st, js = _connect_get(f"/app/printers/{uuid}/{sub}")
        keys = sorted(js.keys())[:40] if isinstance(js, dict) else (f"list[{len(js)}]" if isinstance(js, list) else None)
        sample = json.dumps(js)[:1500] if st == 200 and re.search(r"(?i)material|color|uuid|weight", json.dumps(js or "")) else ""
        out["paths"].append({"sub": sub, "status": st, "keys": keys, "sample": sample})
    return out


@app.get("/api/diag/connect")
def diag_connect():
    """What Prusa Connect tells about each printer – the keys that are about filament, material, tools or spools,
    with their values (read only, no secrets) – to build the printer card on facts."""
    path, items = _connect_printers()
    out = []
    def walk(o, pre=""):
        if isinstance(o, dict):
            for k, v in o.items():
                yield from walk(v, f"{pre}.{k}" if pre else str(k))
        elif isinstance(o, list):
            for i, v in enumerate(o[:10]):
                yield from walk(v, f"{pre}[{i}]")
        else:
            yield pre, o
    for p in items[:6]:
        uid = p.get("uuid") or p.get("id")
        st, det = _connect_get(f"{path}/{uid}") if uid else (0, None)
        src = det if isinstance(det, dict) else p
        keep = [(k, v) for k, v in walk(src) if re.search(r"(?i)filament|material|slot|tool|spool|uuid|weight|nfc|tag|color", k) and not re.search(r"(?i)token|key|secret|pass", k)]
        out.append({"name": p.get("name"), "detail_status": st, "fields": keep[:150]})
    return {"path": path, "printers": out}


@app.get("/api/diag/prusa-price")
def diag_prusa_price(url: str):
    """Look at a prusa3d.com product page as THIS server gets it: where the price sits in the page (for building
    "Get price from Prusa"). Only prusa3d.com; read-only; not in the demo."""
    if not re.match(r"^https://(www\.)?prusa3d\.com/", url or ""):
        raise HTTPException(400, "Kun prusa3d.com")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux aarch64) KOCH Spool", "Accept-Language": "da,en;q=0.8"})
    with urllib.request.urlopen(req, timeout=20) as r:
        html = r.read(3_000_000).decode("utf-8", "replace")
        cookies = [h.split("=", 1)[0] for k, h in r.headers.items() if k.lower() == "set-cookie"]
    hits = []
    for m in re.finditer(r"price|currency|vat", html, re.I):
        a = max(0, m.start() - 90)
        hits.append(html[a:m.end() + 90].replace("\n", " "))
        if len(hits) >= 40:
            break
    return {"bytes": len(html), "cookies": cookies,
            "scripts": re.findall(r'<script[^>]*(?:id|type)="([^"]+)"', html)[:30],
            "api": sorted(set(re.findall(r'https?://[\w.-]+/(?:api|graphql)[\w/.-]*', html)))[:20], "hits": hits}


@app.get("/api/system")
def system_api():
    return system_status()


# ------------------------------------------------------------------ install a new version at once via Portainer
# Portainer polls GitHub every 5 minutes. With its address and an access token the app asks Portainer to pull
# and redeploy the stack right away when a new image is ready (also on F5). Polling stays on as the fallback.
# The token is a secret: kept in meta (or env PORTAINER_TOKEN), never sent to the browser, never in a backup.
_pt = {"sha": "", "t": 0, "msg": "", "ok": None}


def _pt_conf():
    with tx() as c:
        return {"url": (os.environ.get("PORTAINER_URL") or _meta(c, "portainer_url") or "").rstrip("/"),
                "token": os.environ.get("PORTAINER_TOKEN") or _meta(c, "portainer_token") or "",
                "stack": _meta(c, "portainer_stack") or "koch-spool", "auto": (_meta(c, "portainer_auto") or "1") == "1"}


def _pt_call(conf, method, path, body=None):
    import ssl
    ctx = ssl.create_default_context()
    if re.match(r"^https://(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|localhost|127\.|host\.docker\.internal|portainer[:/]|[^/]*\.local\b)", conf["url"]):
        ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE      # Portainer's own self-signed certificate on the LAN
    req = urllib.request.Request(conf["url"] + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"X-API-Key": conf["token"], "Content-Type": "application/json", "User-Agent": APP_NAME})
    try:
        with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        raise HTTPException(502, f"Portainer svarede {e.code}: {detail or e.reason}")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Kunne ikke nå Portainer på {conf['url']}: {e}")
    return json.loads(raw or b"null")


def _gateway():
    """The Docker host as seen from inside this container: the default route's gateway (/proc/net/route)."""
    try:
        for line in open("/proc/net/route").read().splitlines()[1:]:
            f = line.split()
            if len(f) > 2 and f[1] == "00000000":
                g = int(f[2], 16)
                return ".".join(str((g >> (8 * i)) & 255) for i in range(4))
    except OSError:
        pass
    return ""


def _pt_find():
    """Portainer usually runs on the same Pi: try the Docker host on 9443 (https) and 9000 (http). Its
    /api/system/status answers without a token."""
    hosts = [h for h in (_gateway(), "host.docker.internal", "portainer", "172.17.0.1") if h]
    for h in dict.fromkeys(hosts):
        for u in (f"https://{h}:9443", f"http://{h}:9000"):
            try:
                st = _pt_call({"url": u, "token": ""}, "GET", "/api/system/status")
                if isinstance(st, dict) and (st.get("Version") or st.get("InstanceID")):
                    return u
            except Exception:  # noqa: BLE001
                continue
    return ""


def _pt_stack(conf):
    if not conf["token"]:
        raise HTTPException(400, "Adgangsnøglen mangler – lav en i Portainer (My account → Access tokens) og sæt den ind")
    if not conf["url"]:
        found = _pt_find()
        if not found:
            raise HTTPException(400, "Portainers adresse mangler – appen kunne ikke finde Portainer selv. Skriv den adresse, du åbner Portainer på, fx https://192.168.1.10:9443")
        with tx() as c:
            _set_meta(c, "portainer_url", found)
        applog("update", f"Fandt Portainer selv på {found}")
        conf["url"] = found
    stacks = _pt_call(conf, "GET", "/api/stacks") or []
    st = next((x for x in stacks if str(x.get("Name", "")).lower() == conf["stack"].lower()), None)
    if not st:
        raise HTTPException(404, f"Fandt ingen stak ved navn '{conf['stack']}' i Portainer (der er: {', '.join(x.get('Name', '') for x in stacks) or 'ingen'})")
    return st


def pt_install(sha=""):
    """Ask Portainer to pull the image and redeploy the stack now. The stack's own environment is sent back
    unchanged (Portainer replaces it with what the call carries)."""
    conf = _pt_conf()
    st = _pt_stack(conf)
    ref = (st.get("GitConfig") or {}).get("ReferenceName") or "refs/heads/main"
    applog("update", f"Beder Portainer installere {sha[:7] or 'nyeste version'} nu (stak {st.get('Name')})")
    _pt.update(sha=sha, t=time.time(), msg="installing", ok=None)
    _pt_call(conf, "PUT", f"/api/stacks/{st['Id']}/git/redeploy?endpointId={st.get('EndpointId')}",
             {"env": st.get("Env") or [], "prune": False, "pullImage": True, "repositoryReferenceName": ref,
              "repositoryAuthentication": False, "stackName": st.get("Name")})
    _pt.update(ok=True)
    return {"ok": True, "stack": st.get("Name")}


def _pt_auto(sha):
    """At most once per new version (again after 3 minutes if it did not take)."""
    if _pt["sha"] == sha and time.time() - _pt["t"] < 180:
        return
    conf = _pt_conf()
    if not (conf["auto"] and conf["token"]):
        return
    _pt.update(sha=sha, t=time.time(), msg="installing", ok=None)

    def run():
        try:
            pt_install(sha)
        except Exception as e:  # noqa: BLE001
            _pt.update(ok=False, msg=str(getattr(e, "detail", e)))
            applog("update", f"Portainer kunne ikke installere {sha[:7]}: {_pt['msg']}", "warn")
    threading.Thread(target=run, daemon=True).start()


@app.get("/api/portainer")
def portainer_settings():
    conf = _pt_conf()
    return {"url": conf["url"], "stack": conf["stack"], "auto": conf["auto"], "token_set": bool(conf["token"]),
            "from_env": bool(os.environ.get("PORTAINER_TOKEN")), "last": {k: _pt[k] for k in ("sha", "t", "msg", "ok")}}


@app.put("/api/portainer")
def portainer_save(body: dict = Body(...)):
    with tx() as c:
        if "url" in body:
            u = str(body.get("url") or "").strip().rstrip("/")
            if u and not re.match(r"^https?://", u, re.I):
                u = "https://" + u                       # "portainer.kocheng.dk" → https://portainer.kocheng.dk
            u = re.sub(r"(https?://[^/\s]+).*$", r"\1", u)  # only the address: no path such as /#!/home
            if u and not re.match(r"^https?://[^\s/:]+(:\d+)?$", u):
                raise HTTPException(400, "Adressen skal være fx https://192.168.1.10:9443 eller portainer.ditdomæne.dk")
            _set_meta(c, "portainer_url", u)
        if body.get("token"):
            t = str(body["token"]).strip()
            if not re.fullmatch(r"[A-Za-z0-9_\-\.=+/]{20,300}", t):
                raise HTTPException(400, "Det ligner ikke en Portainer-adgangsnøgle (ptr_…)")
            _set_meta(c, "portainer_token", t)
        if body.get("clear_token"):
            _set_meta(c, "portainer_token", "")
        if "stack" in body:
            _set_meta(c, "portainer_stack", re.sub(r"[^\w\-\.]", "", str(body.get("stack") or ""))[:60] or "koch-spool")
        if "auto" in body:
            _set_meta(c, "portainer_auto", "1" if body["auto"] else "0")
    test = None
    if body.get("test"):
        st = _pt_stack(_pt_conf())
        test = {"stack": st.get("Name"), "id": st.get("Id"), "git": bool(st.get("GitConfig"))}
    out = portainer_settings()         # after the test: it may have found Portainer's address by itself
    if test:
        out["test"] = test
    applog("update", "Portainer-indstillinger gemt")
    return out


@app.post("/api/update/install")
def update_install():
    new = latest_built(True) if SHA != "dev" else ""
    return pt_install(new)


_upd_seen: dict = {}


@app.get("/api/version")
def version(fresh: int = 0):
    new = latest_built(bool(fresh)) if SHA != "dev" else ""
    upd = bool(new) and not new.startswith(SHA[:7])
    if upd:
        _pt_auto(new)            # a new version is ready: ask Portainer to install it now (if set up)
        _upd_seen.setdefault("t", time.time())    # since when this running version has had a newer one waiting
    cat = catalog()
    return {"name": APP_NAME, "build": os.environ.get("APP_BUILD", "0"), "sha": SHA, "short": SHA[:7],
            "date": os.environ.get("APP_BUILD_DATE", ""), "update": upd, "latest": new[:7] if upd else "", "building": bool(_latest["pending"]) and SHA != "dev" and not _latest["pending"].startswith(SHA[:7]) and not _latest["pending"].startswith(new[:7] or "-"),
            "pending": _latest["pending"][:7], "pending_msg": _latest["pending_msg"],
            "demo_host": _demo_conf()["host"] if _demo_conf()["on"] else "",
            "installing": upd and _pt["sha"] == new and _pt["ok"] is not False and time.time() - _pt["t"] < 300,
            "install_error": _pt["msg"] if upd and _pt["sha"] == new and _pt["ok"] is False else "",
            "can_install": bool(_pt_conf()["token"]),
            # minutes a newer version has waited: an install without automatic updates never takes it by itself
            "waiting_min": int((time.time() - _upd_seen["t"]) / 60) if upd and _upd_seen.get("t") else 0,
            # set to "hourly" by docs/install.sh: a systemd timer fetches new versions once an hour
            "auto_update": "" if _pt_conf()["token"] else os.environ.get("AUTO_UPDATE", "").strip(),
            "msg": next((m for c, m in _latest["commits"] if c.startswith(SHA[:7])), "") if SHA != "dev" else "",
            "coming": _changes_since(SHA) if SHA != "dev" else [],
            "lang": ui_lang(), "checked": bool(new) and time.time() - _latest["good"] < 600, "check_failed": SHA != "dev" and time.time() - _latest["good"] > 600, "repo": APP_REPO, "locked": bool(ACCESS_CODE),
            "catalog": {"count": cat["count"], "built": cat["built"], "brands": len({m.get("brand") for m in cat["materials"]}),
                        "opt": cat.get("opt_count", cat["count"]), "shops": cat["count"] - cat.get("opt_count", cat["count"])}}


# ------------------------------------------------------------------ catalog (OpenPrintTag database)
_cat = None


def catalog():
    global _cat
    if _cat is None:
        try:
            with gzip.open(CATALOG_PATH, "rt", encoding="utf-8") as fh:
                d = json.load(fh)
        except FileNotFoundError:
            d = {"count": 0, "built": "", "materials": []}
        if True:
            d["opt_count"] = len(d["materials"])
            if os.path.exists(SHOPS_PATH):          # filaments from shops (e.g. 3D Eksperten's own brands) that OpenPrintTag doesn't have
                try:
                    with open(SHOPS_PATH, encoding="utf-8") as fh:
                        sh = json.load(fh)
                    sm = sh.get("materials", [])
                    d["materials"] += list(sm.values()) if isinstance(sm, dict) else sm
                    d["shops_built"] = sh.get("built", "")
                except ValueError:
                    pass
            d["count"] = len(d["materials"])
            for m in d["materials"]:
                m["_s"] = f'{m["brand"]} {m["name"]} {m["type"]} {m["slug"]} {m.get("source") or ""}'.lower()
            d["by_slug"] = {m["slug"]: m for m in d["materials"]}
            d["by_gtin"] = {}
            for m in d["materials"]:
                for i, p in enumerate(m["packages"]):
                    if p.get("gtin"):
                        d["by_gtin"][p["gtin"]] = (m["slug"], i)
            _cat = d
    return _cat


# ------------------------------------------------------------------ shop catalogues (Shopify shops' public product lists)
SHOPS_PATH = os.path.join(DATA, "shops.json")
SHOPS_DEFAULT = "https://3deksperten.dk/collections/filament"
_COLOR_WORDS = [("black", "#1a1a1a"), ("sort", "#1a1a1a"), ("white", "#f4f4f4"), ("hvid", "#f4f4f4"), ("natural", "#efe8d8"), ("transparent", "#e8eef0"),
    ("clear", "#e8eef0"), ("silver", "#c0c0c0"), ("sølv", "#c0c0c0"), ("light grey", "#c8c8c8"), ("light gray", "#c8c8c8"), ("grey", "#808080"), ("gray", "#808080"), ("grå", "#808080"),
    ("gold", "#d4af37"), ("guld", "#d4af37"), ("yellow", "#f2d21b"), ("gul", "#f2d21b"), ("orange", "#f28c1b"), ("red", "#d22b2b"), ("rød", "#d22b2b"),
    ("pink", "#f28cb8"), ("magenta", "#d0208a"), ("purple", "#7b3fa0"), ("lilla", "#7b3fa0"), ("violet", "#7b3fa0"), ("army green", "#4b5320"), ("olive", "#708238"),
    ("mint", "#98e0c0"), ("lime", "#9ad11b"), ("green", "#2e9b45"), ("grøn", "#2e9b45"), ("turquoise", "#30c0c0"), ("cyan", "#20b8d8"), ("sky", "#7cc4f0"),
    ("navy", "#1f2a5a"), ("blue", "#2a5fd2"), ("blå", "#2a5fd2"), ("brown", "#7a4a26"), ("brun", "#7a4a26"), ("wood", "#a07040"), ("beige", "#d8c8a0"), ("skin", "#e8c0a0")]
_TYPES = ["PETG-CF", "PLA-CF", "PA-CF", "PET-CF", "PCTG", "PETG", "PLA", "ABS", "ASA", "TPU", "TPE", "PC", "PA12", "PA6", "PA", "PBT", "PP", "PVA", "BVOH", "HIPS", "PEEK", "PEI", "PVB", "PET", "NYLON", "FLEX"]


def _clean_txt(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h or "")).replace("&amp;", "&").replace("&nbsp;", " ").strip()


def _num_range(t):
    n = [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", t or "")]
    return (n[0], n[-1]) if n else (None, None)


def shop_product(p, base):
    """One Shopify product → a catalogue entry like the OpenPrintTag ones (or None if it isn't filament)."""
    title = (p.get("title") or "").strip()
    if not re.search(r"filament", f'{p.get("product_type", "")} {" ".join(p.get("tags") or [])}', re.I) or not title:
        return None
    spec = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", p.get("body_html") or "", re.S | re.I):
        cells = [_clean_txt(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.I)]
        if len(cells) >= 2 and cells[0]:
            spec[cells[0].lower()] = cells[1]
    segs = [x.strip() for x in title.split(" - ") if x.strip()]
    rest = [x for x in segs[1:] if not re.fullmatch(r"[\d.,]+\s*(mm|kg|g|gr)", x, re.I)]
    size = r"\b\d+(?:[.,]\d+)?\s*(?:mm|kg|g|gr)\b"
    if len(segs) >= 3:
        brand, name = segs[0], " ".join(rest)
    else:                                         # "SUNLU PLA Red 1.75mm 1kg" or "Brand - PLA Red 1kg"
        brand = (segs[0] if len(segs) == 2 else "") or spec.get("mærke") or p.get("vendor") or ""
        name = " - ".join(segs[1:]) if len(segs) == 2 else title
        if brand and name.lower().startswith(brand.lower()):
            name = name[len(brand):]
        name = re.sub(r"\s+", " ", re.sub(size, " ", name, flags=re.I)).strip(" -–,")
        rest = [name]
    mat = spec.get("materiale") or (rest[0] if rest else title)
    up = mat.upper().replace(" ", "")
    typ = next((t for t in _TYPES if t.replace("-", "") in up.replace("-", "")), (mat.split() or ["?"])[0].upper())
    typ = {"NYLON": "PA", "FLEX": "TPU"}.get(typ, typ)
    colour = spec.get("farve") or (rest[-1] if len(rest) >= 2 else name)
    cl = f" {colour.lower()} "
    hexc = next((h for w, h in _COLOR_WORDS if f" {w} " in cl or f" {w}" in cl), "#888888")
    tags = [t for t, rx in (("silk", r"silk"), ("matte", r"matt?e?\b"), ("transparent", r"transparent|clear"), ("glitter", r"glitter|sparkle"),
                            ("carbon_fiber", r"\bcf\b|carbon"), ("glow_in_the_dark", r"glow"), ("high_speed", r"high speed|hs\b")) if re.search(rx, f"{title} {mat}", re.I)]
    w = None
    m = re.search(r"([\d.,]+)\s*(kg|g|gr)\b", spec.get("vægt") or title, re.I)
    if m:
        w = float(m.group(1).replace(",", ".")) * (1000 if m.group(2).lower() == "kg" else 1)
    d = 2.85 if re.search(r"2[.,]85", spec.get("diameter") or title) else 1.75
    nz, bd = _num_range(spec.get("dyse temperatur")), _num_range(spec.get("byggeplade temperatur"))
    dens = _num_range(spec.get("massefylde"))[0]
    nz, bd = tuple(int(x) if x else x for x in nz), tuple(int(x) if x else x for x in bd)
    props = {k: v for k, v in (("density", dens), ("min_print_temperature", nz[0]), ("max_print_temperature", nz[1]),
                               ("min_bed_temperature", bd[0]), ("max_bed_temperature", bd[1])) if v}
    host = urllib.parse.urlparse(base).netloc
    v = (p.get("variants") or [{}])[0]
    try:
        price = float(v.get("price")) if v.get("price") else None
    except ValueError:
        price = None
    return {"uuid": None, "slug": f"shop-{host}-{p.get('handle')}", "brand": brand, "name": name, "type": typ, "color": hexc,
            "tags": tags, "props": props, "photos": [i["src"] for i in (p.get("images") or [])[:3] if i.get("src")],
            "packages": [{"w": int(w) if w else None, "d": d, "url": f"https://{host}/products/{p.get('handle')}", "sku": v.get("sku"),
                          "price": price, "currency": "DKK" if host.endswith(".dk") else None, "available": v.get("available")}],
            "source": host}


def _shops_load():
    try:
        with open(SHOPS_PATH, encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        d = {}
    if isinstance(d.get("materials"), list):                  # first format: a plain list
        d["materials"] = {m["slug"]: m for m in d["materials"]}
    d.setdefault("materials", {}); d.setdefault("sources", {})
    return d


def _shops_save(d):
    with open(SHOPS_PATH + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(d, fh)
    os.replace(SHOPS_PATH + ".tmp", SHOPS_PATH)
    global _cat
    _cat = None


class TooBusy(Exception):
    """The shop keeps answering 429 – stop for now and carry on next time."""


def _get(u, accept="application/json", timeout=20):
    """Fetch a page politely: on 429/503 wait as long as the shop asks (Retry-After), up to 4 tries."""
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 KOCH-Spool-Tracker", "Accept": accept})
    for n in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(4_000_000).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503):
                raise
            ra = e.headers.get("Retry-After") if e.headers else None
            wait = min(120, max(5, int(ra) if ra and ra.isdigit() else 10 * (n + 1) ** 2))
            applog("shops", f"{urllib.parse.urlparse(u).netloc} beder om en pause (HTTP {e.code}) – venter {wait} s", "debug")
            time.sleep(wait)
    raise TooBusy(f"{urllib.parse.urlparse(u).netloc} svarer stadig HTTP 429 (for mange forespørgsler) – prøver igen ved næste læsning")


def _ld_products(html):
    """schema.org Product blocks (JSON-LD) on a page – most webshops have them, often with the EAN (gtin13)."""
    out = []
    for blk in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html, re.S | re.I):
        try:
            j = json.loads(blk.strip())
        except ValueError:
            continue
        stack = j if isinstance(j, list) else [j]
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                t = x.get("@type")
                if t == "Product" or (isinstance(t, list) and "Product" in t):
                    out.append(x)
                for k in ("@graph", "hasVariant", "itemListElement"):
                    if isinstance(x.get(k), list):
                        stack += x[k]
                if isinstance(x.get("item"), dict):
                    stack.append(x["item"])
    return out


def _ld_to_material(x, url, host):
    brand = x.get("brand")
    brand = (brand.get("name") if isinstance(brand, dict) else brand) or ""
    title = str(x.get("name") or "")
    offer = x.get("offers") or {}
    offer = offer[0] if isinstance(offer, list) and offer else offer
    if isinstance(offer, dict) and offer.get("@type") == "AggregateOffer":
        offer = {"price": offer.get("lowPrice"), "priceCurrency": offer.get("priceCurrency")}
    gt = next((str(x.get(k)) for k in ("gtin13", "gtin", "gtin12", "gtin8", "ean") if x.get(k)), "")
    img = x.get("image")
    img = [img] if isinstance(img, str) else [i if isinstance(i, str) else (i or {}).get("url") for i in (img or [])]
    if brand and not title.lower().startswith(brand.lower()):
        title = f"{brand} - {title}"
    fake = {"title": title.replace(" – ", " - "), "handle": re.sub(r"[^\w-]+", "-", urllib.parse.urlparse(url).path.strip("/"))[-80:],
            "vendor": brand, "product_type": "filament", "tags": [], "body_html": "", "images": [{"src": u} for u in img if u][:3],
            "variants": [{"price": (offer or {}).get("price"), "sku": x.get("sku")}]}
    m = shop_product(fake, "https://" + host)
    if not m:
        return None
    if brand and m["brand"] != brand and " - " not in str(x.get("name") or ""):
        m["brand"] = brand
    pk = m["packages"][0]
    pk["url"] = url
    pk["currency"] = (offer or {}).get("priceCurrency") or pk["currency"]
    if re.fullmatch(r"\d{8,14}", gt):
        pk["gtin"] = gt.zfill(13) if len(gt) == 12 else gt
    return m


def shop_crawl(base, max_pages=300):
    """Read one source. Shopify shops through their product list; any other shop through the product pages'
    schema.org data (found from the links on the page you gave). New filaments are added to the stored table –
    nothing is forgotten, so the table only gets bigger and better."""
    host = urllib.parse.urlparse(base).netloc
    found, err = [], ""
    try:
        for page in range(1, 30):
            ps = json.loads(_get(f"{base}/products.json?limit=250&page={page}")).get("products") or []
            if not ps:
                break
            found += [m for m in (shop_product(p, base) for p in ps) if m]
            time.sleep(1.5)
    except TooBusy as e:
        return found, str(e)
    except Exception as e:  # noqa: BLE001 – not Shopify: crawl the pages instead
        applog("shops", f"{base}: ikke en Shopify-produktliste ({e.__class__.__name__}) – læser produktsiderne i stedet", "debug")
        found = []
    if not found:
        try:
            html = _get(base, "text/html")
            links = []
            for h in re.findall(r'href=["\']([^"\'#]+)["\']', html):
                u = urllib.parse.urljoin(base, h)
                if urllib.parse.urlparse(u).netloc == host and u not in links and u.rstrip("/") != base.rstrip("/") and re.search(r"/(product|produkt|p)/|\.html?$|filament", u, re.I):
                    links.append(u)
            for x in _ld_products(html):
                m = _ld_to_material(x, x.get("url") or base, host)
                if m: found.append(m)
            for u in links[:max_pages]:
                try:
                    for x in _ld_products(_get(u, "text/html", 12)):
                        m = _ld_to_material(x, u, host)
                        if m: found.append(m)
                except Exception:  # noqa: BLE001
                    pass
                time.sleep(0.4)
        except Exception as e:  # noqa: BLE001
            err = str(e)
    for m in found:
        m["source"] = host
    return found, err


_SHOPS_LOCK = threading.Lock()


def shops_refresh(only=None):
    with _SHOPS_LOCK:                                # one read at a time – they all write the same table
        return _shops_refresh(only)


def _shops_refresh(only=None):
    with tx() as c:
        v = _meta(c, "shops")
    urls = [u.strip().rstrip("/") for u in (SHOPS_DEFAULT if v is None else v).split("\n") if u.strip()]
    d, errors, total_new = _shops_load(), [], 0
    urls += [u for u in d.get("learned", {}) if u not in urls]       # places learnt from your own filaments' shop links
    if only:
        urls = [u for u in urls if u == only.rstrip("/")]
    for base in urls:
        found, err = shop_crawl(base)
        new, tries, busy = 0, 0, False
        for m in found:
            old = d["materials"].get(m["slug"])
            if not old:
                new += 1
            elif old.get("gtin_tried"):              # keep what earlier reads learnt (the EAN from the product page)
                m["gtin_tried"] = True
                if old["packages"] and old["packages"][0].get("gtin") and not m["packages"][0].get("gtin"):
                    m["packages"][0]["gtin"] = old["packages"][0]["gtin"]
            # learn the EAN once per product from its page (schema.org gtin), a few hundred per read
            m["seen"] = time.strftime("%Y-%m-%d")
            d["materials"][m["slug"]] = m
        _shops_save(d)                               # the list is in the catalogue at once; the EANs follow below
        for m in found:
            if busy:
                break
            if not m.get("gtin_tried") and not m["packages"][0].get("gtin") and tries < 150:
                tries += 1
                try:
                    for x in _ld_products(_get(m["packages"][0]["url"], "text/html", 12)):
                        g = next((str(x.get(k)) for k in ("gtin13", "gtin", "gtin12", "ean") if x.get(k)), "")
                        if not g:
                            for o in (x.get("offers") if isinstance(x.get("offers"), list) else [x.get("offers") or {}]):
                                g = g or next((str(o.get(k)) for k in ("gtin13", "gtin", "gtin12") if isinstance(o, dict) and o.get(k)), "")
                        if re.fullmatch(r"\d{8,14}", g):
                            m["packages"][0]["gtin"] = g.zfill(13) if len(g) == 12 else g
                            break
                    m["gtin_tried"] = True
                except TooBusy as e:
                    busy = True; err = err or str(e)
                except Exception:  # noqa: BLE001
                    m["gtin_tried"] = True
                if tries % 25 == 0:
                    _shops_save(d)
                time.sleep(1.2)
        for m in found:
            b = (m.get("brand") or "").strip().lower()
            if b:                                     # remember where each brand was found – the place to look next time
                d.setdefault("brands", {}).setdefault(b, [])
                if base not in d["brands"][b]:
                    d["brands"][b].append(base)
        d["sources"][base] = {"read": time.strftime("%Y-%m-%d %H:%M"), "found": len(found), "new": new, "error": err or ("" if found else "Ingen filamenter fundet")}
        applog("shops", f"{base}: {len(found)} filamenter fundet, {new} nye, {tries} produktsider læst for EAN" + (f" – fejl: {err}" if err else ""),
               "warn" if err or not found else "info")
        if err or not found:
            errors.append(f"{base}: {err or 'ingen filamenter fundet'}")
        total_new += new
    d["built"] = time.strftime("%Y-%m-%d %H:%M")
    _shops_save(d)
    return {"count": len(d["materials"]), "new": total_new, "errors": errors}


def shops_learn(url, brand="", why=""):
    """A filament got a shop link: that page becomes a place to read – the next read finds the brand's other filaments there."""
    u = url.strip().rstrip("/")
    host = urllib.parse.urlparse(u).netloc
    if not u.startswith("https://") or not host:
        return False
    d = _shops_load()
    with tx() as c:
        v = _meta(c, "shops")
    own = [x.strip().rstrip("/") for x in (SHOPS_DEFAULT if v is None else v).split("\n")]
    if any(urllib.parse.urlparse(x).netloc == host for x in own) or u in d.get("learned", {}):
        return False
    with _SHOPS_LOCK:
        d = _shops_load()
        d.setdefault("learned", {})[u] = {"brand": brand, "from": why, "added": time.strftime("%Y-%m-%d")}
        _shops_save(d)
    threading.Thread(target=shops_refresh, args=(u,), daemon=True).start()
    return True


_LOOKED = {}


def shops_look_for(brand):
    """Something of this brand wasn't found: read the places the brand was found before again (at most once a day each)."""
    b = (brand or "").strip().lower()
    if not b:
        return []
    srcs = _shops_load().get("brands", {}).get(b, [])
    todo = [u for u in srcs if time.time() - _LOOKED.get(u, 0) > 86400]
    for u in todo:
        _LOOKED[u] = time.time()
        threading.Thread(target=shops_refresh, args=(u,), daemon=True).start()
    return todo


def _shops_auto():
    """Read the sources again once a week in the background – and a source whose last read failed (e.g. the shop said
    "429 Too Many Requests") or found nothing again after 3 hours, so one busy evening doesn't leave the list empty for a week."""
    time.sleep(120)                                   # not right at start-up: many restarts in a row looked like a flood to the shop
    while True:
        try:
            age = time.time() - os.path.getmtime(SHOPS_PATH) if os.path.exists(SHOPS_PATH) else 1e9
            if age > 7 * 86400:
                shops_refresh()
            else:
                for url, src in list(_shops_load().get("sources", {}).items()):
                    try:
                        read = time.mktime(time.strptime(src.get("read", ""), "%Y-%m-%d %H:%M"))
                    except ValueError:
                        read = 0
                    if (src.get("error") or not src.get("found")) and time.time() - read > 3 * 3600:
                        applog("shops", f"{url}: sidste læsning fejlede ({src.get('error') or 'intet fundet'}) – prøver igen")
                        shops_refresh(url)
        except Exception:  # noqa: BLE001
            pass
        time.sleep(3600)


@app.get("/api/log")
def log_get(area: str = "", level: str = "", q: str = "", limit: int = 500):
    lv = {"debug": 0, "info": 1, "warn": 2, "error": 3}
    mn = lv.get(level, 0)
    with _LOG_LOCK:
        items = list(_LOG)
    out = [e for e in reversed(items) if (not area or e["area"] == area) and lv.get(e["level"], 1) >= mn
           and (not q or q.lower() in (e["msg"] + json.dumps(e.get("data", {}), ensure_ascii=False)).lower())]
    areas = sorted({e["area"] for e in items})
    return {"items": out[:max(1, min(limit, 3000))], "areas": areas, "total": len(items)}


@app.get("/api/log.txt")
def log_txt():
    with _LOG_LOCK:
        items = list(_LOG)
    txt = "\n".join(f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(e['t']))} [{e['area']}] {e['level'].upper()}: {e['msg']}"
                    + (f"  {json.dumps(e['data'], ensure_ascii=False)}" if e.get("data") else "") for e in items)
    return Response(txt, media_type="text/plain; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="koch-spool-log.txt"'})


@app.delete("/api/log")
def log_clear():
    with _LOG_LOCK:
        _LOG.clear()
        try:
            os.remove(LOG_PATH)
        except OSError:
            pass
    return {"ok": True}


@app.get("/api/shops")
def shops_get():
    with tx() as c:
        v = _meta(c, "shops")
    d = _shops_load()
    urls = SHOPS_DEFAULT if v is None else v
    by = {}
    for m in d["materials"].values():
        by[m.get("source")] = by.get(m.get("source"), 0) + 1
    src = [dict(url=u, stored=by.get(urllib.parse.urlparse(u).netloc, 0), **d["sources"].get(u.rstrip("/"), {})) for u in urls.split("\n") if u.strip()]
    src += [dict(url=u, stored=by.get(urllib.parse.urlparse(u).netloc, 0), learned=l, **d["sources"].get(u, {})) for u, l in d.get("learned", {}).items()]
    return {"urls": urls, "built": d.get("built", ""), "count": len(d["materials"]), "sources": src}


@app.put("/api/shops")
def shops_put(body: dict = Body(...)):
    urls = [u.strip() for u in str(body.get("urls", "")).split("\n") if u.strip()]
    for u in urls:
        if not re.match(r"https://[\w.-]+\.\w+(/[^\s]*)?$", u):
            raise HTTPException(400, f"Ikke en butiksadresse: {u}")
    with tx() as c:
        _set_meta(c, "shops", "\n".join(urls))
    return {"ok": True}


@app.delete("/api/shops/learned")
def shops_unlearn(url: str):
    with _SHOPS_LOCK:
        d = _shops_load()
        d.get("learned", {}).pop(url.rstrip("/"), None)
        _shops_save(d)
    return {"ok": True}


@app.post("/api/shops/refresh")
def shops_refresh_api(body: dict = Body(default={})):
    return shops_refresh((body or {}).get("url"))


if os.environ.get("SHOPS_AUTO", "1") != "0":
    threading.Thread(target=_shops_auto, daemon=True).start()


def cat_public(m, full=False):
    r = {k: v for k, v in m.items() if not k.startswith("_")}
    if not full:
        r["photos"] = r.get("photos", [])[:1]
    return r


@app.get("/api/catalog")
def catalog_search(q: str = "", type: str = "", brand: str = "", limit: int = 60):
    cat = catalog()
    toks = [t for t in q.lower().split() if t]
    out, total = [], 0
    for m in cat["materials"]:
        if type and m["type"].lower() != type.lower():
            continue
        if brand and m["brand"].lower() != brand.lower():
            continue
        if toks and not all(t in m["_s"] for t in toks):
            continue
        total += 1
        if len(out) < min(limit, 200):
            out.append(cat_public(m))
    looking = shops_look_for(q.split()[0] if q.split() else brand) if not total and (q or brand) else []
    return {"total": total, "items": out, "looking": looking}


@app.get("/api/catalog/facets")
def catalog_facets():
    cat = catalog()
    types, brands = {}, {}
    for m in cat["materials"]:
        types[m["type"]] = types.get(m["type"], 0) + 1
        brands[m["brand"]] = brands.get(m["brand"], 0) + 1
    return {"types": sorted(types.items(), key=lambda x: -x[1]), "brands": sorted(brands.items(), key=lambda x: x[0].lower())}


@app.get("/api/catalog/item/{slug}")
def catalog_item(slug: str):
    m = catalog()["by_slug"].get(slug)
    if not m:
        raise HTTPException(404, "Ukendt materiale")
    return cat_public(m, full=True)


# ------------------------------------------------------------------ filaments
F_FIELDS = ["catalog_slug", "brand", "name", "type", "color", "diameter", "density", "nozzle_min", "nozzle_max",
            "bed_min", "bed_max", "chamber", "chamber_min", "chamber_max", "preheat", "dry_temp", "dry_time",
            "shore_a", "shore_d", "nominal_g", "empty_g", "gtin", "low_g", "notes"]
NUM = {"diameter", "density", "nominal_g", "empty_g", "low_g"}
INT = {"nozzle_min", "nozzle_max", "bed_min", "bed_max", "chamber", "chamber_min", "chamber_max", "preheat",
       "dry_temp", "dry_time", "shore_a", "shore_d"}


def snap_diameter(v):
    """Filament is 1.75 or 2.85 mm – nothing else. Anything from 2.3 up (2.85, 3.0, "2,85 mm") is 2.85, the rest 1.75."""
    try:
        return 2.85 if float(str(v).replace(",", ".").replace("mm", "").strip()) >= 2.3 else 1.75
    except (TypeError, ValueError):
        return 1.75


def clean_field(k, v):
    if k == "diameter":
        return snap_diameter(v) if v not in ("", None) else 1.75
    if v in ("", None):
        return None if (k in NUM or k in INT) else ("" if k != "catalog_slug" and k != "gtin" else None)
    if k in NUM:
        return float(str(v).replace(",", "."))
    if k in INT:
        return int(round(float(str(v).replace(",", "."))))
    return str(v).strip()


def filament_out(c, f, deep=False):
    f = dict(f)
    f["tags"] = json.loads(f.get("tags") or "[]")
    f["colors2"] = json.loads(f.get("colors2") or "[]")
    imgs = rows(c.execute("SELECT * FROM images WHERE filament_id=? ORDER BY sort, id", (f["id"],)))
    for i in imgs:
        i["src"] = f"/img/{i['file']}" if i.get("file") else i["url"]
    f["image"] = imgs[0]["src"] if imgs else None
    st = one(c, "SELECT COUNT(*) n, COALESCE(SUM(remaining_g),0) g FROM spools WHERE filament_id=? AND status='active'", f["id"])
    f["spools_active"], f["remaining_g"] = st["n"], st["g"]
    f["low"] = bool(f.get("low_g")) and st["g"] < f["low_g"]
    if deep:
        f["images"] = imgs
        f["links"] = rows(c.execute("SELECT * FROM links WHERE filament_id=? ORDER BY kind, id", (f["id"],)))
        f["spools"] = [spool_out(c, s) for s in c.execute(
            "SELECT * FROM spools WHERE filament_id=? ORDER BY status='active' DESC, id", (f["id"],)).fetchall()]
        f["history"] = [dict(h, changes=json.loads(h["changes"] or "[]")) for h in
                        rows(c.execute("SELECT * FROM fil_events WHERE filament_id=? ORDER BY ts DESC, id DESC LIMIT 200", (f["id"],)))]
    return f


@app.get("/api/filaments")
def filaments(q: str = "", type: str = ""):
    with tx() as c:
        sql, a = "SELECT * FROM filaments WHERE 1=1", []
        if type:
            sql += " AND type=?"; a.append(type)
        for t in q.lower().split():
            sql += " AND lower(brand||' '||name||' '||type||' '||COALESCE(gtin,'')) LIKE ?"; a.append(f"%{t}%")
        sql += " ORDER BY type, brand, name"
        return [filament_out(c, f) for f in c.execute(sql, a).fetchall()]


@app.get("/api/filaments/{fid}")
def filament(fid: int):
    with tx() as c:
        f = c.execute("SELECT * FROM filaments WHERE id=?", (fid,)).fetchone()
        if not f:
            raise HTTPException(404, "Filament findes ikke")
        return filament_out(c, f, deep=True)


FIL_SRC = {"you", "ai", "catalog", "partdb", "scan", "shop"}


def _fil_log(c, fid, kind, src, changes=()):
    """The filament's own history (Filament page, and 'Latest' on the Overview): created, or which fields changed and
    by whom (you or the AI). Saves made close together by the same hand – the form, then its links – become one line;
    what happens right after the filament was created belongs to the creation."""
    src = src if src in FIL_SRC else "you"
    changes = [dict(x, old=None if x.get("old") in (None, "") else str(x["old"])[:60], new=None if x.get("new") in (None, "") else str(x["new"])[:60])
               for x in changes]
    last = one(c, "SELECT * FROM fil_events WHERE filament_id=? ORDER BY ts DESC, id DESC LIMIT 1", fid)
    if kind != "create":
        if not changes:
            return
        if last and now() - last["ts"] < 120 and (last["kind"] == "create" or last["src"] == src):
            if last["kind"] == "create":
                return
            old = json.loads(last["changes"] or "[]")
            for ch in changes:
                hit = next((o for o in old if o["k"] == ch["k"]), None)
                if hit:
                    hit["new"] = ch["new"]
                else:
                    old.append(ch)
            c.execute("UPDATE fil_events SET ts=?, kind=?, changes=? WHERE id=?",
                      (now(), "ai" if src == "ai" or last["kind"] == "ai" else "edit", json.dumps(old), last["id"]))
            return
        kind = "ai" if src == "ai" else "edit"
    c.execute("INSERT INTO fil_events(filament_id,ts,kind,src,changes) VALUES(?,?,?,?,?)", (fid, now(), kind, src, json.dumps(list(changes))))


def _save_filament(c, data, fid=None):
    vals = {k: clean_field(k, data[k]) for k in F_FIELDS if k in data}
    if "tags" in data:
        vals["tags"] = json.dumps([t for t in data["tags"] if t] if isinstance(data["tags"], list)
                                  else [t.strip() for t in str(data["tags"]).split(",") if t.strip()])
    if "colors2" in data:
        vals["colors2"] = json.dumps(data["colors2"] or [])
    vals["updated"] = now()
    if fid is None:
        vals["created"] = now()
        ks = list(vals)
        cur = c.execute(f"INSERT INTO filaments({','.join(ks)}) VALUES({','.join('?' * len(ks))})", [vals[k] for k in ks])
        _fil_log(c, cur.lastrowid, "create", data.get("_src") or "you")
        return cur.lastrowid
    before = one(c, "SELECT * FROM filaments WHERE id=?", fid) or {}
    norm = lambda v: "" if v in (None, "", "[]") else str(v)
    changes = [{"k": k, "old": before.get(k), "new": v} for k, v in vals.items() if k != "updated" and norm(before.get(k)) != norm(v)]
    c.execute(f"UPDATE filaments SET {','.join(k + '=?' for k in vals)} WHERE id=?", [*vals.values(), fid])
    _fil_log(c, fid, "edit", data.get("_src") or "you", changes)
    return fid


def _best_package(pkgs, d=None, w=None):
    """The catalogue lists one material in several packages (1.75/2.85 mm, 750 g/2.2 kg), in no fixed order.
    Pick the one that fits what we know (diameter, weight) – and 1.75 mm when nothing says otherwise,
    so an import doesn't land on 2.85 mm and its EAN by chance."""
    try:
        d = float(d) if d not in (None, "") else None
        w = float(w) if w not in (None, "") else None
    except (TypeError, ValueError):
        d = w = None
    def score(p):
        pd, pw = p.get("d"), p.get("w")
        return ((d is not None and pd is not None and abs(pd - d) < .05) * 4
                + (w is not None and pw is not None and abs(pw - w) <= .12 * pw) * 2   # a real spool weighs a bit more/less than its label (1047 g on a 1 kg)
                + (d is None and pd is not None and abs(pd - 1.75) < .05) * 1)
    # then the package whose weight is closest – never a 2 kg package for a spool that weighs 1 kg
    return max(pkgs, key=lambda p: (score(p), -abs((p.get("w") or 0) - w) if w is not None and p.get("w") else 0))


@app.post("/api/filaments")
def filament_create(body: dict = Body(...)):
    """Create a filament by hand, or from the catalog: {"catalog_slug": "...", "package": 0}."""
    with tx() as c:
        slug = body.get("catalog_slug")
        if slug and body.get("from_catalog"):
            m = catalog()["by_slug"].get(slug)
            if not m:
                raise HTTPException(404, "Ukendt materiale i kataloget")
            ex = one(c, "SELECT id FROM filaments WHERE catalog_slug=?", slug)
            if ex and not body.get("allow_duplicate"):
                return {"id": ex["id"], "existing": True}
            p = m.get("props", {})
            pk = (m["packages"][int(body["package"])] if body.get("package") not in (None, "") else
                  _best_package(m["packages"], body.get("prefer_d"), body.get("prefer_w"))) if m["packages"] else {}
            data = {"catalog_slug": slug, "brand": m["brand"], "name": m["name"], "type": m["type"], "color": m["color"],
                    "colors2": m.get("colors2", []), "tags": m.get("tags", []), "density": p.get("density"),
                    "diameter": pk.get("d", 1.75), "nozzle_min": p.get("min_print_temperature"),
                    "nozzle_max": p.get("max_print_temperature"), "bed_min": p.get("min_bed_temperature"),
                    "bed_max": p.get("max_bed_temperature"), "chamber": p.get("chamber_temperature"),
                    "chamber_min": p.get("min_chamber_temperature"), "chamber_max": p.get("max_chamber_temperature"),
                    "preheat": p.get("preheat_temperature"), "dry_temp": p.get("drying_temperature"),
                    "dry_time": p.get("drying_time"), "shore_a": p.get("hardness_shore_a"),
                    "shore_d": p.get("hardness_shore_d"), "nominal_g": pk.get("w"), "empty_g": pk.get("empty"),
                    "gtin": pk.get("gtin"), "_src": body.get("_src") or "catalog"}
            fid = _save_filament(c, data)
            for i, u in enumerate(m.get("photos", [])):
                c.execute("INSERT INTO images(filament_id,url,sort,created) VALUES(?,?,?,?)", (fid, u, i, now()))
            if pk.get("url") and m.get("source"):      # a shop: the link carries the shop's price, so stock gets a list price
                c.execute("INSERT INTO links(filament_id,kind,label,url,price,currency,created) VALUES(?,?,?,?,?,?,?)",
                          (fid, "buy", m["source"], pk["url"], pk.get("price"), pk.get("currency") or "DKK", now()))
            elif pk.get("url"):
                mk = _is_maker_site(pk["url"], data.get("brand"))
                c.execute("INSERT INTO links(filament_id,kind,label,url,created) VALUES(?,?,?,?,?)",
                          (fid, "product" if mk else "buy", "Producentens produktside" if mk else _host(pk["url"]), pk["url"], now()))
            return {"id": fid}
        if not (body.get("name") or body.get("brand")):
            raise HTTPException(400, "Navn eller brand mangler")
        return {"id": _save_filament(c, body)}


@app.put("/api/filaments/{fid}")
def filament_update(fid: int, body: dict = Body(...)):
    with tx() as c:
        if not one(c, "SELECT id FROM filaments WHERE id=?", fid):
            raise HTTPException(404, "Filament findes ikke")
        _save_filament(c, body, fid)
        return {"ok": True}


@app.delete("/api/filaments/{fid}")
def filament_delete(fid: int):
    with tx() as c:
        if one(c, "SELECT id FROM spools WHERE filament_id=?", fid):
            raise HTTPException(409, "Filamentet har ruller. Slet eller arkivér rullerne først.")
        for i in rows(c.execute("SELECT file FROM images WHERE filament_id=? AND file IS NOT NULL", (fid,))):
            _rm_img(i["file"])
        c.execute("DELETE FROM filaments WHERE id=?", (fid,))
        return {"ok": True}


# ------------------------------------------------------------------ images
MAX_IMG = 15 * 1024 * 1024


def _store_image(data: bytes) -> str:
    from PIL import Image, ImageOps
    try:
        im = Image.open(io.BytesIO(data))
        im = ImageOps.exif_transpose(im)
    except Exception:
        raise HTTPException(400, "Filen er ikke et billede, jeg kan læse")
    im.thumbnail((1600, 1600))
    name = uuid.uuid4().hex + (".png" if im.mode in ("RGBA", "LA", "P") else ".jpg")
    p = os.path.join(IMG_DIR, name)
    if name.endswith(".png"):
        im.save(p, "PNG")
    else:
        im.convert("RGB").save(p, "JPEG", quality=88)
    return name


def _rm_img(name):
    try:
        os.remove(os.path.join(IMG_DIR, os.path.basename(name)))
    except OSError:
        pass


def _next_sort(c, fid):
    return (one(c, "SELECT COALESCE(MAX(sort),-1)+1 s FROM images WHERE filament_id=?", fid) or {"s": 0})["s"]


@app.post("/api/filaments/{fid}/images")
async def image_upload(fid: int, file: UploadFile = File(...)):
    data = await file.read()
    if len(data) > MAX_IMG:
        raise HTTPException(413, "Billedet er for stort (max 15 MB)")
    name = _store_image(data)
    with tx() as c:
        if not one(c, "SELECT id FROM filaments WHERE id=?", fid):
            _rm_img(name)
            raise HTTPException(404, "Filament findes ikke")
        c.execute("INSERT INTO images(filament_id,file,sort,created) VALUES(?,?,?,?)", (fid, name, _next_sort(c, fid), now()))
    return {"ok": True}


@app.post("/api/filaments/{fid}/images/url")
def image_url(fid: int, body: dict = Body(...)):
    """Add an image by URL. With "copy": true the picture is downloaded and kept locally."""
    url = str(body.get("url", "")).strip()
    if not re.match(r"^https?://", url):
        raise HTTPException(400, "Adressen skal starte med http:// eller https://")
    name = None
    if body.get("copy"):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": f"Mozilla/5.0 ({APP_NAME})"})
            with urllib.request.urlopen(req, timeout=15) as r:
                data = r.read(MAX_IMG + 1)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(400, f"Kunne ikke hente billedet: {e}")
        if len(data) > MAX_IMG:
            raise HTTPException(413, "Billedet er for stort (max 15 MB)")
        name = _store_image(data)
    with tx() as c:
        if not one(c, "SELECT id FROM filaments WHERE id=?", fid):
            raise HTTPException(404, "Filament findes ikke")
        c.execute("INSERT INTO images(filament_id,url,file,sort,created) VALUES(?,?,?,?,?)",
                  (fid, url, name, _next_sort(c, fid), now()))
    return {"ok": True}


def _page(url):
    req = urllib.request.Request(url, headers={"User-Agent": f"Mozilla/5.0 ({APP_NAME})", "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=12) as r:
        return r.geturl(), r.read(2_000_000).decode("utf-8", "replace")


def _page_image(html, base):
    """The product picture of a shop page: og:image, else the first big product png/jpg."""
    for pat in (r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image',
                r'<img[^>]+src=["\'](https?://[^"\']*(?:factorify|/products?/|/uploads/)[^"\']+\.(?:png|jpe?g|webp))'):
        m = re.search(pat, html, re.I)
        if m and m.group(1).strip():
            return urllib.parse.urljoin(base, m.group(1).strip())
    return None


def _online_image(c, f):
    """Find a picture of a filament online: its product/shop links, then Prusa's own shop for Prusament."""
    urls = sorted((r["url"] for r in c.execute("SELECT url FROM links WHERE filament_id=? ORDER BY kind<>'product', id", (f["id"],))),
                  key=lambda u: not _is_maker_site(u, f["brand"]))     # the brand's own site first, then shops
    if (f["brand"] or "").lower().startswith("prusament"):
        slug = re.sub(r"[^a-z0-9]+", "-", f"prusament {f['name']}".lower()).strip("-")
        w = int(f["nominal_g"] or 1000)
        urls += [f"https://www.prusa3d.com/product/{slug}-{w}g-nfc/", f"https://www.prusa3d.com/product/{slug}-{w}g/",
                 f"https://www.prusa3d.com/product/{slug}-1kg/"]
    for u in urls:
        try:
            real, html = _page(u)
        except Exception:  # noqa: BLE001
            continue
        img = _page_image(html, real)
        if img:
            return img, real
    return None, None


def _add_online_image(fid, url, page=None):
    """Download a picture and make it the filament's image; adds the page as a product link if it is new."""
    req = urllib.request.Request(url, headers={"User-Agent": f"Mozilla/5.0 ({APP_NAME})"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = r.read(MAX_IMG + 1)
    if len(data) > MAX_IMG:
        raise ValueError("for stort")
    name = _store_image(data)
    with tx() as c:
        c.execute("INSERT INTO images(filament_id,url,file,sort,created) VALUES(?,?,?,?,?)", (fid, url, name, _next_sort(c, fid), now()))
        known = [_host(r["url"]) for r in c.execute("SELECT url FROM links WHERE filament_id=?", (fid,))]
        if page and _host(page) not in known:     # the picture came from a page we had no link to yet
            f = one(c, "SELECT brand FROM filaments WHERE id=?", fid) or {"brand": ""}
            maker = _is_maker_site(page, f["brand"])
            c.execute("INSERT INTO links(filament_id,kind,label,url,created) VALUES(?,?,?,?,?)",
                      (fid, "product" if maker else "buy", "Producentens produktside" if maker else _host(page), page, now()))


@app.post("/api/filaments/{fid}/images/online")
def image_online(fid: int):
    with tx() as c:
        f = one(c, "SELECT * FROM filaments WHERE id=?", fid)
        if not f:
            raise HTTPException(404, "Filament findes ikke")
        img, page = _online_image(c, f)
    if not img:
        raise HTTPException(404, "Fandt ikke noget billede online – tilføj et produktlink eller upload et billede")
    try:
        _add_online_image(fid, img, page)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"Kunne ikke hente billedet: {e}")
    with tx() as c:
        f = one(c, "SELECT brand FROM filaments WHERE id=?", fid)
    return {"ok": True, "url": img, "page": page, "host": _host(page), "maker": _is_maker_site(page, f["brand"] if f else "")}


@app.post("/api/images/{iid}/main")
def image_main(iid: int):
    with tx() as c:
        i = one(c, "SELECT * FROM images WHERE id=?", iid)
        if not i:
            raise HTTPException(404, "Billedet findes ikke")
        c.execute("UPDATE images SET sort=sort+1 WHERE filament_id=?", (i["filament_id"],))
        c.execute("UPDATE images SET sort=0 WHERE id=?", (iid,))
    return {"ok": True}


@app.delete("/api/images/{iid}")
def image_delete(iid: int):
    with tx() as c:
        i = one(c, "SELECT * FROM images WHERE id=?", iid)
        if i:
            if i.get("file"):
                _rm_img(i["file"])
            c.execute("DELETE FROM images WHERE id=?", (iid,))
    return {"ok": True}


@app.get("/img/{name}")
def img(name: str):
    p = os.path.join(IMG_DIR, os.path.basename(name))
    if not os.path.exists(p):
        raise HTTPException(404)
    return FileResponse(p, headers={"Cache-Control": "public, max-age=31536000, immutable"})


# ------------------------------------------------------------------ links (product pages, shops)
LINK_KINDS = {"product", "buy", "datasheet", "other"}


@app.post("/api/filaments/{fid}/links")
def link_add(fid: int, body: dict = Body(...)):
    url = str(body.get("url", "")).strip()
    if not re.match(r"^https?://", url):
        raise HTTPException(400, "Adressen skal starte med http:// eller https://")
    kind = body.get("kind") if body.get("kind") in LINK_KINDS else "buy"
    label = str(body.get("label") or "").strip() or re.sub(r"^https?://(www\.)?([^/]+).*", r"\2", url)
    price = clean_field("density", body.get("price"))
    with tx() as c:
        if not one(c, "SELECT id FROM filaments WHERE id=?", fid):
            raise HTTPException(404, "Filament findes ikke")
        same = one(c, "SELECT * FROM links WHERE filament_id=? AND rtrim(url,'/')=rtrim(?,'/')", fid, url)
    if same:   # the same page again (e.g. "Fetch details" run twice): no second copy – only a new price is taken
        if price is not None and same["price"] != price:
            link_update(same["id"], {"price": price, "currency": body.get("currency") or same["currency"], "_src": body.get("_src")})
        return {"id": same["id"], "learned": False, "existing": True}
    with tx() as c:
        cur = c.execute("INSERT INTO links(filament_id,kind,label,url,price,currency,created) VALUES(?,?,?,?,?,?,?)",
                        (fid, kind, label, url, price, _cur(body.get("currency")), now()))
        _fil_log(c, fid, "edit", body.get("_src") or "you", [{"k": "link", "new": label}] +
                 ([{"k": "price", "new": f"{price:g} {_cur(body.get('currency'))}"}] if price is not None else []))
        f = one(c, "SELECT brand, name FROM filaments WHERE id=?", fid)
    learned = False
    if kind in ("buy", "product") and f and f["brand"] and not any(m["brand"].lower() == f["brand"].lower() for m in catalog()["materials"]):
        try:
            learned = shops_learn(url, f["brand"], f"{f['brand']} {f['name']}")
        except Exception:  # noqa: BLE001
            learned = False
    return {"id": cur.lastrowid, "learned": learned}


@app.put("/api/links/{lid}")
def link_update(lid: int, body: dict = Body(...)):
    with tx() as c:
        l = one(c, "SELECT * FROM links WHERE id=?", lid)
        if not l:
            raise HTTPException(404, "Linket findes ikke")
        for k in ("kind", "label", "url", "currency"):
            if k in body:
                l[k] = str(body[k]).strip()
        if "price" in body:
            l["price"] = clean_field("density", body["price"])
        if l["kind"] not in LINK_KINDS:
            l["kind"] = "buy"
        was = one(c, "SELECT * FROM links WHERE id=?", lid)
        c.execute("UPDATE links SET kind=?,label=?,url=?,price=?,currency=? WHERE id=?",
                  (l["kind"], l["label"], l["url"], l["price"], l["currency"], lid))
        pr = lambda x: f"{x['price']:g} {x['currency'] or ''}".strip() if x.get("price") is not None else None
        ch = ([{"k": "price", "old": pr(was), "new": pr(l)}] if pr(was) != pr(l) else []) + \
             ([{"k": "link", "old": was["label"], "new": l["label"]}] if (was["url"], was["label"], was["kind"]) != (l["url"], l["label"], l["kind"]) else [])
        _fil_log(c, l["filament_id"], "edit", body.get("_src") or "you", ch)
    return {"ok": True}


@app.delete("/api/links/{lid}")
def link_delete(lid: int):
    with tx() as c:
        was = one(c, "SELECT * FROM links WHERE id=?", lid)
        c.execute("DELETE FROM links WHERE id=?", (lid,))
        if was:
            _fil_log(c, was["filament_id"], "edit", "you", [{"k": "link", "old": was["label"]}])
    return {"ok": True}


# ------------------------------------------------------------------ rooms and locations (Kontor > Reol A, hylde 2)
def _loc_extra(c, l):
    """'På gulv' can be several places in one room: then the note tells them apart (or the number if there is no note)."""
    d = _loc_dupe(c, l["name"], l.get("room_id"), l["id"], l.get("area_id"))
    if not d:
        return ""
    return (l.get("notes") or "").strip()[:40] or f"#{l['id']}"


def loc_label(c, lid):
    if not lid:
        return ""
    l = one(c, """SELECT l.id, l.name, l.notes, l.room_id, l.area_id, r.name room, a.name area FROM locations l LEFT JOIN rooms r ON r.id=l.room_id
                  LEFT JOIN areas a ON a.id=l.area_id WHERE l.id=?""", lid)
    if not l:
        return ""
    x = _loc_extra(c, l)
    name = f"{l['name']} ({x})" if x else l["name"]
    return " · ".join(v for v in (l.get("room"), l.get("area"), name) if v)


@app.get("/api/rooms")
def rooms():
    with tx() as c:
        return rows(c.execute("""SELECT r.*, COUNT(DISTINCT l.id) locations, COUNT(s.id) spools, COALESCE(SUM(s.remaining_g),0) grams
            FROM rooms r LEFT JOIN locations l ON l.room_id=r.id LEFT JOIN spools s ON s.location_id=l.id AND s.status='active'
            GROUP BY r.id ORDER BY r.name"""))


@app.post("/api/rooms")
def room_add(body: dict = Body(...)):
    name = str(body.get("name", "")).strip()
    if not name:
        raise HTTPException(400, "Navn mangler")
    with tx() as c:
        return {"id": c.execute("INSERT INTO rooms(name,notes) VALUES(?,?)", (name, body.get("notes", ""))).lastrowid}


@app.put("/api/rooms/{rid}")
def room_update(rid: int, body: dict = Body(...)):
    with tx() as c:
        c.execute("UPDATE rooms SET name=COALESCE(?,name), notes=COALESCE(?,notes) WHERE id=?", (body.get("name"), body.get("notes"), rid))
    return {"ok": True}


@app.delete("/api/rooms/{rid}")
def room_delete(rid: int):
    with tx() as c:
        c.execute("UPDATE locations SET room_id=NULL WHERE room_id=?", (rid,))
        c.execute("DELETE FROM rooms WHERE id=?", (rid,))
    return {"ok": True}


@app.get("/api/locations")
def locations():
    with tx() as c:
        out = rows(c.execute("""SELECT l.*, r.name room, a.name area, COUNT(s.id) spools, COALESCE(SUM(s.remaining_g),0) grams FROM locations l
            LEFT JOIN rooms r ON r.id=l.room_id LEFT JOIN areas a ON a.id=l.area_id
            LEFT JOIN spools s ON s.location_id=l.id AND s.status='active' GROUP BY l.id ORDER BY r.name IS NULL, r.name, a.name IS NOT NULL, a.name, l.name"""))
        for l in out:
            x = _loc_extra(c, l)
            l["same_name"] = bool(x)
            name = f"{l['name']} ({x})" if x else l["name"]
            l["label"] = " · ".join(v for v in (l.get("room"), l.get("area"), name) if v)
        return out


def _loc_dupe(c, name, room_id, not_id=0, area_id=None):
    """Another location with the same name (case and spaces ignored) in the same room and area?"""
    n = re.sub(r"\s+", " ", str(name or "")).strip().lower()
    for r in c.execute("SELECT id, name FROM locations WHERE COALESCE(room_id,0)=COALESCE(?,0) AND COALESCE(area_id,0)=COALESCE(?,0) AND id<>?",
                       (room_id or None, area_id or None, not_id)):
        if re.sub(r"\s+", " ", r["name"]).strip().lower() == n:
            return r
    return None


def _area_ok(c, aid, room_id):
    """An area only counts if it belongs to the location's room."""
    if not aid:
        return None
    a = one(c, "SELECT room_id FROM areas WHERE id=?", int(aid))
    return int(aid) if a and (a["room_id"] or None) == (int(room_id) if room_id else None) else None


@app.get("/api/areas")
def areas():
    with tx() as c:
        return rows(c.execute("""SELECT a.*, COUNT(DISTINCT l.id) locations, COUNT(s.id) spools, COALESCE(SUM(s.remaining_g),0) grams FROM areas a
            LEFT JOIN locations l ON l.area_id=a.id LEFT JOIN spools s ON s.location_id=l.id AND s.status='active' GROUP BY a.id ORDER BY a.name"""))


@app.post("/api/areas")
def area_add(body: dict = Body(...)):
    name = str(body.get("name", "")).strip()
    if not name or not body.get("room_id"):
        raise HTTPException(400, "Navn og rum mangler")
    with tx() as c:
        return {"id": c.execute("INSERT INTO areas(room_id,name,notes) VALUES(?,?,?)", (int(body["room_id"]), name, str(body.get("notes") or ""))).lastrowid}


@app.put("/api/areas/{aid}")
def area_update(aid: int, body: dict = Body(...)):
    with tx() as c:
        c.execute("UPDATE areas SET name=COALESCE(?,name), notes=COALESCE(?,notes) WHERE id=?",
                  (str(body["name"]).strip() if body.get("name") else None, body.get("notes"), aid))
    return {"ok": True}


@app.delete("/api/areas/{aid}")
def area_delete(aid: int):
    """The places stay in the room – they just aren't grouped under the area any more."""
    with tx() as c:
        c.execute("UPDATE locations SET area_id=NULL WHERE area_id=?", (aid,))
        c.execute("DELETE FROM areas WHERE id=?", (aid,))
    return {"ok": True}


@app.post("/api/locations")
def location_add(body: dict = Body(...)):
    name = str(body.get("name", "")).strip()
    if not name:
        raise HTTPException(400, "Navn mangler")
    with tx() as c:
        aid = _area_ok(c, body.get("area_id"), body.get("room_id"))
        return {"id": c.execute("INSERT INTO locations(name,notes,room_id,area_id) VALUES(?,?,?,?)",
                                (name, body.get("notes", ""), body.get("room_id") or None, aid)).lastrowid}


@app.put("/api/locations/{lid}")
def location_update(lid: int, body: dict = Body(...)):
    with tx() as c:
        c.execute("UPDATE locations SET name=COALESCE(?,name), notes=COALESCE(?,notes), wled_url=COALESCE(?,wled_url) WHERE id=?",
                  (body.get("name"), body.get("notes"), body.get("wled_url"), lid))
        if "room_id" in body:
            c.execute("UPDATE locations SET room_id=? WHERE id=?", (body.get("room_id") or None, lid))
        if "area_id" in body or "room_id" in body:
            rid = one(c, "SELECT room_id FROM locations WHERE id=?", lid)["room_id"]
            c.execute("UPDATE locations SET area_id=? WHERE id=?", (_area_ok(c, body.get("area_id"), rid), lid))
    return {"ok": True}


@app.delete("/api/locations/{lid}")
def location_delete(lid: int):
    with tx() as c:
        c.execute("UPDATE spools SET location_id=NULL WHERE location_id=?", (lid,))
        c.execute("DELETE FROM locations WHERE id=?", (lid,))
    return {"ok": True}


# ------------------------------------------------------------------ spools
def _full_pct(c, sid, remaining, nominal):
    """How full a spool is, in % of a full spool."""
    full = _full_g(c, sid, nominal)
    return round(100 * (remaining or 0) / full) if full else None


def _full_g(c, sid, nominal):
    """What this spool holds when full (g)."""
    own = c.execute("SELECT full_g FROM spools WHERE id=?", (sid,)).fetchone()
    if own and own[0]:
        return own[0]                                      # set by hand: "Spool size" in Edit spool
    start = c.execute("SELECT remaining_g FROM events WHERE spool_id=? AND kind='create' ORDER BY ts LIMIT 1", (sid,)).fetchone()
    # amount corrected by hand before anything was used, weighed or printed: the start weight was wrong (e.g. an import
    # guessed 1 kg for a 500 g spool) – the corrected amount is what it held when full
    ev = rows(c.execute("SELECT kind, remaining_g FROM events WHERE spool_id=? ORDER BY ts, id", (sid,)))
    for e in ev[1:]:
        if e["kind"] in ("use", "print", "weigh"):
            break
        if e["kind"] == "adjust" and e["remaining_g"]:
            start = (e["remaining_g"],)
    st, nom = ((start[0] or 0) if start else 0), (nominal or 0)
    ext = c.execute("SELECT ext_id FROM spools WHERE id=?", (sid,)).fetchone()
    maker = bool(ext and str(ext[0] or "").startswith("prusament:"))
    # a spool whose start weight the maker gave (Prusament's QR: 1047 g) is full at that weight, whatever package the filament names;
    # otherwise the label weight – or the start weight if it came in heavier. A part-used spool added by hand (400 g of 1 kg) stays 40 %
    return st if st and (maker or st > nom) else (nom or st)


def spool_out(c, s):
    s = dict(s)
    s["code"] = spool_code(s["id"])
    f = one(c, "SELECT id,brand,name,type,color,nominal_g,empty_g,low_g FROM filaments WHERE id=?", s["filament_id"])
    s["filament"] = f
    s["location"] = loc_label(c, s.get("location_id"))
    s["empty_eff"] = s["empty_g"] if s.get("empty_g") is not None else (f or {}).get("empty_g")
    nom = (f or {}).get("nominal_g") or 0
    s["full_g"] = _full_g(c, s["id"], nom) or None
    s["pct"] = round(100 * (s["remaining_g"] or 0) / s["full_g"]) if s["full_g"] else None
    # the spool's NFC tag: written by this app, from the factory (e.g. Prusament made from Oct 2025), none – or not known yet
    s["nfc_state"] = s.get("nfc") or ("app" if s.get("nfc_uid") else "")
    return s


@app.get("/api/spools")
def spools(status: str = "active", location_id: int | None = None, type: str = ""):
    with tx() as c:
        sql = "SELECT s.* FROM spools s JOIN filaments f ON f.id=s.filament_id WHERE 1=1"
        a = []
        if status != "all":
            sql += " AND s.status=?"; a.append(status)
        if location_id:
            sql += " AND s.location_id=?"; a.append(location_id)
        if type:
            sql += " AND f.type=?"; a.append(type)
        sql += " ORDER BY f.type, f.brand, f.name, s.id"
        return [spool_out(c, s) for s in c.execute(sql, a).fetchall()]


# ------------------------------------------------------------------ OpenPrintTag: the bytes for a blank NFC tag (ICODE SLIX2) for one spool
def _opt_salt(c):
    v = _meta(c, "opt_salt")
    if not v:
        v = _secrets.token_hex(8)
        _set_meta(c, "opt_salt", v)
    return v


def _opt_image(sid):
    import opt_tag
    with tx() as c:
        s = one(c, "SELECT * FROM spools WHERE id=?", sid)
        if not s:
            raise HTTPException(404, "Rullen findes ikke")
        f = one(c, "SELECT * FROM filaments WHERE id=?", s["filament_id"])
        salt = _opt_salt(c)
        full = _full_g(c, s["id"], f.get("nominal_g")) if f else None
    if f and full:
        # the tag: the package it is sold as (nominal – for a spool that came in with the maker's own weight, the nearest
        # standard size: 1047 g → 1000 g) and what THIS spool really held when full (actual); "used" counts from that
        nom = f.get("nominal_g") or 0
        if not nom or abs(nom - full) > 0.15 * full:
            nom = min((250, 500, 750, 1000, 2000, 2500, 3000, 5000, 8000), key=lambda x: abs(x - full))
        f = {**f, "nominal_g": nom}
        s = {**s, "full_g": full}
    return s, f, opt_tag.build(f, s, salt, code=spool_code(s["id"]))


# ------------------------------------------------------------------ the station (DYMO scale + NFC writer)
# Address and key are kept on the server (the key is never sent back to the browser, nor put in a backup).
def _station():
    with tx() as c:
        return {"url": (_meta(c, "station_url") or "").rstrip("/"), "key": _meta(c, "station_key") or ""}


def _st_call(path, body=None, timeout=8):
    st = _station()
    if not st["url"]:
        raise HTTPException(400, "Ingen station sat op – Indstillinger → Printere og udstyr → KOCH Spool-station")
    req = urllib.request.Request(st["url"] + path, data=json.dumps(body).encode() if body is not None else None,
                                 method="POST" if body is not None else "GET",
                                 headers={"X-Station-Key": st["key"], "Content-Type": "application/json", "User-Agent": APP_NAME,
                                          "X-App-Lang": ui_lang(),   # the station's own page follows the app's language
                                          "X-Station-Latest": str(_st_latest.get("v") or "")})   # … and shows whether it is the newest version
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise HTTPException(424, "Stationen afviser nøglen – ret den under Indstillinger → Printere og udstyr → KOCH Spool-station" if e.code == 401 else f"Stationen svarede HTTP {e.code}")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(424, f"Kunne ikke nå stationen på {st['url']} – er den tændt? ({e})")


@app.get("/api/station")
def station_get(fresh: bool = False):
    st = _station()
    out = {"configured": bool(st["url"]), "url": st["url"], "key_set": bool(st["key"])}
    if st["url"]:
        try:
            out["status"] = _st_call("/status", timeout=5)
        except HTTPException as e:
            out["error"] = e.detail
        out["latest"] = _station_latest(fresh)
    return out


_st_latest = {"t": 0, "v": None}


def _station_latest(fresh=False):
    """The newest station program's version on GitHub. Read from the newest commit on main (by its sha – the plain
    'main' address is cached by GitHub for minutes); looked up every 10 minutes, or right away when the page is (re)loaded."""
    age = time.time() - _st_latest["t"]
    if age > 600 or (fresh and age > 15):
        _st_latest["t"] = time.time()
        try:
            ref = "main"
            try:
                ref = _commits_feed()[0][0]
            except Exception:  # noqa: BLE001
                pass
            req = urllib.request.Request(f"https://raw.githubusercontent.com/{APP_REPO}/{ref}/station/koch_station.py",
                                         headers={"User-Agent": APP_NAME})
            with urllib.request.urlopen(req, timeout=6) as r:
                m = re.search(rb'^VERSION = "([^"]+)"', r.read(200000), re.M)
            _st_latest["v"] = m.group(1).decode() if m else None
        except Exception:  # noqa: BLE001
            pass
    return _st_latest["v"]


@app.post("/api/station/update")
def station_update():
    r = _st_call("/update", {}, timeout=8)
    if not r.get("ok"):
        raise HTTPException(424, r.get("error") or "Stationen kunne ikke opdatere")
    _st_latest["t"] = 0
    return {"ok": True}


@app.put("/api/station")
def station_put(body: dict = Body(...)):
    u = str(body.get("url") or "").strip().rstrip("/")
    if u and not re.match(r"^https?://[^\s/]+(:\d+)?$", u):
        raise HTTPException(400, "Skriv stationens adresse som http://192.168.1.60:8765")
    with tx() as c:
        _set_meta(c, "station_url", u)
        k = str(body.get("key") or "").strip()
        if k:
            _set_meta(c, "station_key", k[:100])
        elif not u:
            _set_meta(c, "station_key", "")
    applog("station", f"Stationen sat til {u or '(ingen)'}")
    return station_get()


@app.get("/api/station/scale")
def station_scale():
    return _st_call("/scale", timeout=4)


@app.post("/api/spools/{sid}/tag/write")
def spool_tag_write(sid: int):
    """Write this spool's OpenPrintTag on the tag lying on the station, check it, and remember the tag's UID on the spool."""
    import opt_tag
    s, f, img = _opt_image(sid)
    r = _st_call("/tag/write", {"data": img.hex()}, timeout=30)
    if not r.get("ok"):
        raise HTTPException(424, r.get("error") or "Stationen kunne ikke skrive tagget")
    uid = str(r.get("uid") or "").upper() or None
    with tx() as c:
        if uid:
            c.execute("UPDATE spools SET nfc_uid=NULL WHERE nfc_uid=? AND id<>?", (uid, sid))   # a tag re-used for another spool
            c.execute("UPDATE spools SET nfc_uid=?, nfc='app', nfc_info='', updated=? WHERE id=?", (uid, now(), sid))
        c.execute("INSERT INTO events(spool_id,ts,kind,note) VALUES(?,?,?,?)", (sid, now(), "tag", f"OpenPrintTag skrevet ({uid or 'ukendt UID'})"))
    applog("station", f"{spool_code(sid)}: OpenPrintTag skrevet på tag {uid}")
    return {"ok": True, "uid": uid, "code": spool_code(sid), "check": opt_tag.read(img)["errors"]}


@app.post("/api/spools/{sid}/tag/add-code")
def spool_tag_add_code(sid: int):
    """Put the K-number on the NFC tag lying on the station – in its free fields only, so a factory tag keeps all
    of the maker's data. Read, change, write, read back."""
    import opt_tag
    with tx() as c:
        sp = one(c, "SELECT * FROM spools WHERE id=?", sid)
    if not sp:
        raise HTTPException(404, "Rullen findes ikke")
    r = _st_call("/tag/read", {}, timeout=20)
    if not r.get("ok"):
        raise HTTPException(424, r.get("error") or "Stationen kunne ikke læse NFC-tagget")
    uid = str(r.get("uid") or "").upper()
    if sp.get("nfc_uid") and uid and sp["nfc_uid"] != uid:
        raise HTTPException(409, "~Det NFC-tag, der ligger på stationen, hører ikke til denne rulle")
    data = bytes.fromhex(r.get("data") or "")
    before = opt_tag.read(data)
    if not (before["main"].get("brand_name") or before["main"].get("material_name")):
        raise HTTPException(409, "~NFC-tagget har ingen data fra fabrikken – brug Skriv NFC-tag i stedet")
    if before.get("code") and before["code"] != spool_code(sid):
        raise HTTPException(409, f"~NFC-tagget har allerede et andet K-nummer ({before['code']})")
    try:
        img = opt_tag.add_code(data, spool_code(sid))
    except ValueError as e:
        raise HTTPException(409, "~" + str(e))
    w = _st_call("/tag/write", {"data": img.hex()}, timeout=30)
    if not w.get("ok"):
        raise HTTPException(424, w.get("error") or "~Stationen kunne ikke skrive NFC-tagget (det kan være låst fra fabrikken)")
    back = _st_call("/tag/read", {}, timeout=20)
    after = opt_tag.read(bytes.fromhex(back.get("data") or "")) if back.get("ok") else {}
    if after.get("code") != spool_code(sid):
        raise HTTPException(424, "~K-nummeret kunne ikke læses tilbage fra NFC-tagget – det kan være låst fra fabrikken")
    with tx() as c:
        if uid:
            c.execute("UPDATE spools SET nfc_uid=NULL WHERE nfc_uid=? AND id<>?", (uid, sid))
            c.execute("UPDATE spools SET nfc_uid=?, updated=? WHERE id=?", (uid, now(), sid))
        c.execute("UPDATE spools SET nfc_k=1 WHERE id=?", (sid,))
        c.execute("INSERT INTO events(spool_id,ts,kind,note) VALUES(?,?,?,?)", (sid, now(), "tag", f"K-nummer skrevet på NFC-tagget fra fabrikken ({uid or 'ukendt UID'})"))
    applog("station", f"{spool_code(sid)}: K-nummer skrevet i de frie felter på NFC-tag {uid}")
    return {"ok": True, "uid": uid, "code": spool_code(sid), "main": after.get("main", {}), "aux": after.get("aux", {}), "tag_code": after.get("code")}


@app.post("/api/spools/{sid}/nfc")
def spool_nfc(sid: int, body: dict = Body(...)):
    """Which NFC tag the spool has: {"state": "factory" | "none" | "", "uid": the tag's id when read on the station}."""
    st = str(body.get("state") or "")
    if st not in ("factory", "none", "", "app"):
        raise HTTPException(400, "Ukendt tag-tilstand")
    uid = str(body.get("uid") or "").upper()[:40]
    with tx() as c:
        if not one(c, "SELECT id FROM spools WHERE id=?", sid):
            raise HTTPException(404, "Rullen findes ikke")
        if uid:
            c.execute("UPDATE spools SET nfc_uid=NULL WHERE nfc_uid=? AND id<>?", (uid, sid))
            c.execute("UPDATE spools SET nfc_uid=? WHERE id=?", (uid, sid))
        c.execute("UPDATE spools SET nfc=?, nfc_info=?, updated=? WHERE id=?", (st, str(body.get("info") or "")[:200], now(), sid))
        return spool_out(c, c.execute("SELECT * FROM spools WHERE id=?", (sid,)).fetchone())


@app.post("/api/spools/{sid}/nfc/check")
def spool_nfc_check(sid: int):
    """A Prusament spool whose tag is not known yet: look its QR code up at Prusa once and set it from the production date."""
    with tx() as c:
        sp = one(c, "SELECT * FROM spools WHERE id=?", sid)
    if not sp:
        raise HTTPException(404, "Rullen findes ikke")
    ext = sp.get("ext_id") or ""
    if (sp.get("nfc") or sp.get("nfc_uid")) or not ext.startswith("prusament:"):
        with tx() as c:
            return spool_out(c, c.execute("SELECT * FROM spools WHERE id=?", (sid,)).fetchone())
    pr = _prusament_lookup(ext.split(":", 1)[1])
    nfc, info = _prusament_nfc(pr.get("made"))
    with tx() as c:
        if nfc:
            c.execute("UPDATE spools SET nfc=?, nfc_info=? WHERE id=? AND COALESCE(nfc,'')=''", (nfc, info, sid))
        return spool_out(c, c.execute("SELECT * FROM spools WHERE id=?", (sid,)).fetchone())


@app.post("/api/station/tag/read")
def station_tag_read():
    """Read the tag lying on the station and find the spool: by our K-number on it, its instance id, or the tag's UID."""
    import opt_tag
    r = _st_call("/tag/read", {}, timeout=20)
    if not r.get("ok"):
        raise HTTPException(424, r.get("error") or "Stationen kunne ikke læse tagget")
    uid = str(r.get("uid") or "").upper()
    info = opt_tag.read(bytes.fromhex(r.get("data") or ""))
    sid = None
    with tx() as c:
        code = info.get("code") or ""
        if re.match(r"^K\d+$", code):
            sid = int(code[1:]) if one(c, "SELECT id FROM spools WHERE id=?", int(code[1:])) else None
        if not sid and info["main"].get("instance_uuid"):
            salt = _opt_salt(c)
            for x in rows(c.execute("SELECT id FROM spools")):
                if opt_tag.instance_uuid(salt, x["id"]) == info["main"]["instance_uuid"]:
                    sid = x["id"]
                    break
        if not sid and uid:
            hit = one(c, "SELECT id FROM spools WHERE nfc_uid=?", uid)
            sid = hit["id"] if hit else None
    if sid and info.get("code") == spool_code(sid):
        with tx() as c:
            c.execute("UPDATE spools SET nfc_k=1 WHERE id=?", (sid,))   # our K-number is on this tag
    return {"ok": True, "uid": uid, "spool_id": sid, "code": spool_code(sid) if sid else None, "main": info["main"],
            "aux": info["aux"], "errors": info["errors"], "tag_code": info.get("code")}


@app.get("/api/spools/{sid}/openprinttag")
def spool_opt(sid: int):
    """What would go on the tag, read back with Prusa's own reader – so it can be checked before writing."""
    import opt_tag
    s, f, img = _opt_image(sid)
    r = opt_tag.read(img)
    return {"code": spool_code(s["id"]), "tag_code": r["code"], "bytes": len(img), "main": r["main"], "aux": r["aux"], "errors": r["errors"],
            "warnings": r["warnings"], "material_type_known": bool(opt_tag.material_type(f.get("type")))}


@app.get("/api/spools/{sid}/openprinttag.bin")
def spool_opt_bin(sid: int):
    s, _, img = _opt_image(sid)
    return Response(img, media_type="application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="openprinttag-{spool_code(s["id"])}.bin"'})


@app.get("/api/spools/{sid}")
def spool(sid: int):
    with tx() as c:
        s = c.execute("SELECT * FROM spools WHERE id=?", (sid,)).fetchone()
        if not s:
            raise HTTPException(404, "Rullen findes ikke")
        out = spool_out(c, s)
        out["events"] = rows(c.execute("""SELECT e.*, j.name job_name FROM events e LEFT JOIN jobs j ON j.id=e.job_id
            WHERE spool_id=? ORDER BY ts DESC, e.id DESC LIMIT 200""", (sid,)))
        return out


def _log(c, sid, kind, delta, remaining, note="", job_id=None):
    c.execute("INSERT INTO events(spool_id,ts,kind,delta_g,remaining_g,note,job_id) VALUES(?,?,?,?,?,?,?)",
              (sid, now(), kind, delta, remaining, note, job_id))


def _set_remaining(c, sid, remaining, kind, note="", job_id=None, gross=None):
    s = one(c, "SELECT * FROM spools WHERE id=?", sid)
    if not s:
        raise HTTPException(404, "Rullen findes ikke")
    remaining = max(0.0, round(float(remaining), 1))
    delta = None if s["remaining_g"] is None else round(remaining - s["remaining_g"], 1)
    status = s["status"]
    if remaining < 1 and status == "active":
        status = "empty"
    elif remaining >= 1 and status == "empty":
        status = "active"
    c.execute("UPDATE spools SET remaining_g=?, gross_g=COALESCE(?,gross_g), status=?, updated=? WHERE id=?",
              (remaining, gross, status, now(), sid))
    _log(c, sid, kind, delta, remaining, note, job_id)


@app.post("/api/spools")
def spool_add(body: dict = Body(...)):
    fid = body.get("filament_id")
    n = max(1, min(50, int(body.get("count") or 1)))
    with tx() as c:
        f = one(c, "SELECT * FROM filaments WHERE id=?", fid)
        if not f:
            raise HTTPException(404, "Filament findes ikke")
        rem = clean_field("density", body.get("remaining_g"))
        if rem is None:
            rem = f.get("nominal_g") or 1000
        ids = []
        for _ in range(n):
            uid = (body.get("nfc_uid") or "").strip().upper() or None if n == 1 else None
            if uid and one(c, "SELECT id FROM spools WHERE nfc_uid=?", uid):
                raise HTTPException(409, "Det NFC-tag er allerede koblet til en anden rulle")
            nid = next_spool_id(c)
            _set_meta(c, "spool_hw", str(nid))
            cur = c.execute("""INSERT INTO spools(id,filament_id,location_id,nfc_uid,remaining_g,empty_g,status,opened_at,price,currency,notes,batch,created,updated)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (nid, fid, body.get("location_id") or None, uid, rem,
                clean_field("density", body.get("empty_g")), "active", body.get("opened_at") or None,
                clean_field("density", body.get("price")), _cur(body.get("currency")), body.get("notes", ""), str(body.get("batch") or "").strip()[:60], now(), now()))
            ids.append(cur.lastrowid)
            _log(c, cur.lastrowid, "create", None, rem, "Rulle oprettet")
            if body.get("label", True) and (_meta(c, "label_auto") or "1") == "1":
                c.execute("UPDATE spools SET label_q=1 WHERE id=?", (cur.lastrowid,))
        return {"ids": ids, "codes": [spool_code(i) for i in ids]}


@app.put("/api/spools/{sid}")
def spool_update(sid: int, body: dict = Body(...)):
    with tx() as c:
        s = one(c, "SELECT * FROM spools WHERE id=?", sid)
        if not s:
            raise HTTPException(404, "Rullen findes ikke")
        if "location_id" in body and (body["location_id"] or None) != s["location_id"]:
            _log(c, sid, "move", None, s["remaining_g"], f"Flyttet til {loc_label(c, body['location_id']) or '(ingen placering)'}")
        if body.get("filament_id") and int(body["filament_id"]) != s["filament_id"]:
            old = one(c, "SELECT brand, name FROM filaments WHERE id=?", s["filament_id"])
            _log(c, sid, "adjust", None, s["remaining_g"], f"Filament skiftet (før: {old['brand']} {old['name']})" if old else "Filament skiftet")
        if "dried_at" in body and body["dried_at"] and body["dried_at"] != s["dried_at"]:
            _log(c, sid, "dry", None, s["remaining_g"], "Tørret")
        upd = {}
        for k in ("location_id", "status", "opened_at", "dried_at", "notes", "filament_id", "slot", "batch"):
            if k in body:
                upd[k] = (str(body[k]).strip()[:60] if k == "batch" else body[k]) or (None if k not in ("notes", "batch") else "")
        for k in ("empty_g", "price"):
            if k in body:
                upd[k] = clean_field("density", body[k])
        if "currency" in body:
            upd["currency"] = _cur(body["currency"])
        if "led" in body:
            upd["led"] = clean_field("dry_temp", body["led"])
        if "nfc_uid" in body:
            uid = (body["nfc_uid"] or "").strip().upper() or None
            if uid and one(c, "SELECT id FROM spools WHERE nfc_uid=? AND id<>?", uid, sid):
                raise HTTPException(409, "Det NFC-tag er allerede koblet til en anden rulle")
            upd["nfc_uid"] = uid
        if upd:
            upd["updated"] = now()
            c.execute(f"UPDATE spools SET {','.join(k + '=?' for k in upd)} WHERE id=?", [*upd.values(), sid])
        if "full_g" in body:
            fg = clean_field("nominal_g", body["full_g"])
            f = one(c, "SELECT nominal_g FROM filaments WHERE id=(SELECT filament_id FROM spools WHERE id=?)", sid) or {}
            if fg and fg != _full_g(c, sid, f.get("nominal_g")):
                c.execute("UPDATE spools SET full_g=? WHERE id=?", (fg, sid))
                used = one(c, "SELECT id FROM events WHERE spool_id=? AND kind IN ('use','print','weigh') LIMIT 1", sid)
                if not used and "remaining_g" not in body:   # nothing taken from it yet: it is full at its real size
                    _set_remaining(c, sid, fg, "adjust", f"Rullens størrelse rettet til {fg:g} g")
        if "remaining_g" in body and body["remaining_g"] not in ("", None):
            _set_remaining(c, sid, clean_field("density", body["remaining_g"]), "adjust", "Rettet i hånden")
    return {"ok": True}


@app.delete("/api/spools/{sid}")
def spool_delete(sid: int):
    with tx() as c:
        c.execute("UPDATE job_lines SET spool_id=NULL WHERE spool_id=?", (sid,))
        c.execute("DELETE FROM spools WHERE id=?", (sid,))
    return {"ok": True}


def _packaging(c):
    """Weight of the packaging a spool may still be in when weighed (set once in the weigh dialog)."""
    return {"bag_g": float(_meta(c, "pack_bag_g") or 20), "box_g": float(_meta(c, "pack_box_g") or 130),
            "bag_set": _meta(c, "pack_bag_g") is not None, "box_set": _meta(c, "pack_box_g") is not None}


def _weigh(c, sid, gross, bag=False, box=False):
    s = spool_out(c, c.execute("SELECT * FROM spools WHERE id=?", (sid,)).fetchone())
    if s["empty_eff"] is None:
        raise HTTPException(400, "Tom-vægten for spolen kendes ikke. Angiv den på filamentet eller rullen.")
    pk = _packaging(c)
    extra = (pk["bag_g"] if bag else 0) + (pk["box_g"] if box else 0)
    what = " og ".join(w for w, on in (("plastikpose", bag), ("papæske", box)) if on)
    _set_remaining(c, sid, gross - s["empty_eff"] - extra, "weigh",
                   f"Vejet: {gross:.0f} g brutto" + (f" i {what} (−{extra:.0f} g)" if what else ""), gross=gross)


# ------------------------------------------------------------------ lend a spool to someone: weigh it out, weigh it back
def _move_spool_id(c, a, b):
    """Give spool a the id b (b must be free) – history, print jobs, printers and print results follow along."""
    row = dict(one(c, "SELECT * FROM spools WHERE id=?", a))
    row["id"] = b
    c.execute("UPDATE spools SET nfc_uid=NULL WHERE id=?", (a,))       # the tag is unique – it moves with the spool
    c.execute(f"INSERT INTO spools({','.join(row)}) VALUES({','.join('?' * len(row))})", list(row.values()))
    for t in ("events", "job_lines", "mounted"):
        c.execute(f"UPDATE {t} SET spool_id=? WHERE spool_id=?", (b, a))
    for r in c.execute("SELECT id, spools FROM print_runs WHERE spools LIKE ?", (f"%{a}%",)).fetchall():
        try:
            sp = json.loads(r["spools"] or "[]")
        except ValueError:
            continue
        hit = False
        for x in sp:
            if isinstance(x, dict) and x.get("spool_id") == a:
                x["spool_id"] = b; hit = True
        if hit:
            c.execute("UPDATE print_runs SET spools=? WHERE id=?", (json.dumps(sp), r["id"]))
    c.execute("DELETE FROM spools WHERE id=?", (a,))


@app.post("/api/spools/{sid}/renumber")
def spool_renumber(sid: int, body: dict = Body(...)):
    """Change a spool's K-number, e.g. to take over the number written on the spool. If the number belongs to
    another spool, the two swap numbers (swap: true required)."""
    m = re.fullmatch(r"\s*(?:K|S-?)?0*(\d{1,6})\s*", str(body.get("to", "")), re.I)
    if not m or int(m.group(1)) < 1:
        raise HTTPException(400, "Skriv et nummer, fx K012")
    to = int(m.group(1))
    if to == sid:
        return {"id": sid, "code": spool_code(sid)}
    with tx() as c:
        if not one(c, "SELECT id FROM spools WHERE id=?", sid):
            raise HTTPException(404, "Rullen findes ikke")
        other = one(c, "SELECT id FROM spools WHERE id=?", to)
        if other and not body.get("swap"):
            raise HTTPException(409, f"{spool_code(to)} bruges allerede af en anden rulle")
        tmp = c.execute("SELECT COALESCE(MAX(id),0) FROM spools").fetchone()[0] + 1000000
        if other:
            _move_spool_id(c, to, tmp)
        _move_spool_id(c, sid, to)
        if other:
            _move_spool_id(c, tmp, sid)
        # the old number is never handed out again (it may be written on the spool); a jump to a high number doesn't move the counter
        # the counter stays where it is: numbers it handed out are never reused, and a hand-picked high number doesn't move it
        _set_meta(c, "spool_hw", str(int(_meta(c, "spool_hw") or c.execute("SELECT COALESCE(MAX(id),0) FROM spools WHERE id NOT IN (?,?)", (to, sid)).fetchone()[0])))
        now_ = now()
        c.execute("INSERT INTO events(spool_id,ts,kind,note) VALUES(?,?,?,?)", (to, now_, "renumber", f"Nummer ændret fra {spool_code(sid)} til {spool_code(to)}"))
        if other:
            c.execute("INSERT INTO events(spool_id,ts,kind,note) VALUES(?,?,?,?)", (sid, now_, "renumber", f"Nummer byttet: var {spool_code(to)}, nu {spool_code(sid)}"))
    return {"id": to, "code": spool_code(to), "swapped": spool_code(sid) if other else None}


@app.get("/api/lend/names")
def lend_names():
    """Names to lend to: the people you share stock with, and whom you have lent to before (newest first)."""
    with tx() as c:
        past = [r["to_"] for r in c.execute("""SELECT TRIM(SUBSTR(note, LENGTH('Lånt ud til ')+1, INSTR(note || ' (', ' (') - LENGTH('Lånt ud til ')-1)) AS to_
                                               FROM events WHERE kind='lend' AND note LIKE 'Lånt ud til %' ORDER BY ts DESC LIMIT 200""")]
        now_ = [r["loan_to"] for r in c.execute("SELECT loan_to FROM spools WHERE loan_to<>''")]
    seen, out = set(), []
    for n in now_ + past:
        n = (n or "").strip()
        if n and n.lower() not in seen:
            seen.add(n.lower()); out.append(n)
    return {"names": out[:12]}


@app.post("/api/spools/{sid}/lend")
def spool_lend(sid: int, body: dict = Body(...)):
    """{"to": "Martin", "gross_g": 1123 (optional – weigh before it goes), "bag", "box"}"""
    to = str(body.get("to") or "").strip()[:60]
    if not to:
        raise HTTPException(400, "Skriv, hvem rullen lånes ud til")
    with tx() as c:
        if not one(c, "SELECT id FROM spools WHERE id=?", sid):
            raise HTTPException(404, "Rullen findes ikke")
        gross = clean_field("density", body.get("gross_g"))
        if gross is not None:
            _weigh(c, sid, gross, bool(body.get("bag")), bool(body.get("box")))
        s = one(c, "SELECT remaining_g FROM spools WHERE id=?", sid)
        c.execute("UPDATE spools SET loan_to=?, loan_since=?, loan_out_g=? WHERE id=?", (to, now(), s["remaining_g"], sid))
        c.execute("DELETE FROM mounted WHERE spool_id=?", (sid,))
        _log(c, sid, "lend", None, s["remaining_g"], f"Lånt ud til {to}" + (f" ({s['remaining_g']:.0f} g)" if s["remaining_g"] is not None else ""))
        return spool_out(c, c.execute("SELECT * FROM spools WHERE id=?", (sid,)).fetchone())


@app.post("/api/spools/{sid}/return")
def spool_return(sid: int, body: dict = Body(...)):
    """The spool is back: weigh it (gross_g) and the difference is what the borrower used."""
    with tx() as c:
        s = one(c, "SELECT * FROM spools WHERE id=?", sid)
        if not s:
            raise HTTPException(404, "Rullen findes ikke")
        if not s.get("loan_to"):
            raise HTTPException(400, "Rullen er ikke lånt ud")
        gross = clean_field("density", body.get("gross_g"))
        if gross is not None:
            _weigh(c, sid, gross, bool(body.get("bag")), bool(body.get("box")))
        now_g = one(c, "SELECT remaining_g FROM spools WHERE id=?", sid)["remaining_g"]
        used = (s["loan_out_g"] - now_g) if (s.get("loan_out_g") is not None and now_g is not None and gross is not None) else None
        c.execute("UPDATE spools SET loan_to='', loan_since=NULL, loan_out_g=NULL WHERE id=?", (sid,))
        _log(c, sid, "lend", None, now_g, f"Tilbage fra {s['loan_to']}" + (f" – brugte {used:.0f} g" if used is not None else " (ikke vejet)"))
        out = spool_out(c, c.execute("SELECT * FROM spools WHERE id=?", (sid,)).fetchone())
        out["borrower_used_g"] = round(used) if used is not None else None
        return out


@app.post("/api/spools/{sid}/weigh")
def spool_weigh(sid: int, body: dict = Body(...)):
    gross = clean_field("density", body.get("gross_g"))
    if gross is None:
        raise HTTPException(400, "Vægt mangler")
    with tx() as c:
        _weigh(c, sid, gross, bool(body.get("bag")), bool(body.get("box")))
        return spool_out(c, c.execute("SELECT * FROM spools WHERE id=?", (sid,)).fetchone())


@app.get("/api/packaging")
def packaging_get():
    with tx() as c:
        return _packaging(c)


@app.put("/api/packaging")
def packaging_put(body: dict = Body(...)):
    """{"bag_g": 20, "box_g": 130} – weigh an empty bag and an empty box once and put the numbers here."""
    with tx() as c:
        for k, key in (("bag_g", "pack_bag_g"), ("box_g", "pack_box_g")):
            v = clean_field("density", body.get(k))
            if v is not None:
                _set_meta(c, key, str(v))
        return _packaging(c)


@app.post("/api/spools/{sid}/use")
def spool_use(sid: int, body: dict = Body(...)):
    g = clean_field("density", body.get("grams"))
    if not g:
        raise HTTPException(400, "Antal gram mangler")
    with tx() as c:
        s = one(c, "SELECT remaining_g FROM spools WHERE id=?", sid)
        if not s:
            raise HTTPException(404, "Rullen findes ikke")
        _set_remaining(c, sid, (s["remaining_g"] or 0) - g, "use", body.get("note") or f"Brugt {g:.0f} g")
    return {"ok": True}


@app.post("/api/spools/{sid}/find")
def spool_find(sid: int, body: dict = Body(default={})):
    """Light the LED at the spool's place (WLED controller set on the location). Off again with {"off": true}."""
    with tx() as c:
        s = one(c, "SELECT * FROM spools WHERE id=?", sid)
        loc = one(c, "SELECT * FROM locations WHERE id=?", s["location_id"]) if s and s.get("location_id") else None
    if not s:
        raise HTTPException(404, "Rullen findes ikke")
    if not loc or not loc.get("wled_url") or s.get("led") is None:
        raise HTTPException(400, "Rullens placering har ingen LED-styring (WLED), eller rullen har intet LED-nummer")
    i = int(s["led"])
    state = {"on": True, "bri": 255, "seg": [{"id": 0, "i": [0, 300, "000000", i, "FF6A00"]}]} if not body.get("off") else {"seg": [{"id": 0, "i": [0, 300, "000000"]}]}
    try:
        req = urllib.request.Request(loc["wled_url"].rstrip("/") + "/json/state", data=json.dumps(state).encode(),
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=5).read()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Kunne ikke nå LED-styringen: {e}")
    return {"ok": True}


# ------------------------------------------------------------------ station (NFC reader + scale) and lookup
@app.post("/api/station/scan")
def station_scan(body: dict = Body(...)):
    """For the NFC/scale station: {"nfc_uid": "...", "gross_g": 1234}. Weighs the spool when a weight is sent."""
    uid = str(body.get("nfc_uid") or "").strip().upper()
    gross = clean_field("density", body.get("gross_g"))
    with tx() as c:
        s = one(c, "SELECT id FROM spools WHERE nfc_uid=?", uid) if uid else None
        if not s and body.get("spool_id"):
            s = one(c, "SELECT id FROM spools WHERE id=?", int(body["spool_id"]))
        if not s:
            return JSONResponse({"unknown_tag": True, "nfc_uid": uid}, status_code=404)
        if gross is not None:
            _weigh(c, s["id"], gross, bool(body.get("bag")), bool(body.get("box")))
        return spool_out(c, c.execute("SELECT * FROM spools WHERE id=?", (s["id"],)).fetchone())


@app.get("/api/search")
def search_all(q: str = ""):
    """The search field at the top: spools, filaments, locations and the catalogue in one go – no page filters."""
    toks = [t for t in re.split(r"\s+", q.lower().strip()) if t]
    if not toks:
        return {"spools": [], "filaments": [], "locations": [], "catalog": {"total": 0, "items": []}, "runs": {"total": 0, "items": []}}
    hit = lambda txt: all(t in txt for t in toks)
    locs_ = {l["id"]: l for l in locations()}
    with tx() as c:
        fs = rows(c.execute("SELECT * FROM filaments"))
        fl = [f for f in fs if hit(f"{f['brand']} {f['name']} {f['type']} {f.get('gtin') or ''} {f.get('notes') or ''}".lower())]
        sp = []
        fby = {f["id"]: f for f in fs}
        for srow in c.execute("SELECT * FROM spools WHERE status<>'deleted' ORDER BY id"):
            f = fby.get(srow["filament_id"]) or {}
            l = locs_.get(srow["location_id"]) or {}
            txt = f"{spool_code(srow['id'])} {f.get('brand', '')} {f.get('name', '')} {f.get('type', '')} {l.get('label', '')} {srow['notes'] or ''} {srow['loan_to'] or ''} {srow['batch'] or ''}".lower()
            if hit(txt):
                sp.append(spool_out(c, srow))
        fl_out = [filament_out(c, c.execute("SELECT * FROM filaments WHERE id=?", (f["id"],)).fetchone()) for f in fl[:40]]
        # "In your stock": one entry per filament with its spools – a spool is a spool OF a filament, not a second hit.
        # A filament that matches shows all its active spools; a spool that matches on its own (place, notes, lender …)
        # brings its filament along with just the matching spools.
        by_f = {}
        for f in fl_out:
            by_f[f["id"]] = {"filament": f, "spools": [spool_out(c, r) for r in c.execute(
                "SELECT * FROM spools WHERE filament_id=? AND status='active' ORDER BY id", (f["id"],))]}
        for x in sp:
            e = by_f.get(x["filament_id"])
            if e is None:
                e = by_f[x["filament_id"]] = {"filament": filament_out(c, c.execute("SELECT * FROM filaments WHERE id=?", (x["filament_id"],)).fetchone()), "spools": []}
            if not any(y["id"] == x["id"] for y in e["spools"]):
                e["spools"].append(x)
        mine = {(f["brand"] or "").lower().strip() + "|" + (f["name"] or "").lower().strip() for f in fs} | {f.get("catalog_slug") for f in fs if f.get("catalog_slug")}
    lo = [l for l in locs_.values() if hit(f"{l.get('label', '')} {l.get('notes') or ''}".lower())]
    sp.sort(key=lambda x: (x.get("status") != "active", x["id"]))
    stock = sorted(by_f.values(), key=lambda e: (not e["spools"], (e["filament"].get("brand") or "").lower(), (e["filament"].get("name") or "").lower()))
    # the catalogue: only what you do not have already (the same filament would otherwise show twice)
    cat = catalog_search(q=q, limit=20)
    items = [m for m in cat["items"] if m.get("slug") not in mine and f"{(m.get('brand') or '').lower().strip()}|{(m.get('name') or '').lower().strip()}" not in mine]
    cat = {**cat, "total": max(0, cat["total"] - (len(cat["items"]) - len(items))), "items": items[:8]}
    with tx() as c:   # prints, found by file name, note, printer or the spools in them
        rr = _runs_match([_run_out(r) for r in c.execute("""SELECT r.*, p.name AS printer FROM print_runs r LEFT JOIN printers p ON p.id=r.printer_id
                                                            ORDER BY r.ts DESC LIMIT 1000""")], q)
    return {"stock": stock[:60], "spools": sp[:60], "filaments": fl_out, "locations": lo[:30], "catalog": cat, "runs": {"total": len(rr), "items": rr[:5]}}


def _foreign_spool(code, request):
    """A spool QR code (https://…/#/spool/29) made by another KOCH Spool app – a friend's label has K-numbers like ours,
    so it must not open our own spool with the same number. Returns the other app's host, or "" when it is ours."""
    m = re.match(r"(?i)https?://([^/#?\s]+)[^#]*#/spool/\d+", code or "")
    if not m:
        return ""
    host = m.group(1).lower().split(":")[0]
    own = {urllib.parse.urlparse(u).hostname or "" for u in (PUBLIC_URL, PUBLIC_URL_ENV, str(request.base_url)) if u}
    own |= {(_demo_conf().get("host") or "").lower(), "localhost", "127.0.0.1"}
    if request.headers.get("host"):
        own.add(request.headers["host"].split(":")[0].lower())
    return "" if host in {h.lower() for h in own if h} or re.fullmatch(r"(10|127|192\.168)\.[\d.]+", host) else host


@app.get("/api/lookup")
def lookup(code: str, request: Request):
    """What does this code point at? Spool code (K007, or S-0007 on older labels), NFC tag id, or GTIN/EAN from the box."""
    code = code.strip()
    other = _foreign_spool(code, request)
    if other:
        return {"kind": "foreign", "host": other, "url": code}
    with tx() as c:
        m = re.fullmatch(r"(?i)[sk]\s*-?\s*0*(\d+)", code) or re.search(r"#/spool/(\d+)", code)
        if m and one(c, "SELECT id FROM spools WHERE id=?", int(m.group(1))):
            return {"kind": "spool", "id": int(m.group(1))}
        s = one(c, "SELECT id FROM spools WHERE nfc_uid=?", code.upper())
        if s:
            return {"kind": "spool", "id": s["id"]}
        f = one(c, "SELECT id FROM filaments WHERE gtin=?", code)
        if f:
            return {"kind": "filament", "id": f["id"]}
    hit = catalog()["by_gtin"].get(code)
    if hit:
        return {"kind": "catalog", "slug": hit[0], "package": hit[1]}
    raise HTTPException(404, "Koden passer ikke til noget")


# ------------------------------------------------------------------ reading hand-written spool IDs (K012): examples of the handwriting
@app.get("/api/ocr/samples")
def ocr_samples():
    with tx() as c:
        items = [{"ch": r["ch"], "v": json.loads(r["vec"])} for r in c.execute("SELECT ch, vec FROM ocr_samples ORDER BY id DESC LIMIT 3000")]
        last = c.execute("SELECT ok FROM ocr_reads ORDER BY id DESC LIMIT 20").fetchall()
        return {"items": items, "reads": one(c, "SELECT COUNT(*) n FROM ocr_reads")["n"],
                "recent": len(last), "recent_ok": sum(r["ok"] for r in last)}


@app.post("/api/ocr/samples")
def ocr_learn(body: dict = Body(...)):
    """{"items": [{"ch": "K", "v": [256 numbers]}], "read": what OCR said, "answer": what it really says}"""
    with tx() as c:
        n = 0
        for it in (body.get("items") or [])[:200]:
            ch, v = str(it.get("ch", ""))[:1].upper(), it.get("v")
            if re.fullmatch(r"[K0-9]", ch) and isinstance(v, list) and len(v) == 256:
                c.execute("INSERT INTO ocr_samples(ch,vec,created) VALUES(?,?,?)", (ch, json.dumps([round(float(x), 2) for x in v]), now()))
                n += 1
        if body.get("answer"):
            c.execute("INSERT INTO ocr_reads(read,answer,ok,created) VALUES(?,?,?,?)",
                      (str(body.get("read", ""))[:20], str(body["answer"])[:20], int(str(body.get("read", "")).upper() == str(body["answer"]).upper()), now()))
        return {"saved": n}


# The practice sheet: A4 with four black corner squares (so a photo can be straightened) and a grid of boxes,
# one row per character. The geometry below is shared with the browser code in app.js (OCR_SHEET) – keep them equal.
OCR_SHEET = {"w": 210, "h": 297, "marker": 10, "markers": [[15, 15], [195, 15], [15, 282], [195, 282]],
             "x0": 36, "y0": 60, "cw": 7, "ch": 8, "cols": 20, "rows": "K0123456789K0123456789", "inset": 1.1}


@app.get("/ocr/sheet.pdf")
def ocr_sheet():
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    g = OCR_SHEET
    H = g["h"] * mm
    Y = lambda y: H - y * mm            # sheet coordinates are from the top-left corner, in mm
    buf = io.BytesIO()
    cv = canvas.Canvas(buf, pagesize=(g["w"] * mm, H))
    cv.setTitle(T("KOCH Spool – øveark til håndskrevne K-numre", "KOCH Spool – practice sheet for hand-written K-numbers"))
    cv.setFillColorRGB(0, 0, 0)
    for x, y in g["markers"]:
        h = g["marker"] / 2
        cv.rect((x - h) * mm, Y(y + h), g["marker"] * mm, g["marker"] * mm, stroke=0, fill=1)
    cv.setFont("Helvetica-Bold", 15)
    cv.drawString(26 * mm, Y(22), T("KOCH Spool – øveark til håndskrift", "KOCH Spool – handwriting practice sheet"))
    cv.setFont("Helvetica", 9)
    for i, t in enumerate(T(["Skriv tegnet til venstre i hvert felt – i samme størrelse og med samme tusch, som når du skriver K-numre på ruller.",
                             "Øverste halvdel fx med tynd tusch, nederste med tyk. Felter kan godt stå tomme. Skriv ikke uden for felterne.",
                             "Tag derefter et billede af hele arket, lige oppefra og med alle fire sorte hjørner med:",
                             "KOCH Spool → Scan → Øveark → Tag billede af arket."],
                            ["Write the character on the left in every box – in the same size and with the same marker as when you write K-numbers on spools.",
                             "Top half e.g. with a thin marker, bottom half with a thick one. Boxes may stay empty. Don't write outside the boxes.",
                             "Then take a picture of the whole sheet, straight from above and with all four black corners in it:",
                             "KOCH Spool → Scan → Practice sheet → Take a picture of the sheet."])):
        cv.drawString(26 * mm, Y(30 + i * 5), t)
    for r, chname in enumerate(g["rows"]):
        y = g["y0"] + r * g["ch"]
        cv.setFillColorRGB(0.55, 0.55, 0.55)
        cv.setFont("Helvetica-Bold", 9)
        cv.drawCentredString(31 * mm, Y(y + g["ch"] / 2 + 1.5), chname)
        if r in (0, 11):
            cv.setFont("Helvetica", 7)
            cv.drawString(190 * mm - 0, Y(y + g["ch"] / 2 + 1), "")
        cv.setStrokeColorRGB(0.72, 0.72, 0.72)
        cv.setLineWidth(0.6)
        for col in range(g["cols"]):
            x = g["x0"] + col * g["cw"]
            cv.roundRect((x + 0.4) * mm, Y(y + g["ch"] - 0.4), (g["cw"] - 0.8) * mm, (g["ch"] - 0.8) * mm, 0.6 * mm, stroke=1, fill=0)
    cv.setFillColorRGB(0.5, 0.5, 0.5)
    cv.setFont("Helvetica", 7)
    cv.drawString(26 * mm, Y(276), T("KOCH Spool Tracker · KOCH Engineering, Henrik J. Koch, Denmark · øveark v1", "KOCH Spool Tracker · KOCH Engineering, Henrik J. Koch, Denmark · practice sheet v1"))
    cv.showPage()
    cv.save()
    return Response(buf.getvalue(), media_type="application/pdf", headers={"Content-Disposition": 'inline; filename="koch-spool-oevelsesark.pdf"'})


@app.get("/api/ocr/sheet")
def ocr_sheet_geometry():
    return OCR_SHEET


# ------------------------------------------------------------------ scanning with the phone camera (EAN, QR)
def _prusament_id(code):
    m = (re.search(r"prusa\.io/s/([0-9a-fA-F]{6,})", code) or re.search(r"spoolId=([0-9a-fA-F]{6,})", code)
         or re.search(r"prusament\.com/spool/(\d+/[0-9a-fA-F]+)", code))
    return m.group(1) if m else None


PRUSAMENT_TAG_FROM = (2025, 10)      # every new Prusament spool made since October 2025 carries an OpenPrintTag (Prusa's help pages)


def _prusament_nfc(made):
    """("factory" | "none" | "", note) from the production date on the spool's prusament.com page."""
    t = str(made or "")
    m = re.search(r"(20\d\d)-(\d\d?)", t) or re.search(r"(\d\d?)[./](\d\d?)[./](20\d\d)", t)
    if not m:
        return "", ""
    y, mo = (int(m.group(1)), int(m.group(2))) if len(m.groups()) == 2 else (int(m.group(3)), int(m.group(2)))
    if (y, mo) >= PRUSAMENT_TAG_FROM:
        return "factory", t[:10]        # the note is the production date – the page words it in the user's language
    return "none", t[:10]


def _prusament_lookup(pid):
    """Fetch the spool's page on prusament.com and pull out what we can (name, weight, date)."""
    url = f"https://prusament.com/spool/{pid}/" if "/" in pid else f"https://prusament.com/spool/?spoolId={pid}"
    out = {"id": pid, "url": url}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": f"Mozilla/5.0 ({APP_NAME})"})
        html = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        out["error"] = f"Kunne ikke hente prusament.com: {e}"
        return out
    m = re.search(r"spoolData\s*=\s*'(\{.*?\})'\s*;", html, re.S) or re.search(r"spoolData\s*=\s*(\{.*?\})\s*;", html, re.S)
    data = {}
    if m:
        try:
            data = json.loads(m.group(1).encode().decode("unicode_escape") if "\\u" in m.group(1) else m.group(1))
        except Exception:  # noqa: BLE001
            data = {}
    out["raw"] = data
    name = None
    for k in ("name", "product_name", "title"):
        v = _find(data, k) if data else None
        if isinstance(v, str) and v.strip():
            name = v.strip()
            break
    if not name:
        t = re.search(r"<title>(.*?)</title>", html, re.S | re.I)
        h = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S | re.I)
        name = re.sub(r"<[^>]+>|\s+", " ", (h or t).group(1)).strip() if (h or t) else ""
        name = re.sub(r"\s*[|–-]\s*Prusament.*$", "", name, flags=re.I).strip()
    if re.search(r"not found|ikke fundet|spool detail page", name or "", re.I):
        out["error"] = "prusament.com kender ikke rullen – vælg filamentet i kataloget"
        name = ""
    # other names on the page: the <h1> and the spool picture's file name (…/26357_Prusament_PC_Blend_Light_Grey_900g.png)
    import html as _html
    names = []
    for h in re.findall(r"<h1[^>]*>(.*?)</h1>", html, re.S | re.I):
        t = _html.unescape(re.sub(r"<[^>]+>|\s+", " ", h)).strip()
        if t and "prusament" in t.lower() and not re.search(r"not found|detail page", t, re.I):
            names.append(t)
    fm = re.search(r"/\d+_(Prusament_[A-Za-z0-9_+-]+?)(?:_\d+g)?\.(?:png|jpe?g|webp)", html)
    if fm:
        names.append(fm.group(1).replace("_", " "))
    if name:
        names.append(name)
    out["names"] = list(dict.fromkeys(names))
    if out["names"] and not (name and "prusament" in name.lower()):
        name = out["names"][0]
    out["name"] = name
    img = re.search(r'<img[^>]+src=["\'](https?://[^"\']*factorify[^"\']+\.(?:png|jpe?g|webp))', html, re.I)
    if img and name:
        out["image"] = img.group(1)
    w = _find(data, "weight") if data else None
    try:
        out["weight_g"] = float(w) if w not in (None, "") else None
    except (TypeError, ValueError):
        out["weight_g"] = None
    for k in ("ean", "gtin"):
        v = _find(data, k) if data else None
        if v:
            out["gtin"] = str(v)
    d = _find(data, "manufacture_date", "date") if data else None
    if d:
        out["made"] = str(d)
        out["nfc"], out["nfc_info"] = _prusament_nfc(d)
    return out


def _prusament_exact(names):
    """The one catalog material a Prusament spool page names, trying each name found on the page."""
    def toks(x):
        return {t for t in re.split(r"[\W_]+", x.lower()) if t and not re.fullmatch(r"\d+(g|kg)?|nfc", t)}
    first = []
    for n in names:
        full = n if "prusament" in n.lower() else "Prusament " + n
        cands = _catalog_by_name(full)
        first = first or cands
        want = toks(full)
        same = [m for m in cands if toks(f"{m['brand']} {m['name']}") == want]
        if len(same) == 1:
            return same[0], first
    return None, first


def _catalog_by_name(name):
    toks = [t for t in re.split(r"\W+", name.lower()) if t]
    if not toks:
        return []
    hits = []
    for m in catalog()["materials"]:
        sc = sum(1 for t in toks if t in m["_s"])
        if sc >= max(2, len(toks) - 1):
            hits.append((sc, m))
    hits.sort(key=lambda x: (-x[0], len(x[1]["_s"])))
    return [cat_public(m) for _, m in hits[:5]]


@app.post("/api/scan/resolve")
def scan_resolve(request: Request, body: dict = Body(...)):
    """What did the camera see? Returns a spool, a filament, catalog candidates or a Prusament spool."""
    code = str(body.get("code", "")).strip()
    if not code:
        raise HTTPException(400, "Tom kode")
    other = _foreign_spool(code, request)
    if other:
        return {"kind": "foreign", "host": other, "url": code}
    with tx() as c:
        m = re.fullmatch(r"(?i)[sk]\s*-?\s*0*(\d+)", code) or re.search(r"#/spool/(\d+)", code)
        if m and one(c, "SELECT id FROM spools WHERE id=?", int(m.group(1))):
            return {"kind": "spool", "spool": spool_out(c, c.execute("SELECT * FROM spools WHERE id=?", (int(m.group(1)),)).fetchone())}
        pid = _prusament_id(code)
        if pid:
            ex = one(c, "SELECT * FROM spools WHERE ext_id=?", f"prusament:{pid}")
            if ex:
                return {"kind": "spool", "spool": spool_out(c, c.execute("SELECT * FROM spools WHERE id=?", (ex["id"],)).fetchone()), "known": True}
    if pid:
        pr = _prusament_lookup(pid)
        cands = []
        if pr.get("gtin") and catalog()["by_gtin"].get(pr["gtin"]):
            slug, pk = catalog()["by_gtin"][pr["gtin"]]
            cands = [dict(cat_public(catalog()["by_slug"][slug]), _package=pk)]
        exact = bool(cands)
        if not cands:
            hit, first = _prusament_exact(pr.get("names") or ([pr["name"]] if pr.get("name") else []))
            if hit:  # the QR code names exactly one catalog material – don't offer a list
                cands, exact = [hit], True
            elif first:
                cands = first
        return {"kind": "prusament", "prusament": {k: v for k, v in pr.items() if k != "raw"}, "candidates": cands, "exact": exact}
    digits = re.sub(r"\D", "", code)
    with tx() as c:
        if digits and len(digits) >= 8:
            f = one(c, "SELECT * FROM filaments WHERE gtin=?", digits)
            if f:
                return {"kind": "filament", "filament": filament_out(c, f)}
    hit = catalog()["by_gtin"].get(digits) if digits else None
    if hit:
        return {"kind": "catalog", "candidates": [dict(cat_public(catalog()["by_slug"][hit[0]]), _package=hit[1])]}
    if digits and len(digits) in (8, 12, 13, 14):
        return _ean_unknown(digits)
    return {"kind": "unknown", "code": code}


def _ean_online(digits):
    """Look a barcode up in a public product database (cached). Returns {"title", "brand", "images", "source"} or None."""
    key = f"ean:{digits}"
    with tx() as c:
        hit = _meta(c, key)
    if hit is not None:
        return json.loads(hit) or None
    found = None
    try:
        url = f"https://api.upcitemdb.com/prod/trial/lookup?upc={digits}"
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": APP_NAME, "Accept": "application/json"}), timeout=6) as r:
            d = json.loads(r.read())
        it = (d.get("items") or [None])[0]
        if it and it.get("title"):
            found = {"title": it["title"], "brand": it.get("brand") or "", "images": (it.get("images") or [])[:3], "source": "upcitemdb.com"}
    except Exception as e:  # noqa: BLE001
        applog("barcode", f"Online-opslag af {digits} fejlede: {e}", "warn")
        return None                      # not cached: try again next time
    applog("barcode", f"Online-opslag af {digits}: " + (f"fundet {found['title']}" if found else "intet fundet"))
    with tx() as c:
        _set_meta(c, key, json.dumps(found))
    return found


def _ean_unknown(digits):
    """An EAN that is neither yours nor in the catalogue: guess the brand from your own filaments with the same company prefix,
    look it up online, and suggest catalogue filaments – so the scan still ends in one tap."""
    brand = ""
    with tx() as c:
        for n in (9, 8, 7):
            r = one(c, "SELECT brand FROM filaments WHERE gtin LIKE ? AND brand<>'' GROUP BY brand ORDER BY COUNT(*) DESC LIMIT 1", digits[:n] + "%")
            if r:
                brand = r["brand"]
                break
    online = _ean_online(digits)
    words = " ".join(x for x in [(online or {}).get("brand") or brand, (online or {}).get("title") or ""] if x)
    guess = {"gtin": digits, "brand": (online or {}).get("brand") or brand}
    t = (online or {}).get("title") or ""
    m = re.search(r"\b(PLA\+?|PETG|PCTG|ABS|ASA|PC|PA\d*|TPU|TPE|PVA|BVOH|HIPS|PP)\b", t, re.I)
    if m:
        guess["type"] = m.group(1).upper()
    w = re.search(r"(\d+(?:[.,]\d+)?)\s*(kg|g)\b", t, re.I)
    if w:
        guess["nominal_g"] = round(float(w.group(1).replace(",", ".")) * (1000 if w.group(2).lower() == "kg" else 1))
    if t:
        name = re.sub(re.escape(guess.get("brand") or "@@"), "", t, flags=re.I)
        name = re.sub(r"\b\d+(?:[.,]\d+)?\s*(kg|g|mm)\b|\bfilament\b", "", name, flags=re.I)
        guess["name"] = re.sub(r"\s+", " ", name).strip(" -–,")[:80]
    cands = []
    if words:
        toks = [x for x in re.findall(r"[\w+]+", words.lower()) if len(x) > 1 and x not in ("filament", "mm", "kg", "1kg", "spool")]
        for n in range(len(toks), 0, -1):          # drop words from the end until something matches
            r = catalog_search(" ".join(toks[:n]), limit=8)
            if r.get("items"):
                cands = r["items"]
                break
    looking = shops_look_for(guess.get("brand"))
    applog("barcode", f"Ukendt stregkode {digits}: ikke i lager, katalog eller butikker" + (f" – mærke gættet: {brand}" if brand else "") + (f" – leder igen hos {', '.join(looking)}" if looking else ""))
    return {"kind": "unknown", "code": digits, "ean": True, "online": online, "brand_guess": brand, "guess": guess, "suggest": cands, "looking": looking}


@app.post("/api/scan/add")
def scan_add(body: dict = Body(...)):
    """Put a scanned spool where the user is: {filament_id | catalog_slug+package, location_id, remaining_g, ext_id}."""
    ext = body.get("ext_id") or None
    with tx() as c:
        if ext:
            ex = one(c, "SELECT id FROM spools WHERE ext_id=?", ext)
            if ex:
                c.execute("UPDATE spools SET location_id=COALESCE(?,location_id), updated=? WHERE id=?", (body.get("location_id") or None, now(), ex["id"]))
                _log(c, ex["id"], "move", None, None, f"Scannet ind på {loc_label(c, body.get('location_id')) or '(ingen placering)'}")
                return {"id": ex["id"], "code": spool_code(ex["id"]), "existing": True}
    fid = body.get("filament_id")
    if not fid:
        if not body.get("catalog_slug"):
            raise HTTPException(400, "Vælg et filament")
        # the catalogue package: the one the scan matched, else the one whose weight fits this spool (a 1 kg spool is not a 2 kg package)
        pkg = body.get("package")
        fid = filament_create({"catalog_slug": body["catalog_slug"], "from_catalog": True, "package": pkg,
                               "prefer_d": 1.75, "prefer_w": body.get("remaining_g") if pkg in (None, "") else None})["id"]
    with tx() as c:
        has_img = one(c, "SELECT id FROM images WHERE filament_id=?", fid)
    if not has_img and re.match(r"^https://[\w.-]*factorify\.cz/", body.get("image") or ""):
        try:
            _add_online_image(fid, body["image"])
        except Exception:  # noqa: BLE001
            pass
    # a Prusament spool already carries its own QR code, which the app knows – it needs no extra label
    r = spool_add({"filament_id": fid, "location_id": body.get("location_id") or None, "remaining_g": body.get("remaining_g"),
                   "label": not (ext or "").startswith("prusament:"),
                   "notes": body.get("notes", "")})
    sid = r["ids"][0]
    if ext:
        made = body.get("made")
        if ext.startswith("prusament:") and not made:   # the page that scanned did not send the date (e.g. an older page): look it up here
            try:
                made = _prusament_lookup(ext.split(":", 1)[1]).get("made")
            except Exception:  # noqa: BLE001
                made = None
        nfc, info = _prusament_nfc(made) if ext.startswith("prusament:") else ("", "")
        with tx() as c:
            c.execute("UPDATE spools SET ext_id=?, nfc=?, nfc_info=? WHERE id=?", (ext, nfc, info, sid))
    return {"id": sid, "code": spool_code(sid), "filament_id": fid}


# ------------------------------------------------------------------ printers
P_FIELDS = ["name", "model", "tools", "nozzle_d", "hardened", "max_nozzle", "max_bed", "enclosed", "filter", "diameter", "notes",
            "link_url", "link_auth", "link_user", "link_secret", "auto_config", "max_chamber", "connect_uuid"]


def _printer_public(p):
    p = dict(p)
    p["link_secret_set"] = bool(p.pop("link_secret", ""))
    try:
        p["link_info"] = json.loads(p.get("link_info") or "{}")
    except ValueError:
        p["link_info"] = {}
    return p


@app.get("/api/printers")
def printers():
    with tx() as c:
        return [_printer_public(p) for p in rows(c.execute("SELECT * FROM printers ORDER BY name"))]


@app.post("/api/printers")
def printer_add(body: dict = Body(...)):
    if not str(body.get("name", "")).strip():
        raise HTTPException(400, "Navn mangler")
    vals = {k: body[k] for k in P_FIELDS if k in body}
    if "diameter" in vals:
        vals["diameter"] = snap_diameter(vals["diameter"])
    if "link_url" in vals:
        vals["link_url"] = _norm_url(vals["link_url"])
    with tx() as c:
        return {"id": c.execute(f"INSERT INTO printers({','.join(vals)}) VALUES({','.join('?' * len(vals))})",
                                list(vals.values())).lastrowid}


@app.put("/api/printers/{pid}")
def printer_update(pid: int, body: dict = Body(...)):
    vals = {k: body[k] for k in P_FIELDS if k in body}
    if "diameter" in vals:
        vals["diameter"] = snap_diameter(vals["diameter"])
    if not vals.get("link_secret") and "link_secret" in vals and not body.get("clear_secret"):
        vals.pop("link_secret")          # empty field = keep the stored password/key
    if "link_url" in vals:
        vals["link_url"] = _norm_url(vals["link_url"])
    _status.pop(pid, None)
    _synced.pop(pid, None)
    if vals:
        with tx() as c:
            c.execute(f"UPDATE printers SET {','.join(k + '=?' for k in vals)} WHERE id=?", [*vals.values(), pid])
    return {"ok": True}


@app.delete("/api/printers/{pid}")
def printer_delete(pid: int):
    with tx() as c:
        c.execute("UPDATE jobs SET printer_id=NULL WHERE printer_id=?", (pid,))
        c.execute("DELETE FROM printers WHERE id=?", (pid,))
    return {"ok": True}


# ------------------------------------------------------------------ live printer status (PrusaLink, local network)
_status: dict = {}          # printer id -> last status
_finished: dict = {}        # printer id -> {"name", "ts", "grams"} for a print that just ended (kept in meta, survives updates)


def _save_finished():
    with tx() as c:
        c.execute("INSERT OR REPLACE INTO meta(k,v) VALUES('finished',?)", (json.dumps(_finished),))


def _load_finished():
    try:
        with tx() as c:
            r = one(c, "SELECT v FROM meta WHERE k='finished'")
        if r:
            _finished.update({int(k): v for k, v in json.loads(r["v"]).items()})
    except Exception:  # noqa: BLE001
        pass
STATE_DA = {"IDLE": "Klar", "READY": "Klar", "BUSY": "Optaget", "PRINTING": "Printer", "PAUSED": "Pause",
            "FINISHED": "Færdig", "STOPPED": "Stoppet", "ERROR": "Fejl", "ATTENTION": "Kræver opmærksomhed"}


def _norm_url(u):
    u = str(u or "").strip().rstrip("/")
    if u and not re.match(r"^https?://", u):
        u = "http://" + u
    return u


def _link_get(p, path):
    url = p["link_url"] + path
    if (p.get("link_auth") or "apikey") == "digest":
        pm = urllib.request.HTTPPasswordMgrWithDefaultRealm()
        pm.add_password(None, p["link_url"], p.get("link_user") or "maker", p.get("link_secret") or "")
        opener = urllib.request.build_opener(urllib.request.HTTPDigestAuthHandler(pm))
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
    else:
        opener = urllib.request.build_opener()
        req = urllib.request.Request(url, headers={"Accept": "application/json", "X-Api-Key": p.get("link_secret") or ""})
    with opener.open(req, timeout=5) as r:
        data = r.read()
        return json.loads(data) if data.strip() else {}


def _grams_from_meta(meta):
    """PrusaSlicer writes the filament weight into the file's metadata, e.g. 'filament used [g]': '12.34, 0, 3.2'."""
    keys = [k for k in (meta or {}) if "filament used" in k.lower() and "[g]" in k.lower()]
    keys.sort(key=lambda k: "per tool" not in k.lower())          # per tool (INDX) first, the total last
    for k in keys:
        v = meta[k]
        try:
            vals = v if isinstance(v, list) else str(v).replace(";", ",").split(",")
            out = [round(float(x), 1) for x in vals if str(x).strip()]
            if out:
                return out
        except (TypeError, ValueError):
            continue
    return None


def _find_tag(obj, path=""):
    """Anything in a PrusaLink reply that looks like spool/NFC data (keys with nfc, tag, spool, uid, remaining)."""
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            kp = f"{path}.{k}" if path else k
            if isinstance(v, (dict, list)):
                out.update(_find_tag(v, kp))
            elif re.search(r"nfc|tag|spool|uid|remaining|openprint|weight", k, re.I) and v not in (None, ""):
                out[kp] = v
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:16]):
            out.update(_find_tag(v, f"{path}[{i}]"))
    return out


def _auto_deduct(p, fin, prev):
    """A print ended: take the filament it used off the spools mounted in the printer – no button to press.
    A stopped print only used part of it: scale by how far it got."""
    grams = fin.get("grams") or []
    if not grams:
        return None
    share = 1.0
    if fin.get("stopped"):
        share = max(0.0, min(1.0, float(prev.get("progress") or 0) / 100))
    with tx() as c:
        m = {r["tool"]: r["spool_id"] for r in c.execute("SELECT tool, spool_id FROM mounted WHERE printer_id=?", (p["id"],))}
    lines = [{"tool": i + 1, "spool_id": m.get(i + 1), "grams": round(g * share, 1)} for i, g in enumerate(grams) if g]
    lines = [l for l in lines if l["spool_id"] and l["grams"]]
    if not lines:
        return None
    r = job_add({"name": fin.get("name") or "Print", "printer_id": p["id"], "status": "done", "lines": lines,
                 "notes": "Trukket automatisk, da printet sluttede" + (f" (stoppet ved {prev.get('progress')} %)" if fin.get("stopped") else "")})
    return r["id"]


# ------------------------------------------------------------------ print results (learning from your own prints)
def _snum(v):
    try:
        x = float(str(v).split(",")[0].strip().rstrip("%"))
        return round(x, 3)
    except (TypeError, ValueError):
        return None


def settings_from(meta, file_name=""):
    """The slicer settings that matter for the result, from PrusaSlicer's file metadata (and the file name as a fallback,
    e.g. 'Clamp_0.6n_0.2mm_PETG_COREONE_1h27m.bgcode')."""
    m = {str(k).lower(): v for k, v in (meta or {}).items()}
    get = lambda *ks: next((m[k] for k in ks if k in m and m[k] not in (None, "")), None)
    out = {
        "nozzle_temp": _snum(get("temperature", "nozzle_temperature", "first_layer_temperature")),
        "bed_temp": _snum(get("bed_temperature", "first_layer_bed_temperature")),
        "layer_height": _snum(get("layer_height")),
        "nozzle_d": _snum(get("nozzle_diameter")),
        "infill_pct": _snum(get("fill_density")),
        "supports": (str(get("support_material")) in ("1", "True", "true")) if get("support_material") is not None else None,
        "brim_mm": _snum(get("brim_width")),
        "material": (str(get("filament_type", "material")).split(";")[0].split(",")[0].strip() or None) if get("filament_type", "material") else None,
        "printer_model": get("printer_model"),
        "print_profile": get("print_settings_id"),
        "filament_profile": get("filament_settings_id"),
        "est_time_s": _snum(get("estimated_print_time", "estimated printing time (normal mode)")),
        "height_mm": _snum(get("max_layer_z", "total_height")),
    }
    fn = str(file_name or "")
    if out["nozzle_d"] is None and (mm_ := re.search(r"_(\d\.\d+)n_", fn)):
        out["nozzle_d"] = float(mm_.group(1))
    if out["layer_height"] is None and (mm_ := re.search(r"_(\d\.\d+)mm_", fn)):
        out["layer_height"] = float(mm_.group(1))
    return {k: v for k, v in out.items() if v is not None}


def _record_run(p, fin, prev):
    """Store a finished/stopped print with its settings and the spools that were in the printer, so it can be rated."""
    with tx() as c:
        sp = [{"tool": r["tool"], "spool_id": r["spool_id"], "filament_id": r["filament_id"], "brand": r["brand"], "name": r["name"], "type": r["type"]}
              for r in c.execute("""SELECT m.tool, m.spool_id, s.filament_id, f.brand, f.name, f.type FROM mounted m JOIN spools s ON s.id=m.spool_id
                                    JOIN filaments f ON f.id=s.filament_id WHERE m.printer_id=? ORDER BY m.tool""", (p["id"],))]
        meta = prev.get("meta") or {}
        rid = c.execute("""INSERT INTO print_runs(printer_id,ts,file,state,progress,duration_s,grams,settings,meta,spools,job_id)
                           VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                        (p["id"], now(), fin.get("name") or "", "stopped" if fin.get("stopped") else "done", prev.get("progress"),
                         prev.get("time_printing"), json.dumps(fin.get("grams") or []), json.dumps(settings_from(meta, fin.get("name"))),
                         json.dumps(meta)[:20000], json.dumps(sp), fin.get("job_id"))).lastrowid
    return rid


ISSUES = ["stringing", "warping", "adhesion", "layer_shift", "under_extrusion", "over_extrusion", "rough_surface", "supports", "blobs", "weak_layers", "failed"]


def _run_out(r):
    d = dict(r)
    for k in ("grams", "settings", "spools", "issues"):
        try:
            d[k] = json.loads(d.get(k) or ("{}" if k == "settings" else "[]"))
        except ValueError:
            d[k] = {} if k == "settings" else []
    for x in d["spools"]:
        if isinstance(x, dict) and x.get("spool_id"):
            x["code"] = spool_code(x["spool_id"])
    d.pop("meta", None)
    d["photo_src"] = f"/img/{d['photo']}" if d.get("photo") else ""
    return d


def _run_hay(r):
    """What a print is found by: file name, note, printer and the spools in it (K-number, brand, name, material)."""
    sp = " ".join(f"{x.get('code', '')} {x.get('brand', '')} {x.get('name', '')} {x.get('type', '')}" for x in r["spools"] if isinstance(x, dict))
    return re.sub(r"[^a-z0-9æøå]+", " ", f"{r.get('file', '')} {r.get('note', '')} {r.get('printer') or ''} {sp}".lower())


def _runs_match(rs, q):
    words = [w for w in re.sub(r"[^a-z0-9æøå]+", " ", (q or "").lower()).split() if w]
    return [r for r in rs if all(w in _run_hay(r) for w in words)] if words else rs


@app.get("/api/runs")
def runs_list(filament_id: int = 0, printer_id: int = 0, limit: int = 100):
    with tx() as c:
        rs = [_run_out(r) for r in c.execute("""SELECT r.*, p.name AS printer FROM print_runs r LEFT JOIN printers p ON p.id=r.printer_id
                                                ORDER BY r.ts DESC LIMIT ?""", (max(1, min(1000, limit * (5 if filament_id else 1))),))]
    if filament_id:
        rs = [r for r in rs if any(x.get("filament_id") == filament_id for x in r["spools"])][:limit]
    if printer_id:
        rs = [r for r in rs if r["printer_id"] == printer_id]
    return rs


@app.put("/api/runs/{rid}")
def run_update(rid: int, body: dict = Body(...)):
    with tx() as c:
        if not one(c, "SELECT id FROM print_runs WHERE id=?", rid):
            raise HTTPException(404, "Printet findes ikke")
        if "rating" in body:
            v = body.get("rating")
            c.execute("UPDATE print_runs SET rating=? WHERE id=?", (None if v in (None, "", 0) else (1 if int(v) > 0 else -1), rid))
        if "issues" in body:
            c.execute("UPDATE print_runs SET issues=? WHERE id=?", (json.dumps([i for i in body.get("issues") or [] if i in ISSUES]), rid))
        if "note" in body:
            c.execute("UPDATE print_runs SET note=? WHERE id=?", (str(body.get("note") or "")[:500], rid))

        if "settings" in body and isinstance(body["settings"], dict):
            cur = json.loads(one(c, "SELECT settings FROM print_runs WHERE id=?", rid)["settings"] or "{}")
            for k, v in body["settings"].items():
                if k in ("nozzle_temp", "bed_temp", "layer_height", "nozzle_d", "infill_pct", "brim_mm", "speed_pct", "fan_pct"):
                    n = _snum(v)
                    if n is None:
                        cur.pop(k, None)
                    else:
                        cur[k] = n
            c.execute("UPDATE print_runs SET settings=? WHERE id=?", (json.dumps(cur), rid))
        out = _run_out(one(c, "SELECT r.*, p.name AS printer FROM print_runs r LEFT JOIN printers p ON p.id=r.printer_id WHERE r.id=?", rid))
    if "rating" in body and any(f.get("run_id") == rid for f in _finished.values()):
        for f in _finished.values():
            if f.get("run_id") == rid:
                f["rated"] = body.get("rating")
        _save_finished()
    return out


@app.post("/api/runs/{rid}/photo")
async def run_photo(rid: int, file: UploadFile = File(...)):
    data = await file.read()
    if len(data) > MAX_IMG:
        raise HTTPException(413, "Billedet er for stort (max 15 MB)")
    name = _store_image(data)
    with tx() as c:
        r = one(c, "SELECT photo FROM print_runs WHERE id=?", rid)
        if not r:
            raise HTTPException(404, "Printet findes ikke")
        if r["photo"]:
            _rm_img(r["photo"])
        c.execute("UPDATE print_runs SET photo=? WHERE id=?", (name, rid))
    return {"photo_src": f"/img/{name}"}


@app.delete("/api/runs/{rid}")
def run_delete(rid: int):
    with tx() as c:
        r = one(c, "SELECT photo FROM print_runs WHERE id=?", rid)
        if r and r["photo"]:
            _rm_img(r["photo"])
        c.execute("DELETE FROM print_runs WHERE id=?", (rid,))
    return {"ok": True}


# ------------------------------------------------------------------ sharing with others (open data on GitHub)
PROFILES_REPO = os.environ.get("PROFILES_REPO", "KOCH-Engineering/koch-spool-profiles")
_community = {"t": 0.0, "data": None}


def _share_payload(c, r):
    """The anonymous record for koch-spool-profiles: no file name, photo, note, spool numbers or addresses."""
    st = r["settings"]
    sp = sorted(r["spools"], key=lambda x: -((r["grams"] or [0] * 9)[x["tool"] - 1] if x["tool"] and x["tool"] - 1 < len(r["grams"] or []) else 0))
    if not sp:
        raise HTTPException(400, "Der sad ingen rulle i printeren – vælg rullen, før printet deles")
    f = one(c, "SELECT brand, name, type, color FROM filaments WHERE id=?", sp[0]["filament_id"])
    p = one(c, "SELECT model, nozzle_d, tools FROM printers WHERE id=?", r["printer_id"]) or {}
    if not f:
        raise HTTPException(404, "Filament findes ikke")
    if r["rating"] not in (1, -1):
        raise HTTPException(400, "Giv printet 👍 eller 👎, før det deles")
    rec = {"v": 1, "app": f"koch-spool {SHA[:7]}",
           "filament": {"brand": f["brand"], "name": f["name"], "type": f["type"], **({"color": f["color"]} if f.get("color") else {})},
           "printer": {"model": st.get("printer_model") or p.get("model") or "", "nozzle_d": st.get("nozzle_d") or p.get("nozzle_d"), "tools": p.get("tools") or 1},
           "settings": {k: st[k] for k in ("nozzle_temp", "bed_temp", "layer_height", "infill_pct", "brim_mm", "speed_pct", "fan_pct", "supports") if st.get(k) is not None},
           "result": {"rating": r["rating"], "issues": r["issues"], "state": r.get("state") or "done"},
           "print": {k: v for k, v in (("duration_s", r.get("duration_s")), ("grams", sum(g for g in (r["grams"] or []) if g) or None)) if v}}
    return rec


@app.get("/api/runs/{rid}/share")
def run_share(rid: int):
    import urllib.parse
    with tx() as c:
        r = one(c, "SELECT * FROM print_runs WHERE id=?", rid)
        if not r:
            raise HTTPException(404, "Printet findes ikke")
        r = _run_out(r)
        rec = _share_payload(c, r)
        c.execute("UPDATE print_runs SET shared=? WHERE id=?", (now(), rid))
    f = rec["filament"]
    title = f"Print result: {f['brand']} {f['name']} on {rec['printer']['model']} {rec['printer']['nozzle_d']} mm – {'good' if rec['result']['rating'] > 0 else 'bad'}"
    q = urllib.parse.urlencode({"template": "share-print.yml", "title": title, "data": json.dumps(rec, ensure_ascii=False, indent=1)})
    return {"record": rec, "url": f"https://github.com/{PROFILES_REPO}/issues/new?{q}"}


def community_index():
    """index.json from koch-spool-profiles (cached for an hour)."""
    if _community["data"] is None or time.time() - _community["t"] > 3600:
        try:
            url = f"https://raw.githubusercontent.com/{PROFILES_REPO}/main/index.json"
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "koch-spool"}), timeout=8) as res:
                _community["data"] = json.loads(res.read())
        except Exception as e:  # noqa: BLE001
            applog("community", f"Kunne ikke hente delte resultater fra GitHub: {e}", "warn")
            if _community["data"] is None:
                _community["data"] = {"groups": [], "error": True}
        _community["t"] = time.time()
    return _community["data"]


@app.put("/api/community/setting")
def community_setting(body: dict = Body(...)):
    with tx() as c:
        _set_meta(c, "community", "1" if body.get("on", True) else "0")
    return {"on": bool(body.get("on", True))}


@app.get("/api/community/setting")
def community_setting_get():
    with tx() as c:
        return {"on": _meta(c, "community") != "0"}


@app.get("/api/community")
def community(filament_id: int):
    with tx() as c:
        f = one(c, "SELECT brand, name, type FROM filaments WHERE id=?", filament_id)
        if not f:
            raise HTTPException(404, "Filament findes ikke")
        if _meta(c, "community") == "0":
            return {"off": True, "groups": []}
    n = lambda x: re.sub(r"\s+", " ", str(x or "")).strip().lower()
    idx = community_index()
    gs = [g for g in idx.get("groups", []) if n(g["filament"]["brand"]) == n(f["brand"]) and n(g["filament"]["name"]) == n(f["name"])]
    return {"groups": gs, "min": idx.get("min_contributors", 3), "generated": idx.get("generated"), "error": bool(idx.get("error")), "repo": PROFILES_REPO}


# ------------------------------------------------------------------ sharing: my own name and e-mail, as the others see them
import hmac as _hmac
import secrets as _secrets


@app.get("/api/me")
def me_get():
    with tx() as c:
        return {"name": _meta(c, "share_name") or "", "email": _meta(c, "share_email") or "", "label_name": _meta(c, "label_name") or ""}


@app.put("/api/me")
def me_put(body: dict = Body(...)):
    with tx() as c:
        if "name" in body:
            _set_meta(c, "share_name", str(body.get("name") or "").strip()[:60])
        if "email" in body:
            _set_meta(c, "share_email", str(body.get("email") or "").strip()[:120])
        if "label_name" in body:                # the short name on the labels – its own field, the sharing name can be long
            _set_meta(c, "label_name", str(body.get("label_name") or "").strip()[:24])
    return me_get()


def _share_items(c, counts, locations, rolls=False):
    """The stock as it is shared: filament (brand, name, material, colour) and grams – spool counts and places only when chosen,
    and (when chosen) each spool's K-number and grams left, so friends see their spools by number. Never prices."""
    items = []
    for f in rows(c.execute("SELECT id, brand, name, type, color FROM filaments ORDER BY type, brand, name")):
        sp = rows(c.execute("""SELECT s.id, s.remaining_g, l.name AS loc, r.name AS room FROM spools s LEFT JOIN locations l ON l.id=s.location_id
                               LEFT JOIN rooms r ON r.id=l.room_id WHERE s.filament_id=? AND s.status='active'""", (f["id"],)))
        if not sp:
            continue
        it = {"brand": f["brand"], "name": f["name"], "type": f["type"], "color": f["color"], "grams": round(sum(x["remaining_g"] or 0 for x in sp))}
        if counts:
            it["spools"] = len(sp)
        if locations:
            it["locations"] = sorted({" · ".join(v for v in (x["room"], x["loc"]) if v) for x in sp if x["loc"]})
        if rolls:
            it["ks"] = [{"k": spool_code(x["id"]), "g": round(x["remaining_g"]) if x["remaining_g"] is not None else None} for x in sp]
        items.append(it)
    return items


def _clean_ks(ks):
    out = []
    for x in (ks if isinstance(ks, list) else [])[:200]:
        if isinstance(x, dict) and re.fullmatch(r"[A-Z]\d{1,6}", str(x.get("k") or "")):
            g = x.get("g")
            out.append({"k": str(x["k"]), "g": round(float(g)) if isinstance(g, (int, float)) else None})
    return out


def _clean_items(raw):
    out = []
    for it in (raw or [])[:5000]:
        if not isinstance(it, dict):
            continue
        d = {k: it.get(k) for k in ("brand", "name", "type", "color", "grams", "spools", "locations") if it.get(k) is not None}
        if it.get("ks"):
            d["ks"] = _clean_ks(it["ks"])
        out.append(d)
    return out


# ------------------------------------------------------------------ the shared pool: one app is the host, the others only call OUT to it,
# so a member behind a router with no open ports (or no Cloudflare) can still share. Each member sends its own stock and gets the others'.
POOL_ABC = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"     # no 0/O, 1/I/L – read out loud or typed from a phone without mistakes
_pool_tries: dict = {}                          # ip -> recent join attempts (a short code must not be guessable)
_pool_lock = threading.Lock()


def _pool_migrate():
    with tx() as c:
        cols = [r[1] for r in c.execute("PRAGMA table_info(pool_invites)")]
        if "email" not in cols:
            c.execute("ALTER TABLE pool_invites ADD COLUMN email TEXT DEFAULT ''")
        if "sent" not in cols:
            c.execute("ALTER TABLE pool_invites ADD COLUMN sent REAL")


_pool_migrate()


def _pool_code():
    import secrets
    raw = "".join(secrets.choice(POOL_ABC) for _ in range(8))
    return f"{raw[:4]}-{raw[4:]}"


def _norm_code(code):
    c = re.sub(r"[^A-Z0-9]", "", str(code or "").upper()).replace("0", "O")
    return f"{c[:4]}-{c[4:]}" if len(c) == 8 else ""


def _pool_conf(c):
    return {"host": _meta(c, "pool_host") == "1", "title": _meta(c, "pool_title") or _meta(c, "share_name") or APP_NAME,
            "url": _meta(c, "pool_url") or "", "key": _meta(c, "pool_key") or "", "joined_title": _meta(c, "pool_joined_title") or "",
            "counts": (_meta(c, "pool_counts") or "1") == "1", "locations": _meta(c, "pool_locations") == "1",
            "rolls": (_meta(c, "pool_rolls") or "1") == "1",
            "last_ok": float(_meta(c, "pool_last_ok") or 0) or None, "last_err": _meta(c, "pool_last_err") or ""}


def _pool_link(request, code):
    return f"{base_url(request)}/api/shared/pool/{code}"


def _pool_others(c, skip_id=None):
    """Everyone in the pool as the host sees them: the host's own stock live, and each member's last sent stock."""
    cf = _pool_conf(c)
    out = [{"name": _meta(c, "share_name") or cf["title"], "host": True, "synced": now(), "items": _share_items(c, cf["counts"], cf["locations"], cf["rolls"])}]
    for m in rows(c.execute("SELECT * FROM pool_members ORDER BY name")):
        if m["id"] == skip_id:
            continue
        try:
            items = json.loads(m["items"] or "[]")
        except ValueError:
            items = []
        out.append({"id": m["id"], "name": m["name"], "synced": m["seen"], "items": items})
    return out


@app.get("/api/shared/pool/{code}")
def pool_invite_page(code: str, info: int = 0):
    """The invitation opened from the mail: one button that opens the receiver's own app, which asks "Share with …? Yes".
    With info=1 the receiver's app asks who is inviting – nothing of the stock is shown."""
    cd = _norm_code(code)
    with tx() as c:
        host = _meta(c, "pool_host") == "1"
        inv = one(c, "SELECT * FROM pool_invites WHERE code=?", cd) if cd and host else None
        who = _meta(c, "share_name") or APP_NAME
    ok = bool(inv and not inv["used"] and time.time() - (inv["created"] or 0) <= 7 * 86400)
    if info:
        return {"ok": ok, "from": who if ok else "", "used": bool(inv and inv["used"])}
    da = ui_lang() == "da"
    T = (lambda d_, e_: d_ if da else e_)
    import html as _h
    w = _h.escape(who)
    if not ok:
        body = f"<h2 style='margin:.6rem 0'>{T('Invitationen virker ikke længere', 'This invitation no longer works')}</h2><p>{T('Den er brugt, slettet eller over 7 dage gammel. Bed om en ny.', 'It has been used, deleted or is more than 7 days old. Ask for a new one.')}</p>"
    else:
        body = f"""<h2 style='margin:.6rem 0'>{T(f'{w} vil dele filamentlager med dig', f'{w} would like to share filament stock with you')}</h2>
<p>{T('I kommer til at se hinandens lager (filament og mængde – aldrig priser). Det sættes op med ét tryk i din egen KOCH Spool Tracker.', 'You will see each other’s stock (filament and amount – never prices). It is set up with one tap in your own KOCH Spool Tracker.')}</p>
<label style="display:block;font-size:.85rem;color:#5f6b7a;margin-top:1rem">{T('Adressen på din egen KOCH Spool Tracker', 'The address of your own KOCH Spool Tracker')}
<input id="a" style="display:block;width:100%;box-sizing:border-box;margin-top:.3rem;padding:.55rem .7rem;font:inherit;border:1px solid #cfd4da;border-radius:8px" autocomplete="url"></label>
<div style="font-size:.8rem;color:#5f6b7a;margin-top:.3rem">{T('Den adresse, du selv bruger derhjemme, fx http://192.168.1.20:8000. Den bruges kun af din egen browser til at hoppe over i din egen app – den sendes ikke videre, og der åbnes ikke noget ind til dig udefra. Din app ringer selv ud. Browseren husker adressen til næste gang.', 'The address you use at home, e.g. http://192.168.1.20:8000. Only your own browser uses it, to jump into your own app – it is not sent on, and nothing is opened up to you from outside. Your app calls out by itself. The browser remembers it for next time.')}</div>
<button id="g" style="margin-top:1rem;background:#e8590c;color:#fff;border:0;border-radius:8px;padding:.65rem 1.1rem;font:inherit;font-weight:600;cursor:pointer">{T('Åbn min app og del', 'Open my app and share')}</button>
<p style="font-size:.8rem;color:#5f6b7a;margin-top:1.2rem">{T('Har du ikke KOCH Spool Tracker endnu? Den er gratis:', 'No KOCH Spool Tracker yet? It is free:')} <a href="https://koch-engineering.github.io/koch-spool/docs/install/">{T('installation', 'install guide')}</a></p>
<script>
const a=document.getElementById("a");try{{a.value=localStorage.getItem("myKochSpool")||""}}catch(e){{}}
document.getElementById("g").onclick=()=>{{let v=a.value.trim().replace(/[/]+$/,"");if(!v){{a.focus();return}}if(!/^https?:[/][/]/i.test(v))v="http://"+v;
try{{localStorage.setItem("myKochSpool",v)}}catch(e){{}}location.href=v+"/#/join?i="+encodeURIComponent(location.origin+location.pathname)}};
</script>"""
    return HTMLResponse(f"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>KOCH Spool</title>
<body style="font-family:system-ui,sans-serif;background:#f4f5f7;color:#1f2933;display:grid;place-items:center;min-height:100vh;margin:0">
<div style="background:#fff;border:1px solid #e3e6ea;border-radius:12px;padding:1.4rem 1.6rem;max-width:30rem;line-height:1.5"><img src="/static/logo.svg?v={_SHA12}" alt="KOCH Spool" style="height:3rem">{body}</div></body>""")


@app.post("/api/shared/pool/join")
def pool_join(request: Request, body: dict = Body(...)):
    """A member joins with the short code from the invitation and gets a long key of its own. The code works once, for 7 days."""
    import secrets
    ip = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "?")
    t = time.time()
    with _pool_lock:
        hits = [x for x in _pool_tries.get(ip, []) if t - x < 3600]
        if len(hits) >= 10:
            raise HTTPException(429, "For mange forsøg – vent en time")
        _pool_tries[ip] = hits + [t]
    code, name = _norm_code(body.get("code")), str(body.get("name") or "").strip()[:60]
    with tx() as c:
        if _meta(c, "pool_host") != "1":
            raise HTTPException(404, "Der er ingen pool på denne adresse")
        inv = one(c, "SELECT * FROM pool_invites WHERE code=?", code) if code else None
        if not inv or inv["used"] or t - (inv["created"] or 0) > 7 * 86400:
            time.sleep(0.5)
            raise HTTPException(401, "Koden er ugyldig, brugt eller over 7 dage gammel – bed om en ny invitation")
        key = secrets.token_urlsafe(32)
        nm = inv["name"] or name or "Medlem"      # the name the host typed is the one in the host's lists
        c.execute("UPDATE pool_invites SET used=? WHERE code=?", (t, code))
        if inv["name"]:     # other open invitations to the same person are no longer needed
            c.execute("DELETE FROM pool_invites WHERE used IS NULL AND name=? AND code<>?", (inv["name"], code))
        c.execute("INSERT INTO pool_members(name, key, created, email) VALUES(?,?,?,?)", (nm, key, t, inv["email"] or ""))
        title = _pool_conf(c)["title"]
    applog("pool", f"{nm} gik med i poolen")
    return {"key": key, "pool": title}


def _pool_member(c, request):
    k = request.headers.get("x-pool-key") or ""
    m = next((x for x in rows(c.execute("SELECT * FROM pool_members")) if k and _hmac.compare_digest(x["key"], k)), None) if _meta(c, "pool_host") == "1" else None
    if not m:
        time.sleep(0.5)
        raise HTTPException(401, "Du er ikke (længere) med i poolen – bed om en ny invitation")
    return m


@app.post("/api/shared/pool/sync")
def pool_sync_in(request: Request, body: dict = Body(...)):
    """A member sends its own stock and gets everyone else's back."""
    with tx() as c:
        m = _pool_member(c, request)
        if "items" in body:
            items = _clean_items(body.get("items"))
            c.execute("UPDATE pool_members SET seen=?, items=?, generated=? WHERE id=?", (now(), json.dumps(items), str(body.get("hash") or "")[:64], m["id"]))
        else:   # "nothing changed since last time": keep the list, just note that they called
            c.execute("UPDATE pool_members SET seen=? WHERE id=?", (now(), m["id"]))
        # the member learns whether its last list arrived; if not (e.g. the host was restored from a backup) it sends it all again
        have = one(c, "SELECT generated FROM pool_members WHERE id=?", m["id"])["generated"] or ""
        return {"pool": _pool_conf(c)["title"], "have": have, "members": _pool_others(c, skip_id=m["id"])}


@app.post("/api/shared/pool/leave")
def pool_leave_in(request: Request):
    with tx() as c:
        m = _pool_member(c, request)
        c.execute("DELETE FROM pool_members WHERE id=?", (m["id"],))
    applog("pool", f"{m['name']} forlod poolen")
    return {"ok": True}


_pool_cache: dict = {}


def pool_sync_out(force=False):
    """As a member: send our stock to the host and keep what comes back. Called every 15 minutes and when the page is opened."""
    with tx() as c:
        cf = _pool_conf(c)
        if not cf["url"] or not cf["key"]:
            return None
        if not force and _pool_cache.get("t") and time.time() - _pool_cache["t"] < 300:
            return _pool_cache["data"]
        items = _share_items(c, cf["counts"], cf["locations"], cf["rolls"])
        import hashlib
        h = hashlib.sha256(json.dumps(items, sort_keys=True).encode()).hexdigest()[:32]
        # only the list when it changed since the host last got it – otherwise just its fingerprint (the call still fetches the others)
        payload = {"name": _meta(c, "share_name") or APP_NAME, "hash": h}
        if h != (_meta(c, "pool_sent_hash") or ""):
            payload["items"] = items
    req = urllib.request.Request(cf["url"].rstrip("/") + "/api/shared/pool/sync", data=json.dumps(payload).encode(), method="POST",
                                 headers={"User-Agent": "koch-spool", "Accept": "application/json", "Content-Type": "application/json", "X-Pool-Key": cf["key"]})
    err, data = "", None
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            raw, final = r.read(), r.geturl()
        if "cloudflareaccess.com" in final or raw.lstrip()[:1] == b"<":
            err = "Poolens vært ligger bag et login (fx Cloudflare Access). Værten skal lade /api/shared/ komme igennem uden login"
        else:
            d = json.loads(raw)
            data = {"pool": str(d.get("pool") or "")[:60], "synced": now(), "have": str(d.get("have") or ""),
                    "members": [{"name": str(m.get("name") or "")[:60], "host": bool(m.get("host")), "synced": m.get("synced"), "items": _clean_items(m.get("items"))}
                                for m in (d.get("members") or [])[:50] if isinstance(m, dict)]}
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read()).get("detail") or f"HTTP {e.code}"
        except Exception:  # noqa: BLE001
            err = f"HTTP {e.code}"
    except Exception as e:  # noqa: BLE001
        err = f"Kunne ikke nå {cf['url']}: {e}"
    with tx() as c:
        if data:
            _set_meta(c, "pool_last_ok", str(time.time()))
            _set_meta(c, "pool_last_err", "")
            _set_meta(c, "pool_joined_title", data["pool"])
            _set_meta(c, "pool_data", json.dumps(data))
            _set_meta(c, "pool_sent_hash", h if data.get("have") == h else "")
        else:
            _set_meta(c, "pool_last_err", err)
    if data:
        _pool_cache.update(t=time.time(), data=data)
    return data


def _pool_loop():
    while True:
        time.sleep(900)
        try:
            pool_sync_out(force=True)
        except Exception as e:  # noqa: BLE001
            print("pool sync:", e, flush=True)


threading.Thread(target=_pool_loop, daemon=True).start()


def _nfc_backfill():
    """Prusament spools whose tag is not known yet: look each up at Prusa once (a short while after start, then daily),
    so the NFC mark is right without anyone having to open the spool's page."""
    time.sleep(45)
    while True:
        try:
            with tx() as c:
                ids = [r[0] for r in c.execute("SELECT id FROM spools WHERE ext_id LIKE 'prusament:%' AND COALESCE(nfc,'')='' AND COALESCE(nfc_uid,'')='' AND status='active'").fetchall()]
            for sid in ids[:50]:
                try:
                    spool_nfc_check(sid)
                except Exception:  # noqa: BLE001
                    pass
                time.sleep(3)
        except Exception:  # noqa: BLE001
            pass
        time.sleep(86400)


if os.environ.get("SHOPS_AUTO", "1") != "0":   # off in tests and local runs (like the shop refresh)
    threading.Thread(target=_nfc_backfill, daemon=True).start()


@app.get("/api/pool")
def pool_get(request: Request):
    with tx() as c:
        cf = _pool_conf(c)
        out = {k: cf[k] for k in ("host", "title", "url", "joined_title", "counts", "locations", "rolls", "last_ok", "last_err")}
        out["member"] = bool(cf["url"] and cf["key"])
        if cf["host"]:
            def mail(m):     # the e-mail the invitation went to – kept on the person; older members: from their used invitation
                if m.get("email"):
                    return m["email"]
                r = one(c, "SELECT email FROM pool_invites WHERE used IS NOT NULL AND name=? AND email<>'' ORDER BY used DESC", m["name"])
                if r:
                    c.execute("UPDATE pool_members SET email=? WHERE id=?", (r["email"], m["id"]))
                return r["email"] if r else ""
            out["members"] = [{"id": m["id"], "name": m["name"], "email": mail(m), "seen": m["seen"], "created": m["created"]} for m in rows(c.execute("SELECT * FROM pool_members ORDER BY name"))]
            out["invites"] = [{"code": i["code"], "name": i["name"], "email": i["email"] or "", "created": i["created"], "sent": i["sent"], "link": _pool_link(request, i["code"])}
                              for i in rows(c.execute("SELECT * FROM pool_invites WHERE used IS NULL AND created>? ORDER BY created DESC", (time.time() - 7 * 86400,)))]
    return out


@app.put("/api/pool")
def pool_put(body: dict = Body(...)):
    with tx() as c:
        if "host" in body:
            if body["host"] and _meta(c, "pool_url"):
                raise HTTPException(400, "Din app er med i en anden pool – forlad den først")
            _set_meta(c, "pool_host", "1" if body["host"] else "")
        if "title" in body:
            _set_meta(c, "pool_title", str(body["title"] or "").strip()[:60])
        for k in ("counts", "locations", "rolls"):
            if k in body:
                _set_meta(c, f"pool_{k}", "1" if body[k] else "0")
    _pool_cache.clear()
    return {"ok": True}


@app.post("/api/pool/invite")
def pool_invite(request: Request, body: dict = Body(default={})):
    """Invite one person by name and e-mail. The inviting app becomes the one the others call (the host) by itself."""
    name, email = str(body.get("name") or "").strip()[:60], str(body.get("email") or "").strip()[:120]
    if not name:
        raise HTTPException(400, "Skriv personens navn")
    with tx() as c:
        if _meta(c, "pool_url"):
            raise HTTPException(400, "Din app er med i en anden persons deling – inviter fra den app, der deler med alle, eller forlad den først")
        if _meta(c, "pool_host") != "1":
            _set_meta(c, "pool_host", "1")
        code = _pool_code()
        # a new invitation to the same person replaces the open ones – one row per person, never three
        c.execute("DELETE FROM pool_invites WHERE used IS NULL AND (lower(name)=lower(?) OR (email<>'' AND lower(email)=lower(?)))", (name, email))
        c.execute("INSERT INTO pool_invites(code, name, email, created) VALUES(?,?,?,?)", (code, name, email, time.time()))
    applog("pool", f"Invitation til {name}")
    out = {"code": code, "link": _pool_link(request, code), "name": name, "email": email, "sent": False}
    with tx() as c:
        ready = _smtp_ok(_smtp_conf(c))
    if email and ready:
        try:
            _invite_send(request, code)
            out["sent"] = True
        except HTTPException as e:
            out["send_error"] = e.detail
    out["smtp"] = ready
    return out


@app.post("/api/pool/peek")
def pool_peek(body: dict = Body(...)):
    """Before joining: who is inviting? (asked of the inviter's app, through the server – the browser can't ask another address)"""
    url, code = _pool_parse(body.get("link"))
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{url}/api/shared/pool/{code}?info=1", headers={"User-Agent": "koch-spool", "Accept": "application/json"}), timeout=10) as r:
            raw, final = r.read(), r.geturl()
        if "cloudflareaccess.com" in final or raw.lstrip()[:1] == b"<":
            raise HTTPException(424, "Den, der inviterer, har appen bag et login (fx Cloudflare Access). De skal lade /api/shared/ komme igennem uden login")
        d = json.loads(raw)
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        raise HTTPException(424, f"Kunne ikke nå {url}: {e}")
    with tx() as c:
        me = _meta(c, "share_name") or ""
        busy = bool(_meta(c, "pool_url") and _meta(c, "pool_url") != url)
    return {"ok": bool(d.get("ok")), "from": str(d.get("from") or "")[:60], "used": bool(d.get("used")), "url": url, "me": me, "busy": busy}


# ------------------------------------------------------------------ sender mail (SMTP): the server sends invitations itself – no mail program needed.
# The password is kept on the server only: never sent back to the browser, never in a backup (backups hold no settings).
def _smtp_conf(c):
    fr = _meta(c, "smtp_from") or ""
    return {"host": _meta(c, "smtp_host") or "", "port": int(_meta(c, "smtp_port") or 587), "user": _meta(c, "smtp_user") or "",
            "from": fr if "@" in fr else (_meta(c, "smtp_user") or ""), "pass": _meta(c, "smtp_pass") or ""}


@app.get("/api/smtp")
def smtp_get():
    with tx() as c:
        cf = _smtp_conf(c)
    # a sender mail saved with the usual mix-ups (an e-mail as server, a name as From) is not "ready" – the invitation then opens in Gmail instead
    ok = _smtp_ok(cf)
    return {"host": cf["host"], "port": cf["port"], "user": cf["user"], "from": cf["from"], "pass_set": bool(cf["pass"]), "ready": ok,
            "broken": bool(cf["host"] or cf["user"] or cf["pass"]) and not ok}


def _smtp_ok(cf):
    return bool(cf["host"] and "@" not in cf["host"] and " " not in cf["host"] and "@" in (cf["from"] or ""))


@app.put("/api/smtp")
def smtp_put(body: dict = Body(...)):
    # catch the usual mix-ups before they turn into a cryptic error from the network
    h = str(body.get("host") or "").strip()
    if "host" in body and ("@" in h or " " in h):
        raise HTTPException(400, "Mailserveren er et navn som smtp.gmail.com – ikke en e-mail. Din e-mail skal stå i Brugernavn")
    fr = str(body.get("from") or "").strip()
    if fr and "@" not in fr:          # a name typed (or autofilled) as From: not an address – send from the user name instead
        body = {**body, "from": ""}
    with tx() as c:
        for k in ("host", "user", "from"):
            if k in body:
                _set_meta(c, f"smtp_{k}", str(body[k] or "").strip()[:200])
        if "port" in body:
            try:
                port = int(body["port"] or 587)
            except (TypeError, ValueError):
                raise HTTPException(400, "Porten skal være et tal, fx 587")
            _set_meta(c, "smtp_port", str(port))
        if body.get("clear_all"):
            for k in ("host", "port", "user", "from", "pass"):
                _set_meta(c, f"smtp_{k}", "")
        if body.get("clear_pass"):
            _set_meta(c, "smtp_pass", "")
        elif body.get("pass"):
            pw = str(body["pass"]).strip()[:300]
            host = (str(body.get("host") or "") or _meta(c, "smtp_host") or "").lower()
            if "gmail" in host or "google" in host:      # Google shows its 16-letter app password in groups of four: the spaces are not part of it
                pw = pw.replace(" ", "")
            _set_meta(c, "smtp_pass", pw)
    return smtp_get()


def _send_mail(to, subject, text, reply_to="", bcc="", attach=None):
    import smtplib, ssl
    from email.message import EmailMessage
    from email.utils import formataddr, make_msgid
    with tx() as c:
        cf, me = _smtp_conf(c), _meta(c, "share_name") or APP_NAME
    if not _smtp_ok(cf):
        raise HTTPException(400, "Der er ingen afsendermail sat op")
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = formataddr((me, cf["from"])), to, subject
    m["Message-ID"] = make_msgid(domain=cf["from"].split("@")[-1] or None)
    if reply_to:
        m["Reply-To"] = reply_to
    m.set_content(text)
    for fname, data, mime in (attach or []):
        mt, st = mime.split("/", 1)
        m.add_attachment(data, maintype=mt, subtype=st, filename=fname)
    rcpt = [to] + ([bcc] if bcc and bcc.lower() != to.lower() else [])
    try:
        ctx = ssl.create_default_context()
        if cf["port"] == 465:
            with smtplib.SMTP_SSL(cf["host"], cf["port"], context=ctx, timeout=20) as sv:
                if cf["user"]:
                    sv.login(cf["user"], cf["pass"])
                sv.send_message(m, to_addrs=rcpt)
        else:
            with smtplib.SMTP(cf["host"], cf["port"], timeout=20) as sv:
                sv.ehlo()
                if sv.has_extn("starttls"):
                    sv.starttls(context=ctx)
                    sv.ehlo()
                if cf["user"]:
                    sv.login(cf["user"], cf["pass"])
                sv.send_message(m, to_addrs=rcpt)
    except smtplib.SMTPAuthenticationError:
        raise HTTPException(424, "Mailserveren afviste brugernavn eller adgangskode" + (" – Gmail kræver en app-adgangskode (Google-konto → Sikkerhed → App-adgangskoder), ikke din normale adgangskode" if "gmail" in cf["host"] or "google" in cf["host"] else ""))
    except smtplib.SMTPRecipientsRefused:
        raise HTTPException(424, f"Mailserveren ville ikke sende til {to}")
    except OSError as e:
        if getattr(e, "errno", None) in (-2, -3, -5, 11001) or "Name or service not known" in str(e):
            raise HTTPException(424, f"Kan ikke finde mailserveren »{cf['host']}« – tjek navnet (fx smtp.gmail.com)")
        raise HTTPException(424, f"Kunne ikke nå mailserveren {cf['host']}:{cf['port']} – {e}")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(424, f"Kunne ikke sende mailen: {e}")


@app.post("/api/smtp/test")
def smtp_test():
    with tx() as c:
        to = _meta(c, "share_email") or _smtp_conf(c)["from"]
    if not to:
        raise HTTPException(400, "Skriv din egen e-mail under »Del med andre« først")
    _send_mail(to, "KOCH Spool Tracker – testmail", "Afsendermailen virker. Invitationer sendes nu direkte fra din KOCH Spool Tracker.\n\nThe sender mail works. Invitations are now sent straight from your KOCH Spool Tracker.")
    return {"ok": True, "to": to}


def _invite_text(who, name, link):
    subject = f"{who} vil dele filamentlager med dig · would like to share filament stock with you"
    text = f"""Hej {name}

{who} vil gerne dele filamentlager med dig i KOCH Spool Tracker – så ser I begge, hvad den anden har (filament og mængde, aldrig priser).

Klik her, og tryk "Ja, del" i din egen app:
{link}

Linket virker én gang, i 7 dage. Har du ikke KOCH Spool Tracker endnu? Den er gratis og kører på din egen Raspberry Pi eller NAS:
https://koch-engineering.github.io/koch-spool/docs/install/

Venlig hilsen
{who}

— English —

Hi {name}

{who} would like to share filament stock with you in KOCH Spool Tracker – then you both see what the other has (filament and amount, never prices).

Click the link above and press "Yes, share" in your own app. It works once, for 7 days.

Best regards
{who}
"""
    return subject, text


def _invite_send(request, code):
    with tx() as c:
        inv = one(c, "SELECT * FROM pool_invites WHERE code=?", code)
        who, mine = _meta(c, "share_name") or APP_NAME, _meta(c, "share_email") or ""
    if not inv or not inv["email"]:
        raise HTTPException(400, "Invitationen har ingen e-mail")
    subject, text = _invite_text(who, inv["name"], _pool_link(request, code))
    _send_mail(inv["email"], subject, text, reply_to=mine, bcc=mine)
    with tx() as c:
        c.execute("UPDATE pool_invites SET sent=? WHERE code=?", (time.time(), code))
    applog("pool", f"Invitation sendt til {inv['email']}")


# ------------------------------------------------------------------ reports ("✎ Report a problem"): kept on the host, mailed to its owner.
# A member of a sharing sends its report to the host through the same call-out as the stock – no mail needed on the member's side.
REPORT_DIR = os.path.join(DATA, "reports")
_rep_tries: dict = {}


def _report_png(raw):
    import base64
    raw = str(raw or "")
    if raw.startswith("data:image/png;base64,"):
        raw = raw.split(",", 1)[1]
    try:
        data = base64.b64decode(raw, validate=True)
    except Exception:  # noqa: BLE001
        raise HTTPException(400, "Billedet kan ikke læses")
    if not data.startswith(b"\x89PNG") or len(data) > 8_000_000:
        raise HTTPException(400, "Billedet skal være en PNG under 8 MB")
    return data


def _report_store(who, text, data):
    os.makedirs(REPORT_DIR, exist_ok=True)
    with tx() as c:
        cur = c.execute("INSERT INTO reports(who, created, text) VALUES(?,?,?)", (str(who or "")[:60], time.time(), str(text or "")[:4000]))
        rid = cur.lastrowid
        mine = _meta(c, "share_email") or ""
        ready = _smtp_ok(_smtp_conf(c))
    with open(os.path.join(REPORT_DIR, f"{rid}.png"), "wb") as f:
        f.write(data)
    applog("report", f"Rapport #{rid} fra {who or 'denne app'}")
    mailed = False
    if ready and mine:
        try:
            first = (str(text or "").strip().splitlines() or [""])[0][:80]
            _send_mail(mine, f"KOCH Spool – rapport fra {who or 'din app'}" + (f": {first}" if first else ""),
                       f"{text or ''}\n\n— KOCH Spool Tracker · Indstillinger → System → Rapporter",
                       attach=[(f"koch-spool-rapport-{rid}.png", data, "image/png")])
            mailed = True
        except HTTPException as e:
            applog("report", f"Rapport #{rid} kunne ikke mailes: {e.detail}", "warn")
    return rid, mailed


@app.post("/api/report")
def report_send(body: dict = Body(...)):
    """Send a report: to the host of the sharing when this app is a member – else kept here (and mailed to the owner)."""
    data, text = _report_png(body.get("png")), str(body.get("text") or "")[:4000]
    with tx() as c:
        cf = _pool_conf(c)
        me = _meta(c, "share_name") or ""
    if cf["url"] and cf["key"] and body.get("to") != "here":
        import base64
        req = urllib.request.Request(cf["url"].rstrip("/") + "/api/shared/pool/report", method="POST",
                                     data=json.dumps({"png": base64.b64encode(data).decode(), "text": text, "name": me}).encode(),
                                     headers={"User-Agent": "koch-spool", "Content-Type": "application/json", "Accept": "application/json", "X-Pool-Key": cf["key"]})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read()).get("detail")
            except Exception:  # noqa: BLE001
                msg = None
            raise HTTPException(424, msg or f"Værten svarede HTTP {e.code}")
        except Exception as e:  # noqa: BLE001
            raise HTTPException(424, f"Kunne ikke nå {cf['joined_title'] or cf['url']}: {e}")
        return {"ok": True, "where": "host", "to": cf["joined_title"] or ""}
    rid, mailed = _report_store("", text, data)
    return {"ok": True, "where": "here", "id": rid, "mailed": mailed}


@app.post("/api/shared/pool/report")
def pool_report_in(request: Request, body: dict = Body(...)):
    """A member's report arrives at the host."""
    ip = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "?")
    t = time.time()
    hits = [x for x in _rep_tries.get(ip, []) if t - x < 3600]
    if len(hits) >= 20:
        raise HTTPException(429, "For mange rapporter – vent en time")
    _rep_tries[ip] = hits + [t]
    with tx() as c:
        m = _pool_member(c, request)
    data = _report_png(body.get("png"))
    rid, mailed = _report_store(m["name"], body.get("text"), data)
    return {"ok": True, "id": rid, "mailed": mailed}


@app.get("/api/reports")
def reports_list():
    with tx() as c:
        return {"items": rows(c.execute("SELECT * FROM reports ORDER BY created DESC LIMIT 200"))}


@app.get("/api/reports/{rid}.png")
def report_img(rid: int):
    pth = os.path.join(REPORT_DIR, f"{rid}.png")
    if not os.path.exists(pth):
        raise HTTPException(404, "Rapporten findes ikke")
    with tx() as c:
        c.execute("UPDATE reports SET seen=1 WHERE id=?", (rid,))
    return FileResponse(pth, media_type="image/png", headers={"Cache-Control": "private, max-age=3600"})


@app.delete("/api/reports/{rid}")
def report_del(rid: int):
    with tx() as c:
        c.execute("DELETE FROM reports WHERE id=?", (rid,))
    try:
        os.remove(os.path.join(REPORT_DIR, f"{rid}.png"))
    except OSError:
        pass
    return {"ok": True}


@app.post("/api/pool/invite/{code}/send")
def pool_invite_send(request: Request, code: str):
    _invite_send(request, _norm_code(code))
    return {"ok": True}


@app.delete("/api/pool/invite/{code}")
def pool_invite_del(code: str):
    with tx() as c:
        c.execute("DELETE FROM pool_invites WHERE code=?", (_norm_code(code),))
    return {"ok": True}


@app.put("/api/pool/member/{mid}")
def pool_member_edit(mid: int, body: dict = Body(...)):
    """{"name": "Kim", "email": "kim@example.dk"} – how the host sees a person (only in the host's own lists)."""
    name, email = str(body.get("name") or "").strip()[:60], str(body.get("email") or "").strip()[:120]
    if not name:
        raise HTTPException(400, "~Skriv et navn")
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(400, "~E-mailen ser forkert ud")
    with tx() as c:
        if not one(c, "SELECT id FROM pool_members WHERE id=?", mid):
            raise HTTPException(404)
        c.execute("UPDATE pool_members SET name=?, email=? WHERE id=?", (name, email, mid))
    return {"ok": True}


@app.delete("/api/pool/member/{mid}")
def pool_member_del(mid: int):
    with tx() as c:
        m = one(c, "SELECT name FROM pool_members WHERE id=?", mid)
        c.execute("DELETE FROM pool_members WHERE id=?", (mid,))
    if m:
        applog("pool", f"{m['name']} fjernet fra poolen")
    return {"ok": True}


def _pool_parse(link):
    link = str(link or "").strip().strip("<>").strip()
    m = re.match(r"^(https?://[^\s]+?)/api/shared/pool/([A-Za-z0-9\-]{8,12})/?$", link)
    if not m or not _norm_code(m.group(2)):
        raise HTTPException(400, "Indsæt hele invitationslinket – det ser sådan ud: https://adresse/api/shared/pool/ABCD-EFGH")
    return _norm_url(m.group(1)), _norm_code(m.group(2))


@app.post("/api/pool/connect")
def pool_connect(body: dict = Body(...)):
    """Say yes to an invitation (https://address/api/shared/pool/ABCD-EFGH): from then on both see each other's stock."""
    url, code = _pool_parse(body.get("link"))
    with tx() as c:
        already = bool(_meta(c, "pool_url"))
    if already:                 # a new yes replaces the old sharing – leave it first, so the host has no stale copy of us
        pool_disconnect()
    with tx() as c:
        if _meta(c, "pool_host") == "1":
            raise HTTPException(400, "Din app er selv vært for en pool – slå den fra først")
        name = str(body.get("name") or "").strip()[:60] or _meta(c, "share_name") or ""
        if body.get("name"):
            _set_meta(c, "share_name", name)
    req = urllib.request.Request(url + "/api/shared/pool/join", data=json.dumps({"code": code, "name": name}).encode(), method="POST",
                                 headers={"User-Agent": "koch-spool", "Accept": "application/json", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            raw, final = r.read(), r.geturl()
        if "cloudflareaccess.com" in final or raw.lstrip()[:1] == b"<":
            raise HTTPException(424, "Poolens vært ligger bag et login (fx Cloudflare Access). Værten skal lade /api/shared/ komme igennem uden login")
        d = json.loads(raw)
    except HTTPException:
        raise
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("detail")
        except Exception:  # noqa: BLE001
            msg = None
        raise HTTPException(424, msg or f"Poolen svarede HTTP {e.code}")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(424, f"Kunne ikke nå {url}: {e}")
    with tx() as c:
        _set_meta(c, "pool_url", url)
        _set_meta(c, "pool_key", str(d.get("key") or ""))
        _set_meta(c, "pool_joined_title", str(d.get("pool") or "")[:60])
        _set_meta(c, "pool_last_err", "")
    _pool_cache.clear()
    pool_sync_out(force=True)
    return {"ok": True, "pool": d.get("pool")}


@app.delete("/api/pool/connect")
def pool_disconnect():
    with tx() as c:
        cf = _pool_conf(c)
    if cf["url"] and cf["key"]:
        try:   # tell the host – if it can't be reached the key simply stops being used
            urllib.request.urlopen(urllib.request.Request(cf["url"].rstrip("/") + "/api/shared/pool/leave", data=b"{}", method="POST",
                                   headers={"User-Agent": "koch-spool", "Content-Type": "application/json", "X-Pool-Key": cf["key"]}), timeout=8).read()
        except Exception:  # noqa: BLE001
            pass
    with tx() as c:
        for k in ("pool_url", "pool_key", "pool_joined_title", "pool_last_ok", "pool_last_err", "pool_data", "pool_sent_hash"):
            _set_meta(c, k, "")
    _pool_cache.clear()
    return {"ok": True}


@app.get("/api/pool/stock")
def pool_stock(fresh: int = 0):
    """Everyone else's stock in the pool – on the host straight from its own table, on a member from the last sync."""
    with tx() as c:
        cf = _pool_conf(c)
        if cf["host"]:
            mem = _pool_others(c)[1:]
            return {"pool": cf["title"], "role": "host", "synced": now(), "members": mem}
    if not cf["url"]:
        return {"role": "none", "members": []}
    data = pool_sync_out(force=bool(fresh))
    if not data:
        with tx() as c:
            try:
                data = json.loads(_meta(c, "pool_data") or "null")
            except ValueError:
                data = None
            err = _meta(c, "pool_last_err") or ""
        return {**(data or {"members": []}), "role": "member", "error": err}
    return {**data, "role": "member"}



def _median(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else round((xs[n // 2 - 1] + xs[n // 2]) / 2, 3)


@app.get("/api/runs/summary")
def runs_summary(filament_id: int):
    """What worked for this filament, per printer and nozzle: the median of the settings of prints rated good."""
    rs = runs_list(filament_id=filament_id, limit=500)
    groups = {}
    for r in rs:
        key = (r["printer_id"], r["settings"].get("nozzle_d"))
        g = groups.setdefault(key, {"printer_id": r["printer_id"], "printer": r.get("printer") or "", "nozzle_d": r["settings"].get("nozzle_d"),
                                    "runs": 0, "good": 0, "bad": 0, "issues": {}, "_good": []})
        g["runs"] += 1
        if r["rating"] == 1:
            g["good"] += 1
            g["_good"].append(r["settings"])
        elif r["rating"] == -1:
            g["bad"] += 1
            for i in r["issues"]:
                g["issues"][i] = g["issues"].get(i, 0) + 1
    out = []
    for g in groups.values():
        good = g.pop("_good")
        g["worked"] = {k: _median([s.get(k) for s in good]) for k in ("nozzle_temp", "bed_temp", "layer_height", "infill_pct")} if good else {}
        g["range"] = {k: [min(v), max(v)] for k in ("nozzle_temp", "bed_temp") if (v := [s[k] for s in good if s.get(k) is not None])}
        out.append(g)
    return sorted(out, key=lambda g: -g["runs"])


_meta_cache: dict = {}   # printer id -> ((job id, path, name), the print file's metadata) – fetched once per print
_raw: dict = {}      # printer id -> the last full replies from PrusaLink (status, job, info) – to see what a firmware reports


def _flat_keys(o, pre=""):
    out = set()
    if isinstance(o, dict):
        for k, v in o.items():
            kp = f"{pre}.{k}" if pre else str(k)
            out.add(kp)
            out |= _flat_keys(v, kp)
    elif isinstance(o, list) and o:
        out |= _flat_keys(o[0], pre + "[]")
    return out


ACTIVE_STATES = ("PRINTING", "PAUSED", "ATTENTION", "BUSY")
END_STATES = ("FINISHED", "IDLE", "READY", "STOPPED")


def poll_printer(p):
    st = {"id": p["id"], "name": p["name"], "ts": now(), "ok": False}
    try:
        s = _link_get(p, "/api/v1/status")
        _raw.setdefault(p["id"], {})["status"] = s
        _raw[p["id"]]["ts"] = now()
        keys = sorted(_flat_keys(s))
        if keys != _raw[p["id"]].get("keys"):            # the printer reports something new (e.g. a firmware with filament per tool): note which fields
            if _raw[p["id"]].get("keys") is not None or len(keys) > 25:
                applog("printer", f"{p['name']}: printerens status har felterne " + ", ".join(keys)[:500], "debug")
            _raw[p["id"]]["keys"] = keys
        pr, jb = s.get("printer") or {}, s.get("job") or {}
        state = (pr.get("state") or "").upper()
        st.update(ok=True, state=state, state_da=STATE_DA.get(state, state.title()),
                  temp_nozzle=pr.get("temp_nozzle"), target_nozzle=pr.get("target_nozzle"),
                  temp_bed=pr.get("temp_bed"), target_bed=pr.get("target_bed"),
                  temp_chamber=pr.get("temp_chamber", _find(pr, "chamber")),
                  progress=jb.get("progress"), time_remaining=jb.get("time_remaining"), time_printing=jb.get("time_printing"))
        # spool data the printer reports (OpenPrintTag reader): look for a tag id / remaining amount anywhere in the status
        tag = _find_tag(s)
        if tag:
            st["tag"] = tag
        if jb.get("id"):
            try:
                j = _link_get(p, "/api/v1/job")
                _raw.setdefault(p["id"], {})["job"] = {k: v for k, v in j.items() if k != "file"} | {"file": {k: v for k, v in (j.get("file") or {}).items() if k != "meta"}}
                f = j.get("file") or {}
                st["file"] = f.get("display_name") or f.get("name") or ""
                meta = f.get("meta") or {}
                if not meta:
                    # PrusaLink's job reply has only the file's name and path – the slicer's numbers (grams per tool …)
                    # are in the file's own details: /api/v1/files/<storage>/<path>/<name>, read once per print
                    ck = (jb.get("id"), f.get("path"), f.get("name"))
                    if _meta_cache.get(p["id"], (None, None))[0] == ck:
                        meta = _meta_cache[p["id"]][1]
                    elif f.get("name"):
                        import urllib.parse
                        fp = "/".join(urllib.parse.quote(x) for x in (str(f.get("path") or "").strip("/") + "/" + str(f["name"])).split("/") if x)
                        try:
                            meta = (_link_get(p, "/api/v1/files/" + fp) or {}).get("meta") or {}
                        except Exception as e:  # noqa: BLE001
                            applog("printer", f"{p['name']}: kunne ikke læse printfilens oplysninger ({fp}): {e}", "warn")
                            meta = {}
                        _meta_cache[p["id"]] = (ck, meta)
                        if meta and not _grams_from_meta(meta):
                            applog("printer", f"{p['name']}: printfilen har ingen gram-oplysninger – forbruget kan ikke trækkes fra", "warn")
                st["grams"] = _grams_from_meta(meta)
                st["meta"] = meta
            except Exception:  # noqa: BLE001
                pass
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        if "401" in msg or "403" in msg:
            st["error"] = "Forkert API-nøgle eller adgangskode"
        elif "refused" in msg or "timed out" in msg or "No route" in msg or "unreachable" in msg:
            st["error"] = "Printeren svarer ikke – er den slukket, eller er adressen forkert?"
        else:
            st["error"] = msg[:200]
    prev = _status.get(p["id"]) or {}
    # The print in progress is also kept in the database, so its end is caught even if the app restarted during
    # the print (an update) or the printer went through Paused/Busy/Attention on the way to Stopped.
    akey = f"active_print_{p['id']}"
    state = st.get("state")
    if st.get("ok") and state in ACTIVE_STATES and (st.get("file") or st.get("grams")):
        snap = {k: st.get(k) for k in ("file", "grams", "progress", "time_printing", "meta")}
        with tx() as c:
            old_snap = json.loads(_meta(c, akey) or "null") or {}
            if old_snap.get("file") not in (None, snap["file"]):
                old_snap = {}                                       # a different print: start afresh
            if state != "PRINTING" and old_snap:                    # paused etc.: keep the progress it had reached
                snap["progress"] = max(float(snap.get("progress") or 0), float(old_snap.get("progress") or 0))
            snap["grams"] = snap.get("grams") or old_snap.get("grams")
            snap["meta"] = snap.get("meta") or old_snap.get("meta")
            if snap != old_snap:
                txt = json.dumps(snap)
                if len(txt) > 30000:                                # very large file details: keep what the deduction needs
                    txt = json.dumps({**snap, "meta": {}})
                _set_meta(c, akey, txt)
    ended = None
    if st.get("ok") and state in END_STATES:
        with tx() as c:
            ended = json.loads(_meta(c, akey) or "null")
            if ended:
                _set_meta(c, akey, "")
        if not ended and prev.get("state") == "PRINTING":
            ended = prev
    if ended:
        prev = ended
        _finished[p["id"]] = {"name": prev.get("file") or "Print", "ts": now(), "grams": prev.get("grams"),
                              "stopped": state == "STOPPED"}
        try:
            jid = _auto_deduct(p, _finished[p["id"]], prev)
            if jid:
                _finished[p["id"]]["job_id"] = jid      # already taken off the mounted spools
        except Exception as e:  # noqa: BLE001
            print("auto deduct failed:", p["name"], e, flush=True)
        try:
            _finished[p["id"]]["run_id"] = _record_run(p, _finished[p["id"]], prev)
        except Exception as e:  # noqa: BLE001
            print("recording the print failed:", p["name"], e, flush=True)
        _save_finished()
    if st.get("state") == "PRINTING" and _finished.pop(p["id"], None):
        _save_finished()
    _status[p["id"]] = st
    return st


_synced: dict = {}
_cfg_fail: dict = {}


def _poller():
    while True:
        try:
            with tx() as c:
                ps = rows(c.execute("SELECT * FROM printers WHERE link_url<>''"))
            for p in ps:
                poll_printer(p)
                if p.get("auto_config", 1) and time.time() - _synced.get(p["id"], 0) > 1800:
                    _synced[p["id"]] = time.time()
                    try:
                        sync_printer_config(p)
                        if _cfg_fail.pop(p["id"], None):
                            applog("printer", f"{p['name']}: printerens opsætning kan læses igen")
                    except Exception as e:  # noqa: BLE001
                        if p["id"] not in _cfg_fail:      # once when it stops answering (usually switched off), not every half hour
                            _cfg_fail[p["id"]] = 1
                            applog("printer", f"{p['name']}: kunne ikke læse printerens opsætning: {e}", "warn")
        except Exception as e:  # noqa: BLE001
            applog("printer", f"Printer-status fejlede: {e}", "error")
        time.sleep(int(os.environ.get("PRINTER_POLL", "10")))


_load_finished()
threading.Thread(target=_poller, daemon=True).start()


_fw_cache = {"t": 0, "items": []}


@app.get("/api/firmware/releases")
def firmware_releases():
    """Prusa's printer firmware releases (Prusa-Firmware-Buddy on GitHub), newest first, cached 6 h – to show on the
    printer card whether a newer firmware is out. Read only; nothing is installed."""
    if time.time() - _fw_cache["t"] > 6 * 3600 or not _fw_cache["items"]:
        req = urllib.request.Request("https://api.github.com/repos/prusa3d/Prusa-Firmware-Buddy/releases?per_page=40",
                                     headers={"Accept": "application/vnd.github+json", "User-Agent": "KOCH Spool"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                js = json.loads(r.read())
            _fw_cache.update(t=time.time(), items=[{"tag": x.get("tag_name", ""), "pre": bool(x.get("prerelease")), "url": x.get("html_url", "")}
                                                    for x in js if not x.get("draft")])
        except Exception as e:  # noqa: BLE001
            _fw_cache["t"] = time.time() - 5 * 3600      # try again in an hour
            applog("printer", f"Firmware-udgivelser kunne ikke hentes fra GitHub: {e}", "warn")
    return {"items": _fw_cache["items"]}


@app.get("/api/printers/status")
def printers_status():
    with tx() as c:
        ps = rows(c.execute("SELECT id,name,model,tools,link_url FROM printers ORDER BY name"))
    out = []
    for p in ps:
        st = dict(_status.get(p["id"]) or {"id": p["id"], "name": p["name"], "ok": False})
        st.update(model=p["model"], tools=p["tools"], linked=bool(p["link_url"]))
        if p["id"] in _finished:
            st["finished"] = _finished[p["id"]]
        with tx() as c:
            st["mounted"] = [{"tool": r["tool"], "id": r["spool_id"], "code": spool_code(r["spool_id"]), "name": f"{r['brand']} {r['name']}".strip(),
                              "color": r["color"], "remaining_g": r["remaining_g"]}
                             for r in c.execute("""SELECT m.tool, m.spool_id, f.brand, f.name, f.color, s.remaining_g FROM mounted m
                                 JOIN spools s ON s.id=m.spool_id JOIN filaments f ON f.id=s.filament_id WHERE m.printer_id=? ORDER BY m.tool""", (p["id"],))]
        out.append(st)
    return out


@app.get("/api/printers/{pid}/raw")
def printer_raw(pid: int):
    """Exactly what the printer last answered over PrusaLink (status, job, info) – to see what its firmware reports."""
    r = _raw.get(pid)
    if not r:
        raise HTTPException(404, "Ingen svar fra printeren endnu – er den tændt og sat op med PrusaLink?")
    return {k: v for k, v in r.items() if k != "keys"}


@app.post("/api/printers/{pid}/test")
def printer_test(pid: int):
    with tx() as c:
        p = one(c, "SELECT * FROM printers WHERE id=?", pid)
    if not p or not p.get("link_url"):
        raise HTTPException(400, "Printeren har ingen PrusaLink-adresse")
    st = poll_printer(p)
    if not st["ok"]:
        raise HTTPException(502, f"Kunne ikke nå printeren: {st.get('error')}")
    return st


# Known Prusa models: values PrusaLink does not report (from Prusa's spec sheets)
MODELS = {
    "COREONE": {"model": "CORE One", "max_nozzle": 290, "max_bed": 120, "max_chamber": 55, "enclosed": 1},
    "COREONEL": {"model": "CORE One L", "max_nozzle": 290, "max_bed": 120, "max_chamber": 55, "enclosed": 1},
    "MK4": {"model": "MK4", "max_nozzle": 290, "max_bed": 120, "enclosed": 0},
    "MK4S": {"model": "MK4S", "max_nozzle": 290, "max_bed": 120, "enclosed": 0},
    "MK3.9": {"model": "MK3.9", "max_nozzle": 290, "max_bed": 120, "enclosed": 0},
    "MINI": {"model": "MINI", "max_nozzle": 280, "max_bed": 100, "enclosed": 0},
    "XL": {"model": "XL", "max_nozzle": 290, "max_bed": 120, "enclosed": 0},
}


def _find(d, *keys):
    """Search a (nested) PrusaLink answer for the first key whose name contains one of keys."""
    stack = [d]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            for k, v in x.items():
                kl = k.lower()
                if any(kk in kl for kk in keys) and not isinstance(v, (dict, list)):
                    return v
                stack.append(v)
        elif isinstance(x, list):
            stack.extend(x)
    return None


def sync_printer_config(p):
    """Read the printer's own settings over PrusaLink and store them. Returns what changed."""
    info, ver = {}, {}
    try:
        info = _link_get(p, "/api/v1/info")
    except Exception:  # noqa: BLE001
        pass
    try:
        ver = _link_get(p, "/api/version")
    except Exception:  # noqa: BLE001
        pass
    if not info and not ver:
        raise HTTPException(502, "Printeren svarede ikke på /api/v1/info")
    raw = {"info": info, "version": ver}
    _raw.setdefault(p["id"], {})["info"] = info
    upd = {}
    nd = _find(info, "nozzle_diameter")
    if isinstance(nd, (int, float)) and nd > 0:
        upd["nozzle_d"] = round(float(nd), 2)
    hard = _find(info, "hardened")
    if isinstance(hard, bool):
        upd["hardened"] = 1 if hard else 0
    hf = _find(info, "high_flow")
    model_txt = " ".join(str(v) for v in (_find(ver, "printer_type", "printer"), _find(info, "printer_type", "model"),
                                          ver.get("hostname") if isinstance(ver, dict) else "", info.get("hostname") if isinstance(info, dict) else "") if v)
    code = re.sub(r"[^A-Z0-9.]", "", model_txt.upper())
    for k in sorted(MODELS, key=len, reverse=True):
        if k.replace(".", "") in code.replace(".", ""):
            upd.update({kk: vv for kk, vv in MODELS[k].items() if kk != "model"})
            upd["model"] = MODELS[k]["model"] + (" INDX" if "INDX" in code or "INDX" in (p.get("model") or "").upper() else "")
            break
    tools = _find(info, "tool_count", "tools_count", "number_of_tools")
    if isinstance(tools, int) and tools > 0:
        upd["tools"] = tools
    elif "INDX" in code:
        m = re.search(r"INDX(\d+)", code)
        if m:
            upd["tools"] = int(m.group(1))
    raw["summary"] = {"nozzle_d": upd.get("nozzle_d"), "hardened": hard, "high_flow": hf,
                      "model": upd.get("model"), "tools": upd.get("tools"), "serial": _find(info, "serial"),
                      "firmware": _find(info, "firmware") or _find(ver, "firmware") or _find(ver, "server"), "read": time.strftime("%Y-%m-%d %H:%M")}
    with tx() as c:
        cur = one(c, "SELECT * FROM printers WHERE id=?", p["id"])
        changed = {k: v for k, v in upd.items() if cur.get(k) != v}
        if changed:
            c.execute(f"UPDATE printers SET {','.join(k + '=?' for k in changed)} WHERE id=?", [*changed.values(), p["id"]])
        c.execute("UPDATE printers SET link_info=? WHERE id=?", (json.dumps(raw), p["id"]))
    return {"changed": changed, "summary": raw["summary"]}


@app.post("/api/printers/{pid}/sync")
def printer_sync(pid: int):
    with tx() as c:
        p = one(c, "SELECT * FROM printers WHERE id=?", pid)
    if not p or not p.get("link_url"):
        raise HTTPException(400, "Printeren har ingen PrusaLink-adresse")
    return sync_printer_config(p)


@app.post("/api/printers/{pid}/finished/clear")
def printer_finished_clear(pid: int):
    _finished.pop(pid, None)
    _save_finished()
    return {"ok": True}


# ------------------------------------------------------------------ material pairs and compatibility
FAMILIES = ["PETG", "PCTG", "PLA", "ABS", "ASA", "TPU", "TPE", "PVA", "BVOH", "HIPS", "PEEK", "PEKK", "PEI", "PPS",
            "PVB", "CPE", "PC", "PP", "PA", "PET", "PE"]
ABRASIVE = {"abrasive", "contains_carbon_fiber", "contains_glass_fiber", "contains_carbon", "contains_glass"}
REL = {"bonds": "Hæfter godt sammen", "weak": "Hæfter dårligt – godt som slip-lag/støtteflade",
       "soluble": "Opløselig støtte", "avoid": "Bør ikke kombineres"}


def family(t):
    t = re.sub(r"[^A-Z0-9]", "", (t or "").upper())
    for f in FAMILIES:
        if t.startswith(f):
            return f
    return t


@app.get("/api/pairs")
def pairs():
    with tx() as c:
        return rows(c.execute("SELECT * FROM pairs ORDER BY type_a, type_b"))


def _family(t):
    """'PETG HF' → PETG, 'PA11-CF' → PA, 'PC Blend' → PC – so pairs written for the base material match."""
    t = str(t or "").upper().strip()
    m = re.match(r"(PLA|PETG|PCTG|ABS|ASA|PC|PA|TPU|TPE|PVA|BVOH|HIPS|PP|PVB|PEEK|PEI|PEKK)", t)
    return m.group(1) if m else t


@app.get("/api/pairs/for")
def pairs_for(type: str):
    """For one material: what works as support or release layer (doesn't bond / dissolves), what bonds well, what to avoid –
    with how much of each you have in stock."""
    me = _family(type)
    with tx() as c:
        ps = rows(c.execute("SELECT * FROM pairs"))
        stock = {}
        for r in c.execute("""SELECT f.type, SUM(s.remaining_g) AS g, COUNT(*) AS n FROM spools s JOIN filaments f ON f.id=s.filament_id
                              WHERE s.status='active' GROUP BY f.type"""):
            k = _family(r["type"])
            st = stock.setdefault(k, {"grams": 0, "spools": 0, "types": []})
            st["grams"] += r["g"] or 0
            st["spools"] += r["n"]
            st["types"].append(r["type"])
    out = {"type": me, "support": [], "bonds": [], "avoid": []}
    for p in ps:
        a, b = _family(p["type_a"]), _family(p["type_b"])
        if me not in (a, b):
            continue
        other = b if a == me else a
        item = {"type": other, "relation": p["relation"], "note": p["note"], "stock": stock.get(other)}
        {"weak": out["support"], "soluble": out["support"], "bonds": out["bonds"], "avoid": out["avoid"]}[p["relation"]].append(item)
    for k in ("support", "bonds", "avoid"):
        out[k].sort(key=lambda x: (x["stock"] is None, x["relation"] != "soluble", x["type"]))
    return out


@app.post("/api/pairs")
def pair_add(body: dict = Body(...)):
    a, b = str(body.get("type_a", "")).strip().upper(), str(body.get("type_b", "")).strip().upper()
    rel = body.get("relation")
    if not a or not b or rel not in REL:
        raise HTTPException(400, "Udfyld begge materialer og vælg forhold")
    with tx() as c:
        return {"id": c.execute("INSERT INTO pairs(type_a,type_b,relation,note) VALUES(?,?,?,?)",
                                (a, b, rel, body.get("note", ""))).lastrowid}


@app.put("/api/pairs/{pid}")
def pair_update(pid: int, body: dict = Body(...)):
    with tx() as c:
        p = one(c, "SELECT * FROM pairs WHERE id=?", pid)
        if not p:
            raise HTTPException(404)
        for k in ("type_a", "type_b", "relation", "note"):
            if k in body:
                p[k] = str(body[k]).strip().upper() if k.startswith("type") else body[k]
        if p["relation"] not in REL:
            raise HTTPException(400, "Ukendt forhold")
        c.execute("UPDATE pairs SET type_a=?,type_b=?,relation=?,note=? WHERE id=?",
                  (p["type_a"], p["type_b"], p["relation"], p["note"], pid))
    return {"ok": True}


@app.delete("/api/pairs/{pid}")
def pair_delete(pid: int):
    with tx() as c:
        c.execute("DELETE FROM pairs WHERE id=?", (pid,))
    return {"ok": True}


def _pair(c, ta, tb):
    for a, b in ((ta.upper(), tb.upper()), (family(ta), family(tb))):
        p = one(c, "SELECT * FROM pairs WHERE (type_a=? AND type_b=?) OR (type_a=? AND type_b=?)", a, b, b, a)
        if p:
            return p
    if family(ta) == family(tb):
        return {"relation": "bonds", "note": "Samme materialetype"}
    return None


def _ptags(f):
    t = f.get("tags")
    return set(json.loads(t) if isinstance(t, str) else (t or []))


def filament_vs_printer(f, p):
    """Issues for one filament on one printer: list of (level, text). level: error | warn | info."""
    out = []
    if not p:
        return out
    if f.get("nozzle_min") and p.get("max_nozzle") and f["nozzle_min"] > p["max_nozzle"]:
        out.append(("error", f"Kræver mindst {f['nozzle_min']} °C i dysen – printeren kan {p['max_nozzle']} °C"))
    if f.get("bed_min") and p.get("max_bed") and f["bed_min"] > p["max_bed"]:
        out.append(("error", f"Kræver mindst {f['bed_min']} °C på pladen – printeren kan {p['max_bed']} °C"))
    if _ptags(f) & ABRASIVE and not p.get("hardened"):
        out.append(("error", "Slibende materiale (fiber) – kræver hærdet dyse"))
    if f.get("chamber_min") and p.get("max_chamber") and f["chamber_min"] > p["max_chamber"]:
        out.append(("warn", f"Kræver kammer på mindst {f['chamber_min']} °C – printeren kan holde {p['max_chamber']} °C"))
    elif (f.get("chamber_min") or 0) >= 40 and not p.get("enclosed"):
        out.append(("warn", f"Kræver kammer på mindst {f['chamber_min']} °C – printeren er åben"))
    elif (f.get("chamber_min") or 0) >= 40:
        out.append(("info", f"Kammer bør være mindst {f['chamber_min']} °C"))
    if "filtration_recommended" in _ptags(f) and not p.get("filter"):
        out.append(("info", "Filtrering af luften anbefales"))
    if f.get("diameter") and p.get("diameter") and abs(f["diameter"] - p["diameter"]) > 0.1:
        out.append(("error", f"Filamentet er {f['diameter']} mm – printeren bruger {p['diameter']} mm"))
    return out


def _range_overlap(fs, lo, hi):
    vals = [(f[lo], f[hi]) for f in fs if f.get(lo) and f.get(hi)]
    if len(vals) < 2:
        return None
    a, b = max(v[0] for v in vals), min(v[1] for v in vals)
    return (a, b)


@app.post("/api/compat")
def compat(body: dict = Body(...)):
    """Check a printer and a set of tools: {"printer_id": 1, "tools": [{"tool":1,"spool_id":3,"grams":40}|{"filament_id":2}]}."""
    with tx() as c:
        p = one(c, "SELECT * FROM printers WHERE id=?", body.get("printer_id")) if body.get("printer_id") else None
        items, fs, issues = [], [], []
        for t in body.get("tools") or []:
            s = one(c, "SELECT * FROM spools WHERE id=?", t["spool_id"]) if t.get("spool_id") else None
            fid = s["filament_id"] if s else t.get("filament_id")
            f = one(c, "SELECT * FROM filaments WHERE id=?", fid) if fid else None
            if not f:
                continue
            fs.append(f)
            iss = [{"level": l, "text": x} for l, x in filament_vs_printer(f, p)]
            g = clean_field("density", t.get("grams"))
            if s and g and (s["remaining_g"] or 0) < g:
                iss.append({"level": "error", "text": f"Rullen har {s['remaining_g']:.0f} g – jobbet skal bruge {g:.0f} g"})
            elif s and g and (s["remaining_g"] or 0) < g * 1.1:
                iss.append({"level": "warn", "text": f"Kun {s['remaining_g']:.0f} g tilbage – lidt knapt til {g:.0f} g"})
            items.append({"tool": t.get("tool"), "filament": {k: f[k] for k in ("id", "brand", "name", "type", "color")},
                          "spool": spool_code(s["id"]) if s else None, "issues": iss})
        if p and len(items) > (p.get("tools") or 1):
            issues.append({"level": "error", "text": f"{len(items)} værktøjer valgt – {p['name']} har {p['tools']}"})
        bed = _range_overlap(fs, "bed_min", "bed_max")
        if bed:
            if bed[0] > bed[1]:
                issues.append({"level": "warn", "text": f"Ingen fælles pladetemperatur (højeste minimum {bed[0]} °C > laveste maksimum {bed[1]} °C)"})
            else:
                issues.append({"level": "ok", "text": f"Fælles pladetemperatur: {bed[0]}–{bed[1]} °C"})
        ch = _range_overlap(fs, "chamber_min", "chamber_max")
        if ch and ch[0] > ch[1]:
            issues.append({"level": "warn", "text": f"Ingen fælles kammertemperatur ({ch[0]} °C > {ch[1]} °C)"})
        seen = set()
        for i in range(len(fs)):
            for j in range(i + 1, len(fs)):
                a, b = fs[i]["type"], fs[j]["type"]
                key = tuple(sorted((a.upper(), b.upper())))
                if key in seen or a.upper() == b.upper():
                    continue
                seen.add(key)
                pr = _pair(c, a, b)
                if pr:
                    lvl = {"bonds": "ok", "weak": "info", "soluble": "info", "avoid": "warn"}[pr["relation"]]
                    issues.append({"level": lvl, "text": f"{a} + {b}: {REL[pr['relation']]}" + (f" – {pr['note']}" if pr.get("note") else "")})
                else:
                    issues.append({"level": "info", "text": f"{a} + {b}: ukendt kombination – tilføj den under Materialepar"})
        worst = "ok"
        for x in issues + [i for it in items for i in it["issues"]]:
            if x["level"] == "error":
                worst = "error"
            elif x["level"] == "warn" and worst != "error":
                worst = "warn"
        return {"printer": p, "items": items, "issues": issues, "result": worst}


@app.get("/api/filaments/{fid}/printers")
def filament_printers(fid: int):
    with tx() as c:
        f = one(c, "SELECT * FROM filaments WHERE id=?", fid)
        if not f:
            raise HTTPException(404)
        out = []
        for p in rows(c.execute("SELECT * FROM printers ORDER BY name")):
            iss = filament_vs_printer(f, p)
            out.append({"printer": p["name"], "id": p["id"], "ok": not any(l == "error" for l, _ in iss),
                        "issues": [{"level": l, "text": t} for l, t in iss]})
        return out


# ------------------------------------------------------------------ print jobs (multi-filament)
@app.get("/api/jobs")
def jobs():
    with tx() as c:
        out = []
        for j in rows(c.execute("SELECT j.*, p.name printer FROM jobs j LEFT JOIN printers p ON p.id=j.printer_id ORDER BY ts DESC LIMIT 300")):
            j["lines"] = rows(c.execute("""SELECT l.*, f.brand, f.name, f.type, f.color FROM job_lines l
                LEFT JOIN spools s ON s.id=l.spool_id LEFT JOIN filaments f ON f.id=s.filament_id WHERE job_id=? ORDER BY tool""", (j["id"],)))
            for l in j["lines"]:
                l["code"] = spool_code(l["spool_id"]) if l.get("spool_id") else ""
            j["grams"] = sum(l["grams"] or 0 for l in j["lines"])
            out.append(j)
        return out


@app.post("/api/jobs")
def job_add(body: dict = Body(...)):
    """{"name","printer_id","status":"done"|"planned","lines":[{"tool":1,"spool_id":3,"grams":12.5}]}. 'done' deducts."""
    name = str(body.get("name", "")).strip() or "Print"
    status = "planned" if body.get("status") == "planned" else "done"
    with tx() as c:
        jid = c.execute("INSERT INTO jobs(name,printer_id,ts,status,notes) VALUES(?,?,?,?,?)",
                        (name, body.get("printer_id") or None, now(), status, body.get("notes", ""))).lastrowid
        for l in body.get("lines") or []:
            g = clean_field("density", l.get("grams")) or 0
            sid = l.get("spool_id") or None
            c.execute("INSERT INTO job_lines(job_id,tool,spool_id,grams) VALUES(?,?,?,?)", (jid, l.get("tool"), sid, g))
            if status == "done" and sid and g:
                s = one(c, "SELECT remaining_g FROM spools WHERE id=?", sid)
                if s:
                    _set_remaining(c, sid, (s["remaining_g"] or 0) - g, "print", f"{name} (værktøj {l.get('tool') or '-'})", jid)
        return {"id": jid}


@app.post("/api/jobs/{jid}/complete")
def job_complete(jid: int):
    with tx() as c:
        j = one(c, "SELECT * FROM jobs WHERE id=?", jid)
        if not j or j["status"] == "done":
            raise HTTPException(400, "Jobbet findes ikke eller er allerede registreret")
        for l in rows(c.execute("SELECT * FROM job_lines WHERE job_id=?", (jid,))):
            if l["spool_id"] and l["grams"]:
                s = one(c, "SELECT remaining_g FROM spools WHERE id=?", l["spool_id"])
                if s:
                    _set_remaining(c, l["spool_id"], (s["remaining_g"] or 0) - l["grams"], "print",
                                   f"{j['name']} (værktøj {l['tool'] or '-'})", jid)
        c.execute("UPDATE jobs SET status='done', ts=? WHERE id=?", (now(), jid))
    return {"ok": True}


@app.delete("/api/jobs/{jid}")
def job_delete(jid: int, restore: bool = True):
    """Delete a job. With restore (default) the grams it used are put back on the spools."""
    with tx() as c:
        j = one(c, "SELECT * FROM jobs WHERE id=?", jid)
        if not j:
            return {"ok": True}
        if restore and j["status"] == "done":
            for l in rows(c.execute("SELECT * FROM job_lines WHERE job_id=?", (jid,))):
                if l["spool_id"] and l["grams"]:
                    s = one(c, "SELECT remaining_g FROM spools WHERE id=?", l["spool_id"])
                    if s:
                        _set_remaining(c, l["spool_id"], (s["remaining_g"] or 0) + l["grams"], "adjust",
                                       f"Job slettet: {j['name']} – {l['grams']:.0f} g lagt tilbage")
        c.execute("UPDATE events SET job_id=NULL WHERE job_id=?", (jid,))
        c.execute("DELETE FROM jobs WHERE id=?", (jid,))
    return {"ok": True}


# ------------------------------------------------------------------ overview
@app.get("/api/overview")
def overview():
    with tx() as c:
        types = rows(c.execute("""SELECT f.type, COUNT(DISTINCT f.id) filaments, COUNT(s.id) spools,
            COALESCE(SUM(s.remaining_g),0) grams FROM filaments f LEFT JOIN spools s ON s.filament_id=f.id AND s.status='active'
            GROUP BY f.type ORDER BY grams DESC"""))
        tot = one(c, "SELECT COUNT(*) spools, COALESCE(SUM(remaining_g),0) grams FROM spools WHERE status='active'")
        low = [filament_out(c, f) for f in c.execute("SELECT * FROM filaments WHERE low_g IS NOT NULL").fetchall()]
        low = [f for f in low if f["low"]]
        nearly = [spool_out(c, s) for s in c.execute(
            "SELECT * FROM spools WHERE status='active' AND remaining_g < 150 ORDER BY remaining_g LIMIT 20").fetchall()]
        recent = rows(c.execute("""SELECT e.*, f.brand, f.name, f.color FROM events e JOIN spools s ON s.id=e.spool_id
            JOIN filaments f ON f.id=s.filament_id ORDER BY e.ts DESC LIMIT 12"""))
        for r in recent:
            r["code"] = spool_code(r["spool_id"])
        # the filaments' own changes (price, link, data – by you or the AI) in the same list; their creation is left out
        # here, it comes with the spool that is made from it
        fr = rows(c.execute("""SELECT e.*, f.brand, f.name, f.color FROM fil_events e JOIN filaments f ON f.id=e.filament_id
            WHERE e.kind != 'create' ORDER BY e.ts DESC LIMIT 12"""))
        for r in fr:
            r["fil"], r["changes"] = True, json.loads(r["changes"] or "[]")
        recent = sorted(recent + fr, key=lambda r: r["ts"] or 0, reverse=True)[:12]
        return {"types": types, "total": tot, "low": low, "nearly_empty": nearly, "recent": recent,
                "filaments": one(c, "SELECT COUNT(*) n FROM filaments")["n"]}


# ------------------------------------------------------------------ stock value (list price)
# ------------------------------------------------------------------ currency: totals in DKK at the day's rate
# The European Central Bank publishes reference rates every working day (~16:00 CET). Kept in meta 'fx'; asked
# again after 6 hours. Without a rate yet, EUR uses the krone's fixed central rate to the euro (7.46038, ERM II).
ECB_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
DKK_PER_EUR_CENTRAL = 7.46038
_fx = {"t": 0, "date": "", "rates": {}}     # rates: DKK for 1 unit of the currency


def _fx_parse(xml):
    date = re.search(r"time=['\"](\d{4}-\d{2}-\d{2})", xml)
    per_eur = {m[0]: float(m[1]) for m in re.findall(r"currency=['\"]([A-Z]{3})['\"]\s+rate=['\"]([\d.]+)", xml)}
    if "DKK" not in per_eur:
        raise ValueError("ingen DKK-kurs i ECB-svaret")
    dkk = per_eur["DKK"]
    return (date.group(1) if date else ""), {"EUR": dkk, **{k: dkk / v for k, v in per_eur.items() if v}}


def fx_rates():
    """{'date', 'rates', 'source'} – rates in DKK per unit. Never raises: falls back to the last stored rates."""
    if not _fx["rates"]:
        try:
            with tx() as c:
                _fx.update(json.loads(_meta(c, "fx") or "{}"), t=0)
        except Exception:  # noqa: BLE001
            pass
    if time.time() - _fx["t"] > 6 * 3600:
        _fx["t"] = time.time()
        try:
            req = urllib.request.Request(ECB_URL, headers={"User-Agent": APP_NAME})
            date, rates = _fx_parse(urllib.request.urlopen(req, timeout=6).read().decode("utf-8", "replace"))
            _fx.update(date=date, rates=rates)
            with tx() as c:
                _set_meta(c, "fx", json.dumps({"date": date, "rates": rates}))
        except Exception as e:  # noqa: BLE001
            applog("fx", f"Kunne ikke hente dagens kurs fra ECB: {e}", "warn")
    if _fx["rates"]:
        return {"date": _fx["date"], "rates": _fx["rates"], "source": "ECB"}
    return {"date": "", "rates": {"EUR": DKK_PER_EUR_CENTRAL}, "source": "central"}


def _cur(v):
    """A currency code as typed or chosen – three letters, DKK if empty or odd."""
    v = re.sub(r"[^A-Za-z]", "", str(v or "")).upper()[:3]
    return {"KR": "DKK", "EU": "EUR"}.get(v, v) if len(v) == 3 or v in ("KR", "EU") else "DKK"


def to_dkk(amount, cur, fx=None):
    """An amount in DKK, or None if the currency is unknown."""
    if amount is None:
        return None
    cur = (cur or "DKK").upper()
    if cur == "DKK":
        return amount
    r = (fx or fx_rates())["rates"].get(cur)
    return amount * r if r else None


def _unit_price(c, f, s=None, fx=None):
    """Price for one full spool, in its own currency: the spool's purchase price (DKK), else the shop/product
    price on the filament that is lowest in kroner."""
    if s and s.get("price") is not None:
        return s["price"], "købspris", (s.get("currency") or "DKK").upper()
    ls = rows(c.execute("SELECT price, currency FROM links WHERE filament_id=? AND price IS NOT NULL", (f["id"],)))
    ls.sort(key=lambda l: (to_dkk(l["price"], l["currency"], fx) is None, to_dkk(l["price"], l["currency"], fx) or 0))
    return (ls[0]["price"], "listepris", (ls[0]["currency"] or "DKK").upper()) if ls else (None, None, None)


@app.get("/api/stock")
def stock():
    fx = fx_rates()
    with tx() as c:
        fs = rows(c.execute("SELECT * FROM filaments ORDER BY type, brand, name"))
        items, tot, missing, by_type = [], {"value": 0.0, "grams": 0.0, "spools": 0}, 0, {}
        for f in fs:
            sp = rows(c.execute("SELECT * FROM spools WHERE filament_id=? AND status='active'", (f["id"],)))
            grams = sum(s["remaining_g"] or 0 for s in sp)
            lp, src, cur = _unit_price(c, f, fx=fx)
            nom = f.get("nominal_g") or 1000
            value_dkk, priced, curs, value_own = 0.0, 0, set(), 0.0
            for s in sp:
                up, _, ucur = _unit_price(c, f, s, fx)
                v = up * (s["remaining_g"] or 0) / nom if up is not None else None
                vd = to_dkk(v, ucur, fx)
                if vd is not None:
                    value_dkk += vd
                    value_own += v
                    curs.add(ucur)
                    priced += 1
            if sp and priced < len(sp):
                missing += len(sp) - priced
            one_cur = next(iter(curs)) if len(curs) == 1 else "DKK"        # mixed currencies → shown in kroner
            per_kg = (lp / nom * 1000) if lp is not None else None
            items.append({"id": f["id"], "brand": f["brand"], "name": f["name"], "type": f["type"], "color": f["color"],
                          "spools": len(sp), "grams": grams, "list_price": lp, "currency": cur or "DKK", "per_kg": per_kg,
                          "value": round(value_own if len(curs) == 1 else value_dkk, 2), "value_currency": one_cur,
                          "value_dkk": round(value_dkk, 2), "priced": priced,
                          "low": bool(f.get("low_g")) and grams < (f.get("low_g") or 0), "nominal_g": f.get("nominal_g")})
            tot["value"] += value_dkk
            tot["grams"] += grams
            tot["spools"] += len(sp)
            t = by_type.setdefault(f["type"] or "?", {"type": f["type"] or "?", "grams": 0.0, "value": 0.0, "spools": 0})
            t["grams"] += grams
            t["value"] += value_dkk
            t["spools"] += len(sp)
        tot["value"] = round(tot["value"], 2)
        tot["currency"] = "DKK"
        for t in by_type.values():
            t["value"] = round(t["value"], 2)
        spools = []
        for s in rows(c.execute("""SELECT s.*, l.name loc_name, r.name room_name, r.id room_id FROM spools s
                LEFT JOIN locations l ON l.id=s.location_id LEFT JOIN rooms r ON r.id=l.room_id
                WHERE s.status='active'""")):
            f = next((x for x in fs if x["id"] == s["filament_id"]), None)
            if not f:
                continue
            up, src, cur = _unit_price(c, f, s, fx)
            nom = f.get("nominal_g") or 1000
            v = round(up * (s["remaining_g"] or 0) / nom, 2) if up is not None else None
            spools.append({"id": s["id"], "code": spool_code(s["id"]), "filament_id": f["id"], "brand": f["brand"], "name": f["name"],
                           "type": f["type"], "color": f["color"], "room": s["room_name"] or "", "room_id": s["room_id"],
                           "location": s["loc_name"] or "", "grams": s["remaining_g"] or 0,
                           "pct": _full_pct(c, s["id"], s["remaining_g"], f.get("nominal_g")),
                           "price": up, "price_src": src, "currency": cur or "DKK", "value": v,
                           "value_dkk": round(to_dkk(v, cur, fx), 2) if v is not None and to_dkk(v, cur, fx) is not None else None})
        spools.sort(key=lambda x: (x["room"] == "", x["room"], x["location"], x["type"], x["brand"], x["name"], x["id"]))
        used = sorted({x["currency"] for x in spools if x["value"] is not None and x["currency"] != "DKK"})
        fxinfo = {"date": fx["date"], "source": fx["source"],
                  "rates": {k: round(fx["rates"][k], 4) for k in used if k in fx["rates"]}, "unknown": [k for k in used if k not in fx["rates"]]}
        return {"total": tot, "missing_price": missing, "types": sorted(by_type.values(), key=lambda x: -x["value"]),
                "items": items, "spools": spools, "fx": fxinfo}


@app.put("/api/lang")
def set_lang(body: dict = Body(...)):
    l = "da" if body.get("lang") == "da" else "en"
    with tx() as c:
        _set_meta(c, "lang", l)
    _lang_cache[0] = 0
    return {"lang": l}


@app.get("/api/stock.csv")
def stock_csv():
    import csv
    d = stock()
    b = io.StringIO()
    w = csv.writer(b, delimiter=";")
    fmt = lambda v: "" if v is None else f"{v:.2f}".replace(".", ",")
    w.writerow(T(["Rulle", "Rum", "Placering", "Type", "Brand", "Navn", "Farve", "Tilbage (g)", "Tilbage (%)", "Pris pr. rulle", "Prisgrundlag", "Valuta", "Værdi", "Værdi (DKK)"],
                 ["Spool", "Room", "Location", "Type", "Brand", "Name", "Colour", "Left (g)", "Left (%)", "Price per spool", "Price from", "Currency", "Value", "Value (DKK)"]))
    for i in d["spools"]:
        w.writerow([i["code"], i["room"], i["location"], i["type"], i["brand"], i["name"], i["color"], f"{i['grams']:.0f}",
                    "" if i["pct"] is None else i["pct"], fmt(i["price"]), {"købspris": T("købspris", "purchase price"), "listepris": T("listepris", "list price")}.get(i["price_src"], i["price_src"] or ""), i["currency"], fmt(i["value"]), fmt(i["value_dkk"])])
    return Response("\ufeff" + b.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{T('lagerstatus', 'stock')}-{time.strftime("%Y%m%d")}.csv"'})


# ------------------------------------------------------------------ the app's own address from outside (QR codes, invitation links)
def _public_url_load():
    global PUBLIC_URL
    try:
        with tx() as c:
            PUBLIC_URL = (_meta(c, "public_url") or "").rstrip("/") or PUBLIC_URL_ENV
    except Exception:  # noqa: BLE001
        PUBLIC_URL = PUBLIC_URL_ENV


_public_url_load()


@app.get("/api/public-url")
def public_url_get(request: Request):
    with tx() as c:
        own = _meta(c, "public_url") or ""
    return {"url": PUBLIC_URL, "own": own, "stack": PUBLIC_URL_ENV, "here": str(request.base_url).rstrip("/")}


@app.put("/api/public-url")
def public_url_put(request: Request, body: dict = Body(...)):
    u = str(body.get("url") or "").strip().rstrip("/")
    if u and not re.match(r"^https?://[^\s/]+(:\d+)?$", u):
        raise HTTPException(400, "Skriv adressen som https://spool.example.com – uden noget efter")
    with tx() as c:
        _set_meta(c, "public_url", u)
    _public_url_load()
    applog("system", f"Appens adresse udefra sat til {PUBLIC_URL or '(ingen)'}" + ("" if u else " (fra stakken)"))
    return public_url_get(request)


# ------------------------------------------------------------------ labels
def base_url(request: Request):
    if is_demo(request)[0]:                     # the demo never shows the owner's own address (e.g. in QR codes on labels)
        h = _demo_conf()["host"]
        return f"https://{h}" if h else ""
    return PUBLIC_URL or str(request.base_url).rstrip("/")


def _qr(data):
    import qrcode
    from reportlab.lib.utils import ImageReader
    q = qrcode.QRCode(border=0, error_correction=qrcode.constants.ERROR_CORRECT_M)
    q.add_data(data)
    q.make(fit=True)
    b = io.BytesIO()
    q.make_image(fill_color="black", back_color="white").save(b, "PNG")
    b.seek(0)
    return ImageReader(b)


def _hex(c):
    from reportlab.lib import colors
    try:
        return colors.HexColor(c if c and c.startswith("#") else "#cccccc")
    except Exception:  # noqa: BLE001
        return colors.HexColor("#cccccc")


def _fit(cv, text, font, size, maxw, minsize=4.5):
    from reportlab.pdfbase.pdfmetrics import stringWidth
    while size > minsize and stringWidth(text, font, size) > maxw:
        size -= 0.25
    while stringWidth(text, font, size) > maxw and len(text) > 3:
        text = text[:-2] + "…"
    cv.setFont(font, size)
    return text


def _temps(f):
    parts = []
    if f.get("nozzle_min") or f.get("nozzle_max"):
        parts.append(f"Dyse {f.get('nozzle_min') or ''}–{f.get('nozzle_max') or ''} °C".replace("– ", " ").replace(" – ", ""))
    if f.get("bed_min") or f.get("bed_max"):
        parts.append(f"Plade {f.get('bed_min') or ''}–{f.get('bed_max') or ''} °C")
    if f.get("chamber"):
        parts.append(f"Kammer {f['chamber']} °C")
    return "  ·  ".join(parts)


def _dry(f):
    if not f.get("dry_temp"):
        return ""
    t = f.get("dry_time")
    return f"Tørres {f['dry_temp']} °C" + (f" i {t/60:.0f} t" if t and t >= 60 else (f" i {t} min" if t else ""))


# Brother P-touch can't print right to the edges of the tape: vertical margin (mm) per tape width.
# From the PT-P900 print area (pins over the tape, 360 dpi) plus 0.25 mm to spare:
# 12 mm tape: 150 pins = 10.6 mm printable -> 0.7 mm unprintable each side; 18: 234 pins; 24: 320 pins; 36: 454 pins.
TAPE_MARGIN = {12: 0.95, 18: 1.0, 24: 0.95, 36: 2.25}


def _spool_label_plan(s, f, tape):
    """Text lines and sizes for a spool label, and how long the label must be (mm) to hold them.
    The printer prints at 360 dpi, so small text is sharp: a long name is split over two lines rather than
    making the label long."""
    from reportlab.lib.units import mm
    from reportlab.pdfbase.pdfmetrics import stringWidth
    H = tape * mm
    m = TAPE_MARGIN.get(tape, 1.4) * mm
    q = min(H - 2 * m, 24 * mm)
    name = f"{f['brand']} {f['name']}".strip()
    # the K-number big and bold; the material after it, smaller and plain, so the two can't be mixed up
    # every label carries the owner's short label name (Settings → Sharing → Name on labels) in a black strip at the far left, so a
    # spool lent to a friend with the same K-numbers can never be mixed up – the label is printed before anyone knows
    # it will be lent. No name set: no strip.
    with tx() as c:
        owner = (_meta(c, "label_name") or "").strip()
    code_line = ("CODE", (spool_code(s["id"]), f["type"] or ""), 1.6)
    extra = [("Helvetica", t, 1.0) for t in _print_lines(f)] if tape > 12 else []
    if tape == 18:
        extra = extra[:2]

    def plan(name_lines):
        lines = [("Helvetica-Bold", t, 1.15) for t in name_lines] + [code_line] + extra
        # the same sizes on every label of a tape width: room is always made for a two-line name, so a short name
        # doesn't blow up the K-number (a one-line name is centred in the height instead)
        unit = (H - 2 * m) / (2 * 1.15 + 1.6 + sum(w for _, _, w in extra))
        sizes = [min(unit * w * 0.8, 13 * w / 1.35) for _, _, w in lines]
        small = [sz for (_, _, w), sz in zip(lines, sizes) if w == 1.0]
        if small:
            sizes = [min(small) if w == 1.0 else sz for (_, _, w), sz in zip(lines, sizes)]
        def wid(fnt, t, sz):
            if fnt == "CODE":
                return stringWidth(t[0], KFONT, sz) + 2 * sz * 0.22 + (stringWidth("  " + t[1], "Helvetica", sz * 0.6) if t[1] else 0)
            return stringWidth(t, fnt, sz)
        width = max(wid(fnt, t, sz) for (fnt, t, _), sz in zip(lines, sizes))
        return lines, sizes, unit, width

    # always the same layout: the brand on the first line, the filament's own name on the second – the same on every label
    brand, fname = (f["brand"] or "").strip(), (f["name"] or "").strip()
    if brand and fname:
        best = plan([brand, fname])
    else:
        best = plan([name])
        words = name.split()
        if len(words) > 1 and best[3] > 40 * mm:          # no brand and a long name: two lines, split where it is most even
            best = min((plan([" ".join(words[:i]), " ".join(words[i:])]) for i in range(1, len(words))), key=lambda p: p[3])
    lines, sizes, unit, width = best
    # the owner's name reads upwards, white in a black strip at the far left – the whole height of the label
    strip = (H - 2 * m) * 0.24 if owner else 0
    length_mm = (0.8 * mm + (strip + 1.6 * mm if owner else 0) + width + 2 * mm + q + 0.8 * mm) / mm      # the printer adds its own margin in the ends
    spare = (H - 2 * m) - unit * sum(w for _, _, w in lines)
    return {"lines": lines, "sizes": sizes, "unit": unit, "m": m, "q": q, "top": spare / 2, "owner": owner, "strip": strip,
            "length_mm": max(25.0, min(150.0, length_mm))}


def _draw_spool_label(cv, s, f, request, tape, length):
    """One spool label on the current page of `cv` (the page size must already be set)."""
    from reportlab.lib.units import mm
    from reportlab.pdfbase.pdfmetrics import stringWidth
    pl = _spool_label_plan(s, f, tape)
    H, W = tape * mm, (length or pl["length_mm"]) * mm
    m, q, unit = pl["m"], pl["q"], pl["unit"]
    cv.drawImage(_qr(f"{base_url(request)}/#/spool/{s['id']}"), W - 0.8 * mm - q, (H - q) / 2, q, q)
    cv.setFillColorRGB(0, 0, 0)
    # (no colour box: the tape printer only prints black, so it came out as an empty frame)
    x, maxw = 0.8 * mm, W - 1.6 * mm - q - 2 * mm
    if pl.get("owner"):
        sw_, oh = pl["strip"], H - 2 * m
        cv.roundRect(x, m, sw_, oh, sw_ * 0.18, stroke=0, fill=1)
        osz = min(sw_ * 0.66, 11.0)
        while osz > 3 and stringWidth(pl["owner"], "Helvetica-Bold", osz) > oh - sw_ * 0.5:
            osz -= 0.25
        cv.saveState()
        cv.setFillColorRGB(1, 1, 1); cv.setFont("Helvetica-Bold", osz)
        cv.translate(x + sw_ / 2 + osz * 0.36, m + oh / 2); cv.rotate(90)
        cv.drawCentredString(0, 0, _fit(cv, pl["owner"], "Helvetica-Bold", osz, oh - sw_ * 0.5))
        cv.restoreState()
        x += sw_ + 1.6 * mm; maxw -= sw_ + 1.6 * mm
    y = H - m - pl.get("top", 0)
    for (font, text, w), sz in zip(pl["lines"], pl["sizes"]):
        y -= unit * w
        if font != "CODE":
            cv.setFont(font, sz)
        if font == "CODE":
            # K-number in a frame, so it stands out as the spool's id; the material after it, small and plain
            code, typ = text[0], text[1]
            pad, base = sz * 0.22, y + unit * w * 0.22
            cw = stringWidth(code, KFONT, sz)
            cv.setLineWidth(max(0.5, sz * 0.06))
            cap, vpad = sz * (0.70 if KFONT != "Helvetica-Bold" else 0.72), sz * 0.21   # the K's height above the baseline: the same air all round
            cv.roundRect(x, base - vpad, cw + 2 * pad, cap + 2 * vpad, sz * 0.12, stroke=1, fill=0)
            _draw_k(cv, x + pad, base, code, sz)
            tx_ = x + cw + 2 * pad
            if typ:
                cv.setFont("Helvetica", sz * 0.6)
                t2 = _fit(cv, "  " + typ, "Helvetica", sz * 0.6, maxw - cw - 2 * pad)
                cv.drawString(tx_, base, t2)
                tx_ += stringWidth(t2, "Helvetica", sz * 0.6)
            continue
        cv.drawString(x, y + unit * w * 0.22, _fit(cv, text, font, sz, maxw))


# K-numbers are a brand: the same rounded letters (Varela Round, SIL OFL – a free VAG Rounded look) in the app and on labels
KFONT = "Helvetica-Bold"
try:
    from reportlab.pdfbase import pdfmetrics as _pm
    from reportlab.pdfbase.ttfonts import TTFont as _TTF
    _pm.registerFont(_TTF("KOCH-K", os.path.join(HERE, "fonts", "VarelaRound-Regular.ttf")))
    KFONT = "KOCH-K"
except Exception as _e:  # noqa: BLE001
    print("K-number font missing – labels use Helvetica:", _e)


def _draw_k(cv, x, base, code, sz):
    """The K-number, slightly heavier than the font's one weight (fill + a thin outline), like the app shows it."""
    if KFONT == "Helvetica-Bold":
        cv.setFont(KFONT, sz)
        cv.drawString(x, base, code)
        return
    t = cv.beginText(x, base)
    t.setFont(KFONT, sz)
    t.setTextRenderMode(2)            # fill and stroke
    cv.saveState()
    cv.setLineWidth(sz * 0.045)
    cv.setLineJoin(1)
    t.textOut(code)
    cv.drawText(t)
    cv.restoreState()


def _print_lines(f):
    """Print settings for the spool label, in English, one per line."""
    out = []
    def rng(a, b):
        return f"{a}–{b}" if a and b and a != b else str(a or b)
    if f.get("nozzle_min") or f.get("nozzle_max"):
        out.append(f"Nozzle {rng(f.get('nozzle_min'), f.get('nozzle_max'))} °C")
    if f.get("bed_min") or f.get("bed_max"):
        out.append(f"Bed {rng(f.get('bed_min'), f.get('bed_max'))} °C")
    if f.get("chamber") or f.get("chamber_min"):
        out.append(f"Chamber {f.get('chamber') or f.get('chamber_min')} °C")
    if f.get("dry_temp"):
        t = f.get("dry_time")
        out.append(f"Dry {f['dry_temp']} °C" + (f" / {t/60:.0f} h" if t and t >= 60 else (f" / {t} min" if t else "")))
    return out


def _label_size(tape, length):
    from reportlab.lib.units import mm
    tape = tape if tape in (12, 18, 24, 36) else 24
    return tape, max(40, min(150, length)), (max(40, min(150, length)) * mm, tape * mm)


@app.get("/label/spool/{sid}.pdf")
def label_spool(sid: int, request: Request, tape: int = 24, length: int = 0):
    """Label for one spool, sized for Brother P-touch TZe tape (tape = width in mm: 12, 18, 24 or 36)."""
    from reportlab.pdfgen import canvas
    with tx() as c:
        s = one(c, "SELECT * FROM spools WHERE id=?", sid)
        if not s:
            raise HTTPException(404)
        f = one(c, "SELECT * FROM filaments WHERE id=?", s["filament_id"])
    from reportlab.lib.units import mm
    tape = tape if tape in (12, 18, 24, 36) else 24
    length = length or _spool_label_plan(s, f, tape)["length_mm"]       # 0 = as long as the text needs
    buf = io.BytesIO()
    cv = canvas.Canvas(buf, pagesize=(length * mm, tape * mm))
    cv.setTitle(f"{spool_code(sid)} {f['brand']} {f['name']}")
    _draw_spool_label(cv, s, f, request, tape, length)
    cv.showPage()
    cv.save()
    return Response(buf.getvalue(), media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{spool_code(sid)}.pdf"'})


# ------------------------------------------------------------------ label print queue (new spools wait here)
def _queue_rows(c):
    out = []
    for r in c.execute("""SELECT s.id, s.label_q, s.remaining_g, s.created, f.brand, f.name, f.type, f.color, s.location_id
                          FROM spools s JOIN filaments f ON f.id=s.filament_id WHERE s.label_q>0 ORDER BY s.id"""):
        d = dict(r)
        out.append({"id": d["id"], "code": spool_code(d["id"]), "sel": d["label_q"] == 1, "brand": d["brand"], "name": d["name"],
                    "type": d["type"], "color": d["color"], "location": loc_label(c, d["location_id"]) or "", "created": d["created"]})
    return out


@app.get("/api/labels/queue")
def label_queue():
    with tx() as c:
        return {"items": _queue_rows(c), "auto": (_meta(c, "label_auto") or "1") == "1"}


@app.post("/api/labels/queue")
def label_queue_change(body: dict = Body(...)):
    """{"add": [ids]} put spools in the queue, {"sel": {id: true/false}} tick/untick, {"remove": [ids]} take out
    (also after printing), {"auto": true/false} new spools go in the queue by themselves."""
    with tx() as c:
        for i in body.get("add", []):
            c.execute("UPDATE spools SET label_q=1 WHERE id=?", (int(i),))
        for i, on in (body.get("sel") or {}).items():
            c.execute("UPDATE spools SET label_q=? WHERE id=? AND label_q>0", (1 if on else 2, int(i)))
        for i in body.get("remove", []):
            c.execute("UPDATE spools SET label_q=0 WHERE id=?", (int(i),))
        if "auto" in body:
            _set_meta(c, "label_auto", "1" if body["auto"] else "0")
        return {"items": _queue_rows(c), "auto": (_meta(c, "label_auto") or "1") == "1"}


@app.get("/label/queue.pdf")
def label_queue_pdf(request: Request, tape: int = 24, length: int = 0, ids: str = ""):
    """All ticked labels in the queue (or the given ids) as one PDF, one label per page – print it in one go.
    Each label is as long as its own text needs (length 0)."""
    from reportlab.pdfgen import canvas
    from reportlab.lib.units import mm
    tape = tape if tape in (12, 18, 24, 36) else 24
    with tx() as c:
        want = [int(x) for x in ids.split(",") if x.strip().isdigit()] or [r["id"] for r in c.execute("SELECT id FROM spools WHERE label_q=1 ORDER BY id")]
        pairs = []
        for sid in want:
            s = one(c, "SELECT * FROM spools WHERE id=?", sid)
            if s:
                pairs.append((s, one(c, "SELECT * FROM filaments WHERE id=?", s["filament_id"])))
    if not pairs:
        raise HTTPException(404, "Ingen labels valgt i køen")
    buf = io.BytesIO()
    cv = canvas.Canvas(buf)
    cv.setTitle(f"KOCH Spool labels ({len(pairs)})")
    for s, f in pairs:
        ln = length or _spool_label_plan(s, f, tape)["length_mm"]
        cv.setPageSize((ln * mm, tape * mm))
        _draw_spool_label(cv, s, f, request, tape, ln)
        cv.showPage()
    cv.save()
    return Response(buf.getvalue(), media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="labels-{len(pairs)}.pdf"'})


@app.get("/label/locations.pdf")
def label_locations_pdf(request: Request, tape: int = 24, ids: str = ""):
    """Several location labels in one PDF, one per page (e.g. every box in a room)."""
    import pypdfium2 as pdfium
    lids = [int(x) for x in re.findall(r"\d+", ids or "")][:200]
    if not lids:
        raise HTTPException(400, "Ingen placeringer valgt")
    with _PDFIUM_LOCK:
        out = pdfium.PdfDocument.new()
        for lid in lids:
            src = pdfium.PdfDocument(label_location_tape(lid, request, tape, 70).body)
            out.import_pages(src)
            src.close()
        b = io.BytesIO()
        out.save(b)
        out.close()
    return Response(b.getvalue(), media_type="application/pdf", headers={"Content-Disposition": 'inline; filename="locations.pdf"'})


@app.get("/label/location/{lid}/tape.pdf")
def label_location_tape(lid: int, request: Request, tape: int = 24, length: int = 70):
    """Shelf/box label on Brother P-touch tape: placement name, room and a QR code – no list of contents,
    so it stays right when spools are moved (the QR always shows what is there now)."""
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase.pdfmetrics import stringWidth
    with tx() as c:
        loc = one(c, "SELECT l.*, r.name room FROM locations l LEFT JOIN rooms r ON r.id=l.room_id WHERE l.id=?", lid)
        if not loc:
            raise HTTPException(404)
    tape, length, (W, H) = _label_size(tape, length)
    m = TAPE_MARGIN.get(tape, 1.4) * mm
    buf = io.BytesIO()
    cv = canvas.Canvas(buf, pagesize=(W, H))
    cv.setTitle(f"{loc.get('room') or ''} {loc['name']}".strip())
    q = H - 2 * m
    cv.drawImage(_qr(f"{base_url(request)}/#/location/{lid}"), W - m - q, m, q, q)
    maxw = W - 2 * m - q - 3 * mm
    with tx() as c:
        extra = _loc_extra(c, loc)
        area = (one(c, "SELECT name FROM areas WHERE id=?", loc.get("area_id")) or {}).get("name") if loc.get("area_id") else ""
    lines = [("Helvetica-Bold", loc["name"])]
    if extra and not extra.startswith("#"):          # same name as another place in the room: the note tells them apart
        lines.append(("Helvetica", extra))
    if (area or loc.get("room")) and tape >= 12:
        lines.append(("Helvetica", " · ".join(v for v in (area, loc.get("room")) if v)))
    n = len(lines)
    big = min((H - 2 * m) * (0.62 if n > 1 else 0.8) / (mm / 2.835), 26)
    sizes = []
    for i, (font, text) in enumerate(lines):
        sz = big if i == 0 else big * 0.55
        while sz > 4.5 and stringWidth(text, font, sz) > maxw:
            sz -= 0.25
        sizes.append(sz)
    total = sum(sizes) * 1.15
    y = (H + total) / 2
    for (font, text), sz in zip(lines, sizes):
        y -= sz * 1.15
        cv.setFont(font, sz)
        cv.drawString(m, y + sz * 0.2, _fit(cv, text, font, sz, maxw))
    cv.showPage()
    cv.save()
    return Response(buf.getvalue(), media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="placering-{lid}.pdf"'})


@app.get("/label/text.pdf")
def label_text(t: str = "", tape: int = 24):
    """A quick label with your own text (Settings → Label printer): up to three lines, as big as the tape allows,
    the label as long as the text needs (40–150 mm)."""
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase.pdfmetrics import stringWidth
    lines = [ln.strip() for ln in str(t or "").replace("\r", "").split("\n") if ln.strip()][:3]
    if not lines:
        raise HTTPException(400, "Skriv teksten til labelen")
    tape = tape if tape in (12, 18, 24, 36) else 24
    H = tape * mm
    m = TAPE_MARGIN.get(tape, 1.4) * mm
    n = len(lines)
    sz = (H - 2 * m) / (n * 1.18) / 0.72 * 0.72          # one size for all lines: as tall as the tape allows
    sz = min(sz, (H - 2 * m) / n * 0.95)
    widest = max(stringWidth(ln, "Helvetica-Bold", sz) for ln in lines)
    if widest > 146 * mm:                                  # very long: smaller, so it fits on the longest label
        sz *= 146 * mm / widest
        widest = 146 * mm
    W = max(40 * mm, min(150 * mm, widest + 4 * mm))
    buf = io.BytesIO()
    cv = canvas.Canvas(buf, pagesize=(W, H))
    cv.setTitle(lines[0][:60])
    step = (H - 2 * m) / n
    for i, ln in enumerate(lines):
        cv.setFont("Helvetica-Bold", sz)
        base = H - m - step * (i + 1) + (step - sz * 0.72) / 2
        cv.drawString((W - stringWidth(ln, "Helvetica-Bold", sz)) / 2, base, ln)
    cv.showPage()
    cv.save()
    return Response(buf.getvalue(), media_type="application/pdf", headers={"Content-Disposition": 'inline; filename="label.pdf"'})


_PDFIUM_LOCK = threading.Lock()   # pdfium is not thread-safe: two renders at once crash the whole server


def _label_pages(request, src, dpi=360):
    """Render one of the label PDFs below to pictures: [(width mm, height mm, png bytes)]."""
    import pypdfium2 as pdfium
    u = urllib.parse.urlparse(src)
    q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
    tape, length = int(q.get("tape", 24) or 24), int(q.get("length", 0) or 0)
    m = re.fullmatch(r"/label/spool/(\d+)\.pdf", u.path) or re.fullmatch(r"/label/location/(\d+)/tape\.pdf", u.path) or re.fullmatch(r"/label/(queue|locations|text)\.pdf", u.path)
    if not m:
        raise HTTPException(400, "Ukendt label")
    if u.path.startswith("/label/spool/"):
        pdf = label_spool(int(m.group(1)), request, tape, length).body
    elif u.path.startswith("/label/location/"):
        pdf = label_location_tape(int(m.group(1)), request, tape, length or 70).body
    elif u.path == "/label/text.pdf":
        pdf = label_text(q.get("t", ""), tape).body
    elif u.path == "/label/locations.pdf":
        pdf = label_locations_pdf(request, tape, q.get("ids", "")).body
    else:
        pdf = label_queue_pdf(request, tape, length, q.get("ids", "")).body
    out = []
    with _PDFIUM_LOCK:
        doc = pdfium.PdfDocument(pdf)
        for page in doc:
            w, h = page.get_size()                               # points
            b = io.BytesIO()
            page.render(scale=dpi / 72, grayscale=True).to_pil().save(b, "PNG")
            out.append((w * 25.4 / 72, h * 25.4 / 72, b.getvalue()))
            page.close()
        doc.close()
    return out


# ------------------------------------------------------------------ Brother P-touch on the network: print straight from the server
def _brother(c):
    sh = _meta(c, "brother_shift")
    return {"host": (_meta(c, "brother_host") or os.environ.get("BROTHER_HOST", "")).strip(), "flip": _meta(c, "brother_flip") == "1",
            # the first test print on Henrik's PT-P900W (12 mm) sat ~1.8 mm too high on the tape
            "shift": float(sh) if sh not in (None, "") else 1.8,
            "margin": float(_meta(c, "brother_margin") or 1.0), "chain": _meta(c, "brother_chain") == "1",
            "half_cut": _meta(c, "brother_halfcut") == "1"}


def _cassette_key(st):
    """What a cassette reports – width, type and colour codes. A compatible (non-Brother) cassette may report the wrong colour."""
    cc = st.get("color_codes") or []
    return f"{st.get('width_mm')}/{st.get('media')}/{cc[0]}/{cc[1]}" if len(cc) == 2 else ""


def _brother_colorfix(st):
    """Apply the user's colour correction for this kind of cassette (saved per reported code)."""
    import brother_pt
    key = _cassette_key(st)
    if not key:
        return st
    with tx() as c:
        fixes = json.loads(_meta(c, "brother_colorfix") or "{}")
    fx = fixes.get(key)
    skip = {"ukendt", "anden farve", "rensetape", "ingen kassette / ukompatibel"}
    # [code, name] – the browser sends the code back (names get translated on the way)
    st = dict(st, cassette_key=key, colors={"tape": [[k, v] for k, v in brother_pt.TAPE_COLOR.items() if v not in skip],
                                              "text": [[k, v] for k, v in brother_pt.TEXT_COLOR.items() if v not in skip]})
    if fx:
        st.update(reported_tape=st.get("tape_color"), reported_text=st.get("text_color"), tape_color=fx["tape"], text_color=fx["text"],
                  tape_hex=brother_pt.COLOR_HEX.get(fx["tape"]), text_hex=brother_pt.COLOR_HEX.get(fx["text"]), color_fixed=True)
    return st


@app.post("/api/brother/colorfix")
def brother_colorfix(body: dict = Body(...)):
    """Save (or clear) the real colours of the cassette that is in the printer now."""
    import brother_pt
    with tx() as c:
        host = _brother(c)["host"]
    if not host:
        raise HTTPException(400, "Brother-printerens adresse er ikke sat")
    key = _cassette_key(brother_pt.status(host))
    if not key:
        raise HTTPException(400, "Printeren melder ikke kassettens farve, så der er intet at rette")
    with tx() as c:
        fixes = json.loads(_meta(c, "brother_colorfix") or "{}")
        if body.get("clear"):
            fixes.pop(key, None)
        else:
            try:
                tape, text = brother_pt.TAPE_COLOR[int(body.get("tape_code"))], brother_pt.TEXT_COLOR[int(body.get("text_code"))]
            except (TypeError, ValueError, KeyError):
                raise HTTPException(400, "Ukendt farve")
            fixes[key] = {"tape": tape, "text": text}
        _set_meta(c, "brother_colorfix", json.dumps(fixes))
    applog("brother", f"Kassette {key}: farve " + ("nulstillet" if body.get("clear") else f"rettet til {fixes[key]['text']} på {fixes[key]['tape']}"))
    return brother_get()


@app.get("/api/brother")
def brother_get():
    import brother_pt
    with tx() as c:
        cfg = _brother(c)
    out = {"host": cfg["host"], "flip": cfg["flip"], "shift": cfg["shift"], "margin": cfg["margin"], "chain": cfg["chain"], "half_cut": cfg["half_cut"], "configured": bool(cfg["host"])}
    if cfg["host"]:
        try:
            out["status"] = _brother_colorfix(brother_pt.status(cfg["host"]))
        except brother_pt.NoStatus as e:
            out["reachable"] = True
            out["note"] = f"Printeren er på netværket, men melder ikke, hvilken tape der sidder i ({e}). Vælg tapebredden selv ved labelen."
        except Exception as e:  # noqa: BLE001
            out["error"] = f"Brother-printeren svarer ikke på {cfg['host']} ({e.__class__.__name__}: {e}) – er den tændt og på netværket?"
    return out


@app.put("/api/brother")
def brother_put(body: dict = Body(...)):
    with tx() as c:
        if "host" in body:
            _set_meta(c, "brother_host", str(body["host"] or "").strip())
        if "flip" in body:
            _set_meta(c, "brother_flip", "1" if body["flip"] else "0")
        if "margin" in body:
            v = clean_field("density", body["margin"])
            _set_meta(c, "brother_margin", str(max(1.0, min(20.0, v))) if v is not None else "")
        if "half_cut" in body:
            _set_meta(c, "brother_halfcut", "1" if body["half_cut"] else "0")
        if "chain" in body:
            _set_meta(c, "brother_chain", "1" if body["chain"] else "0")
        if "shift" in body:
            v = clean_field("density", body["shift"])
            _set_meta(c, "brother_shift", str(max(-5.0, min(5.0, v))) if v is not None else "")
    out = {}
    with tx() as c:
        host = _brother(c)["host"]
    if host:
        import brother_pt
        try:
            _, lines = brother_pt.probe(host)
        except Exception as e:  # noqa: BLE001
            lines = [f"Diagnose fejlede: {e}"]
        for ln in lines:
            applog("brother", f"Statustest {host} – {ln}")
        out["probe"] = lines
    return {**brother_get(), **out}


@app.post("/api/brother/print")
def brother_print(request: Request, body: dict = Body(...)):
    """{"src": "/label/spool/7.pdf"} – asks the printer which tape is loaded, makes the label(s) for that tape and prints."""
    import brother_pt
    from PIL import Image
    with tx() as c:
        cfg = _brother(c)
    if not cfg["host"]:
        raise HTTPException(400, "Brother-printerens adresse er ikke sat (Indstillinger)")
    u0 = urllib.parse.urlparse(str(body.get("src", "")))
    chosen = int((urllib.parse.parse_qs(u0.query).get("tape") or [24])[0] or 24)
    try:
        st = brother_pt.status(cfg["host"])
    except brother_pt.NoStatus:
        # it prints, but doesn't tell which tape is in: use the width chosen in the app
        st = {"width_mm": chosen, "tape_mm": chosen, "media": 0x01, "media_name": "valgt i appen", "errors": []}
    except Exception as e:  # noqa: BLE001
        applog("labels", f"Brother svarer ikke på {cfg['host']}: {e.__class__.__name__}: {e}", "error")
        raise HTTPException(502, f"Brother-printeren svarer ikke på {cfg['host']} – er den tændt og på netværket? ({e.__class__.__name__}: {e})")
    if st["errors"]:
        raise HTTPException(409, "Brother: " + ", ".join(st["errors"]))
    w = st["width_mm"]
    if w not in (12, 18, 24, 36):
        raise HTTPException(409, f"Der sidder {st['tape_mm']} mm tape i – labels kan laves på 12, 18, 24 og 36 mm")
    u = urllib.parse.urlparse(str(body.get("src", "")))
    q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
    q["tape"] = str(w)
    src = u.path + "?" + urllib.parse.urlencode(q)
    left, pins = brother_pt.PINS[w]
    pics = []
    for _, _, png in _label_pages(request, src, dpi=brother_pt.DPI):
        im = Image.open(io.BytesIO(png))
        top = max(0, (im.height - pins) // 2)            # keep the middle: the printable part of the tape
        pics.append(im.crop((0, top, im.width, top + pins)) if im.height > pins else im)
    try:
        n = brother_pt.print_pages(cfg["host"], pics, w, st["media"] if st["media"] in (0x01, 0x03, 0x04) else 0x01, cfg["flip"], cfg["shift"], cfg["margin"], cfg["chain"], cfg["half_cut"])
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Kunne ikke sende til Brother: {e}")
    return {"ok": True, "labels": len(pics), "tape_mm": w, "media": st["media_name"], "bytes": n}


@app.get("/label/preview.png")
def label_preview(request: Request, src: str, n: int = 0):
    """Preview of a label as it will be printed (black and white, real proportions)."""
    import brother_pt
    from PIL import Image, ImageDraw
    pages = _label_pages(request, src, dpi=300)
    w_mm, h_mm, png = pages[min(max(n, 0), len(pages) - 1)]
    tape = int(round(h_mm))
    if tape not in brother_pt.PINS:
        return Response(png, media_type="image/png", headers={"Cache-Control": "no-store"})
    # mark what the tape printer can't print (top and bottom strips): anything there is lost on the label
    im = Image.open(io.BytesIO(png)).convert("RGB")
    printable_mm = brother_pt.PINS[tape][1] * 25.4 / brother_pt.DPI
    edge = round((h_mm - printable_mm) / 2 / h_mm * im.height)
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for y0, y1 in ((0, edge), (im.height - edge, im.height)):
        d.rectangle([0, y0, im.width, y1], fill=(232, 89, 12, 45))
    for y in (edge, im.height - edge - 1):
        for x in range(0, im.width, 14):
            d.line([x, y, x + 7, y], fill=(232, 89, 12, 200), width=1)
    im = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
    b = io.BytesIO()
    im.save(b, "PNG")
    return Response(b.getvalue(), media_type="image/png", headers={"Cache-Control": "no-store"})


@app.get("/label/print")
def label_print(request: Request, src: str):
    """A print page for one of the label PDFs below: each label as a picture on a page of exactly the label's size,
    with no page break after the last one. Printing this from the browser gives exactly one label per label –
    printing the PDF itself made the browser send an extra, empty page to the tape printer."""
    import base64
    pages = [(w, h, base64.b64encode(png).decode()) for w, h, png in _label_pages(request, src)]
    css = "".join(f"@page p{i} {{ size: {w:.2f}mm {h:.2f}mm; margin: 0; }}\n.p{i} {{ page: p{i}; width: {w:.2f}mm; height: {h:.2f}mm; }}\n.p{i} img {{ width: {w:.2f}mm; height: {h:.2f}mm; }}\n"
                  for i, (w, h, _) in enumerate(pages))
    body = "".join(f'<div class="p p{i}"><img src="data:image/png;base64,{d}"></div>' for i, (_, _, d) in enumerate(pages))
    W, H = pages[0][0], pages[0][1]
    html_doc = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Labels</title><style>
@page {{ size: {W:.2f}mm {H:.2f}mm; margin: 0; }}
{css}
html, body {{ margin: 0; padding: 0; }}
.p {{ overflow: hidden; break-after: page; }}
.p:last-child {{ break-after: auto; }}
.p img {{ display: block; }}
@media screen {{ body {{ background: #888; }} .p {{ background: #fff; margin: 4mm; }} }}
</style></head><body>{body}</body></html>"""
    return Response(html_doc, media_type="text/html", headers={"Cache-Control": "no-store"})


@app.get("/label/location/{lid}.pdf")
def label_location(lid: int, request: Request):
    """Shelf/box label for a Zebra 4x6\" shipping label (101.6 x 152.4 mm), listing what is stored there."""
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    with tx() as c:
        loc = one(c, "SELECT l.*, r.name room FROM locations l LEFT JOIN rooms r ON r.id=l.room_id WHERE l.id=?", lid)
        if not loc:
            raise HTTPException(404)
        sp = [spool_out(c, s) for s in c.execute("""SELECT s.* FROM spools s JOIN filaments f ON f.id=s.filament_id
            WHERE s.location_id=? AND s.status='active' ORDER BY f.type, f.brand, f.name""", (lid,)).fetchall()]
    W, H = 101.6 * mm, 152.4 * mm
    m = 5 * mm
    buf = io.BytesIO()
    cv = canvas.Canvas(buf, pagesize=(W, H))
    cv.setTitle(loc["name"])
    q = 30 * mm
    cv.drawImage(_qr(f"{base_url(request)}/#/location/{lid}"), W - m - q, H - m - q, q, q)
    t = _fit(cv, loc["name"], "Helvetica-Bold", 26, W - 3 * m - q)
    cv.drawString(m, H - m - 11 * mm, t)
    cv.setFont("Helvetica", 10)
    cv.drawString(m, H - m - 18 * mm, (f"{loc['room']} · " if loc.get("room") else "") + f"{len(sp)} {T('ruller', 'spools')} · {sum(s['remaining_g'] or 0 for s in sp)/1000:.1f} kg")
    if loc.get("notes"):
        cv.drawString(m, H - m - 24 * mm, _fit(cv, loc["notes"], "Helvetica", 10, W - 3 * m - q))
    y = H - m - q - 8 * mm
    cv.setLineWidth(0.5)
    cv.line(m, y + 5 * mm, W - m, y + 5 * mm)
    for s in sp:
        if y < m + 4 * mm:
            cv.setFont("Helvetica-Oblique", 9)
            cv.drawString(m, y, T("… flere ruller – se appen", "… more spools – see the app"))
            break
        f = s["filament"]
        cv.setFillColor(_hex(f.get("color")))
        cv.rect(m, y - 0.5 * mm, 4 * mm, 4 * mm, stroke=1, fill=1)
        cv.setFillColorRGB(0, 0, 0)
        cv.setFont("Helvetica-Bold", 9)
        cv.drawString(m + 6 * mm, y, s["code"])
        txt = _fit(cv, f"{f['type']} · {f['brand']} {f['name']}", "Helvetica", 9, W - 2 * m - 40 * mm)
        cv.drawString(m + 20 * mm, y, txt)
        cv.setFont("Helvetica", 9)
        cv.drawRightString(W - m, y, f"{(s['remaining_g'] or 0):.0f} g")
        y -= 6.2 * mm
    cv.showPage()
    cv.save()
    return Response(buf.getvalue(), media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="placering-{lid}.pdf"'})



# ------------------------------------------------------------------ Part-DB import (read filaments already kept in Part-DB)
PARTDB_URL_ENV = os.environ.get("PARTDB_URL", "").rstrip("/")
PARTDB_URL = PARTDB_URL_ENV          # an address typed in the app (meta 'partdb_url') wins over the stack's PARTDB_URL
PARTDB_TOKEN_ENV = os.environ.get("PARTDB_TOKEN", "").strip()
PARTDB_TOKEN = PARTDB_TOKEN_ENV      # a token pasted in the app (meta 'partdb_token') wins: kept on the server, never sent back, not in backups


def _partdb_url_load():
    global PARTDB_URL, PARTDB_TOKEN
    try:
        with tx() as c:
            PARTDB_URL = (_meta(c, "partdb_url") or "").rstrip("/") or PARTDB_URL_ENV
            PARTDB_TOKEN = (_meta(c, "partdb_token") or "").strip() or PARTDB_TOKEN_ENV
    except Exception:  # noqa: BLE001 – the database may not be ready yet at import time
        PARTDB_URL, PARTDB_TOKEN = PARTDB_URL_ENV, PARTDB_TOKEN_ENV


@app.get("/api/partdb/url")
def partdb_url_get():
    with tx() as c:
        own, own_tok = _meta(c, "partdb_url") or "", bool(_meta(c, "partdb_token"))
    return {"url": PARTDB_URL, "own": own, "stack": PARTDB_URL_ENV, "token": bool(PARTDB_TOKEN), "host": _pdb_public(),
            "token_from": "app" if own_tok else ("stack" if PARTDB_TOKEN_ENV else "")}


@app.put("/api/partdb/url")
def partdb_url_put(body: dict = Body(...)):
    u = str(body.get("url") or "").strip().rstrip("/")
    if u and not re.match(r"^https?://[^\s/]+(:\d+)?(/\S*)?$", u):
        raise HTTPException(400, "Skriv en adresse som http://192.168.1.10:8080")
    h = str(body.get("host") or "").strip().lower()
    h = re.sub(r"^https?://", "", h).split("/")[0]
    if h and not re.match(r"^[a-z0-9.-]+(:\d+)?$", h):
        raise HTTPException(400, "Navnet skal være som partdb.example.com")
    with tx() as c:
        _set_meta(c, "partdb_url", u)
        if "host" in body:
            _set_meta(c, "partdb_public_host", h)
        tok = str(body.get("token") or "").strip()
        if tok:
            _set_meta(c, "partdb_token", tok[:400])
        elif body.get("clear_token"):
            _set_meta(c, "partdb_token", "")
    _partdb_url_load()
    _demo_pdb.clear()
    applog("partdb", f"Part-DB's adresse sat til {PARTDB_URL or '(ingen)'}" + ("" if u else " (fra stakken)"))
    return partdb_url_get()


_partdb_url_load()


def _pdb_public():
    """Part-DB's public name (e.g. partdb.example.com) – Part-DB often only answers to that name ("trusted hosts"),
    so a call to its internal address still says that name. Remembered once seen in the stack's PARTDB_URL."""
    import urllib.parse
    with tx() as c:
        own = _meta(c, "partdb_public_host") or ""
    if own:
        return own
    h = urllib.parse.urlparse(PARTDB_URL_ENV).hostname or ""
    return h if h and not re.match(r"^[\d.]+$|^localhost$", h) else ""


def _pdb(path, raw=False):
    import urllib.parse
    pub = _pdb_public()
    if pub and PARTDB_URL:
        with tx() as c:
            if _meta(c, "partdb_public_host") != pub and urllib.parse.urlparse(PARTDB_URL_ENV).hostname == pub:
                _set_meta(c, "partdb_public_host", pub)
    url = path if path.startswith("http") else PARTDB_URL + path
    u = urllib.parse.urlparse(url)
    if pub and u.hostname == pub and PARTDB_URL and urllib.parse.urlparse(PARTDB_URL).hostname != pub:
        url = PARTDB_URL + (u.path or "") + (f"?{u.query}" if u.query else "")   # Part-DB's own links to its public name go inside too
    hdr = {"Authorization": f"Bearer {PARTDB_TOKEN}", "Accept": "application/json", "User-Agent": APP_NAME}
    if pub and urllib.parse.urlparse(url).hostname != pub:
        hdr["Host"] = pub
    req = urllib.request.Request(url, headers=hdr)
    try:
        r = urllib.request.urlopen(req, timeout=20)
    except urllib.error.HTTPError as e:
        body = e.read()[:400].decode("utf-8", "replace")
        why = re.sub(r"<[^>]+>", " ", body)
        why = re.sub(r"\s+", " ", why).strip()[:160]
        raise RuntimeError(f"HTTP {e.code} fra Part-DB" + (f" ({why})" if why else "")
                           + (" – Part-DB svarer måske kun på sit navn: skriv det under Indstillinger → Kilder → Navn Part-DB svarer på" if e.code == 400 else "")) from None
    with r:
        data, final, ctype = r.read(), r.geturl(), r.headers.get("Content-Type", "")
    if not raw and ("cloudflareaccess.com" in final or "/cdn-cgi/access" in final or "text/html" in ctype or data.lstrip()[:1] == b"<"):
        # a login page came back instead of Part-DB's API – typically Cloudflare Access in front of a public Part-DB address
        raise RuntimeError(f"Part-DB-adressen ({PARTDB_URL}) svarer med en login-side i stedet for Part-DB"
                           + (" (Cloudflare Access)" if "access" in final else "")
                           + " – skriv den interne adresse under Indstillinger → Kilder → Part-DB's adresse, fx http://192.168.1.10:8080")
    return data if raw else json.loads(data)


def _pdb_items(d):
    if isinstance(d, list):
        return d
    return d.get("hydra:member") or d.get("member") or []


class _Res:
    """Resolve Part-DB IRIs like /api/categories/5 (cached)."""
    def __init__(self):
        self.cache = {}

    def get(self, v):
        if isinstance(v, dict):
            return v
        if isinstance(v, str) and v.startswith("/api/"):
            if v not in self.cache:
                try:
                    self.cache[v] = _pdb(v)
                except Exception:  # noqa: BLE001
                    self.cache[v] = {}
            return self.cache[v]
        return {}

    def name(self, v):
        return (self.get(v) or {}).get("name") or ""


def _num(v):
    try:
        return float(str(v).replace(",", ".")) if v not in (None, "") else None
    except ValueError:
        return None


def _param_map(params, res):
    out = {}
    for p in params or []:
        p = res.get(p) if not isinstance(p, dict) else p
        n = (p.get("name") or "").lower()
        lo, hi, typ = _num(p.get("value_min")), _num(p.get("value_max")), _num(p.get("value_typical"))
        txt = p.get("value_text") or ""
        val = typ if typ is not None else (lo if lo is not None else _num(txt))
        def rng(a, b):
            if lo is not None or hi is not None:
                out[a], out[b] = int(lo or hi), int(hi or lo)
            elif val is not None:
                out[a] = out[b] = int(val)
        if any(k in n for k in ("dyse", "nozzle", "print temp", "printtemp", "hotend", "ekstruder")):
            rng("nozzle_min", "nozzle_max")
        elif any(k in n for k in ("bed", "plade", "seng", "plate")):
            rng("bed_min", "bed_max")
        elif any(k in n for k in ("kammer", "chamber")):
            out["chamber"] = int(val) if val is not None else None
        elif any(k in n for k in ("tør", "dry")) and "tid" not in n and "time" not in n:
            out["dry_temp"] = int(val) if val is not None else None
        elif "diameter" in n or n in ("ø", "dia"):
            out["diameter"] = val
        elif "densit" in n:
            out["density"] = val
        elif any(k in n for k in ("farve", "color", "colour")):
            m = re.search(r"#[0-9a-fA-F]{6}", txt)
            if m:
                out["color"] = m.group(0)
            elif txt:
                out["color_name"] = txt
        elif any(k in n for k in ("vægt", "weight", "netto")) and val:
            out["nominal_g"] = val
    return {k: v for k, v in out.items() if v is not None}


def _guess_type(*texts):
    t = " ".join(texts).upper()
    for f in sorted(FAMILIES, key=len, reverse=True) + ["PA11", "PA12", "PA6"]:
        if re.search(rf"(?<![A-Z]){f}(?![A-Z])", t):
            return f
    return ""


def _catalog_match(brand, name):
    """Best catalog material for a Part-DB part. Tries with the manufacturer first, then on the name alone
    (Part-DB often says "Prusa Research" where the catalog says "Prusament")."""
    def best_for(toks, brand_filter):
        best, score = None, 0
        for m in catalog()["materials"]:
            if brand_filter and brand_filter not in m["brand"].lower() and m["brand"].lower() not in brand_filter:
                continue
            sc = sum(1 for t in toks if t in m["_s"])
            if sc > score or (sc == score and best and len(m["_s"]) < len(best["_s"])):
                best, score = m, sc
        return best if best and score >= max(2, len(toks) - 1) else None
    toks = [x for x in re.split(r"\W+", f"{brand} {name}".lower()) if len(x) > 1]
    name_toks = [x for x in re.split(r"\W+", name.lower()) if len(x) > 1]
    return (best_for(toks, (brand or "").lower()) if toks else None) or (best_for(name_toks, None) if len(name_toks) >= 3 else None)


@app.get("/api/import/partdb")
def partdb_preview(category: str = "", q: str = ""):
    """List parts from Part-DB mapped to filaments (nothing is saved). Needs PARTDB_URL and PARTDB_TOKEN."""
    if not PARTDB_URL or not PARTDB_TOKEN:
        raise HTTPException(400, "Part-DB er ikke sat op: skriv adresse og token under Indstillinger → Kilder → Import fra Part-DB")
    if not str(category).strip() and not q:
        raise HTTPException(400, "Vælg den kategori i Part-DB, der indeholder dine filamenter")
    res = _Res()
    # the category may be given as a name ("Filament"), a number (63) or a Part-DB link (.../category/63/parts)
    m = re.search(r"category/(\d+)", category) or re.fullmatch(r"\s*(\d+)\s*", category)
    cat_id = int(m.group(1)) if m else None
    # the chosen category and every category under it (filaments are often sorted into PLA, PETG … below "Filament")
    want, want_names = ({cat_id} if cat_id else set()), set()
    if cat_id:
        try:
            cl = partdb_categories()["items"]
            me = next((x for x in cl if str(x["id"]) == str(cat_id)), None)
            if me:
                want |= {int(x["id"]) for x in cl if str(x["id"]).isdigit() and (x["path"] == me["path"] or x["path"].startswith(me["path"] + " → "))}
                want_names = {x["path"].rsplit(" → ", 1)[-1].strip().lower() for x in cl if str(x["id"]).isdigit() and int(x["id"]) in want}
        except HTTPException:
            pass
        applog("partdb", f"Kategori {cat_id} med underkategorier: {len(want)} kategorier", ids=",".join(map(str, sorted(want))))
    parts, pages = [], 0

    def fetch(filt, label):
        """All pages for one query; logs the exact request and what Part-DB answered."""
        nonlocal pages
        got, page = [], 1
        while page <= 30:
            path = "/api/parts?" + urllib.parse.urlencode({"page": page, "itemsPerPage": 100, **filt, **({"name": q} if q else {})}, safe=",")
            d = _pdb(path)
            batch = _pdb_items(d)
            pages += 1
            total = d.get("hydra:totalItems", d.get("totalItems")) if isinstance(d, dict) else len(d)
            if page == 1:
                applog("partdb", f"Spurgte Part-DB ({label}): {path} → {len(batch)} parter" + (f" af {total} i alt" if total is not None else ""),
                       "info" if batch else "warn", svar=(", ".join(list(d)[:8]) if isinstance(d, dict) else "liste"))
            got += batch
            if len(batch) < 100:
                break
            page += 1
        return got

    try:
        if cat_id:
            # Part-DB's own filter: the category id, "++" = with all sub-categories
            parts = fetch({"category": f"{cat_id}++"}, "kategori med underkategorier")
            if not parts:
                parts = fetch({"category": ",".join(map(str, sorted(want)))}, "kategori-numre")
            if not parts:          # an older Part-DB without the filter: fetch everything and sort here
                parts = fetch({}, "alle parter – sorteres her")
        else:
            parts = fetch({}, "alle parter")
        seen, uniq = set(), []
        for p in parts:
            k = p.get("id") or p.get("@id") or id(p)
            if k not in seen:
                seen.add(k); uniq.append(p)
        parts = uniq
    except Exception as e:  # noqa: BLE001
        applog("partdb", f"Kunne ikke hente fra Part-DB ({PARTDB_URL}): {e}", "error", category=category, q=q)
        raise HTTPException(424, f"Kunne ikke hente fra Part-DB: {e}")
    applog("partdb", f"Hentede {len(parts)} parter fra Part-DB på {pages} side(r)", category=category, cat_id=cat_id, q=q)
    out, skipped, seen_cats = [], 0, {}
    with tx() as c:
        for p in parts:
            cat = res.name(p.get("category"))
            seen_cats[cat or "(ingen)"] = seen_cats.get(cat or "(ingen)", 0) + 1
            if cat_id:
                cv = p.get("category")
                ref = (cv.get("id") or cv.get("@id")) if isinstance(cv, dict) else cv
                tail = str(ref or "").rstrip("/").rsplit("/", 1)[-1]
                cid = int(tail) if tail.isdigit() else None
                # by id when Part-DB gives one, else by the category's name
                if not ((cid is not None and cid in want) or (cid is None and cat and cat.strip().lower() in want_names)):
                    skipped += 1
                    continue
            elif category and category.lower() not in cat.lower():
                skipped += 1
                continue
            brand = res.name(p.get("manufacturer"))
            name = p.get("name") or ""
            pm = _param_map(p.get("parameters"), res)
            typ = _guess_type(name, cat, p.get("description") or "")
            m = _catalog_match(brand, name)
            lots = []
            for l in p.get("partLots") or p.get("part_lots") or []:
                l = res.get(l) if not isinstance(l, dict) else l
                lots.append({"amount": l.get("amount"), "location": res.name(l.get("storage_location")),
                             "barcode": l.get("user_barcode") or l.get("vendor_barcode") or ""})
            unit = res.name(p.get("partUnit") or p.get("partunit"))
            links = []
            if p.get("manufacturer_product_url"):
                links.append({"kind": "product", "url": p["manufacturer_product_url"], "label": "Producentens produktside"})
            for od in p.get("orderdetails") or []:
                od = res.get(od) if not isinstance(od, dict) else od
                if od.get("supplier_product_url"):
                    pr = None
                    for pd in od.get("pricedetails") or []:
                        pd = res.get(pd) if not isinstance(pd, dict) else pd
                        pr = _num(pd.get("price"))
                        break
                    links.append({"kind": "buy", "url": od["supplier_product_url"], "label": res.name(od.get("supplier")) or "", "price": pr})
            imgs = []
            for a in p.get("attachments") or []:
                a = res.get(a) if not isinstance(a, dict) else a
                if a.get("picture") or re.search(r"\.(png|jpe?g|webp|gif)$", (a.get("external_url") or a.get("media_url") or ""), re.I):
                    if a.get("external_url"):
                        imgs.append({"url": a["external_url"]})
                    elif a.get("media_url"):
                        imgs.append({"partdb": a["media_url"]})
            pid = p.get("id") or (p.get("@id") or "").rsplit("/", 1)[-1]
            done = one(c, "SELECT id FROM filaments WHERE notes LIKE ?", f"%[Part-DB #{pid}]%")
            out.append({"partdb_id": pid, "name": name, "brand": brand, "category": cat, "type": typ or (m or {}).get("type", ""),
                        "description": p.get("description") or "", "params": pm, "lots": lots, "unit": unit,
                        "links": links, "images": imgs, "catalog": cat_public(m) if m else None,
                        "imported": done["id"] if done else None})
    with tx() as c:
        _set_meta(c, "partdb_cat", str(category))
    looks = lambda it: bool(it["type"] or it["catalog"] or re.search(r"filament|spool|rulle|1[.,]75|2[.,]85", f"{it['name']} {it['description']}", re.I))
    for it in out:
        it["filament_like"] = looks(it)
    fl = sum(1 for it in out if it["filament_like"])
    if skipped:
        applog("partdb", f"{skipped} parter sorteret fra: de ligger ikke i den valgte kategori", category=category,
               categories_seen="; ".join(f"{k} ({v})" for k, v in sorted(seen_cats.items(), key=lambda x: -x[1])[:12]))
    applog("partdb", f"{len(out)} parter i kategorien – {fl} ligner filament, {sum(1 for it in out if it['catalog'])} fundet i kataloget",
           "info" if out else "warn", category=category)
    for it in out:
        if not it["filament_like"]:
            applog("partdb", f"Skjult (ligner ikke filament – intet materiale, ingen katalog-match og ingen 'filament/1.75' i navn/beskrivelse): {it['name']}", "debug")
        elif not it["catalog"]:
            applog("partdb", f"Ikke i kataloget: {it['brand']} {it['name']} (materiale {it['type'] or '?'})", "debug")
    if not out and not parts:
        applog("partdb", "Part-DB returnerede ingen parter – tjek at API-nøglen må læse parter, og at kategorien har parter", "warn")
    return {"count": len(out), "items": out}


@app.get("/api/import/partdb/categories")
def partdb_categories():
    """Part-DB's categories with their full path, so the right one can be chosen from a list."""
    if not PARTDB_URL or not PARTDB_TOKEN:
        raise HTTPException(400, "Part-DB er ikke sat op: skriv adresse og token under Indstillinger → Kilder → Import fra Part-DB")
    cats, page = [], 1
    try:
        while page <= 10:
            batch = _pdb_items(_pdb(f"/api/categories?page={page}&itemsPerPage=200"))
            cats += batch
            if len(batch) < 200:
                break
            page += 1
    except Exception as e:  # noqa: BLE001
        applog("partdb", f"Kunne ikke hente kategorier fra Part-DB ({PARTDB_URL}): {e}", "error")
        raise HTTPException(424, f"Kunne ikke hente fra Part-DB: {e}")
    applog("partdb", f"Hentede {len(cats)} kategorier fra Part-DB")
    by_id = {}
    for k in cats:
        cid = k.get("id") or str(k.get("@id") or "").rsplit("/", 1)[-1]
        par = k.get("parent")
        pref = (par.get("id") or par.get("@id")) if isinstance(par, dict) else par
        pid = str(pref).rstrip("/").rsplit("/", 1)[-1] if pref else None
        by_id[str(cid)] = {"id": str(cid), "name": k.get("name") or "", "parent": str(pid) if pid else None, "full": k.get("full_path") or ""}
    def path(k, depth=0):
        if k["full"]:
            return k["full"]
        p = by_id.get(k["parent"] or "")
        return (path(p, depth + 1) + " → " if p and depth < 10 else "") + k["name"]
    out = sorted(({"id": k["id"], "path": path(k)} for k in by_id.values()), key=lambda x: x["path"].lower())
    with tx() as c:
        last = _meta(c, "partdb_cat") or ""
        dc = _meta(c, "demo_partdb_cat") or ""     # keep the demo category's name up to date, so "Kategori 64" never stands alone
        hit = next((x for x in out if str(x["id"]) == str(dc)), None)
        if hit and _meta(c, "demo_partdb_cat_name") != hit["path"]:
            _set_meta(c, "demo_partdb_cat_name", hit["path"])
    return {"items": out, "last": last}


@app.post("/api/import/partdb")
def partdb_import(body: dict = Body(...)):
    """Import the chosen Part-DB parts: {"items": [<preview items>], "use_catalog": true, "spools": true}."""
    made = []
    for it in body.get("items") or []:
        m = it.get("catalog") if body.get("use_catalog", True) else None
        with tx() as c:
            if m:
                pm = it.get("params") or {}
                r = filament_create({"catalog_slug": m["slug"], "from_catalog": True, "allow_duplicate": True, "_src": "partdb",
                                     "prefer_d": pm.get("diameter"), "prefer_w": pm.get("nominal_g")})
                fid = r["id"]
            else:
                fid = _save_filament(c, {"brand": it.get("brand", ""), "name": it.get("name", ""), "type": it.get("type", ""), "_src": "partdb"})
        with tx() as c:
            data = {k: v for k, v in (it.get("params") or {}).items() if k in F_FIELDS}
            note = (it.get("description") or "").strip()
            data["notes"] = (note + "\n" if note else "") + f"[Part-DB #{it.get('partdb_id')}]"
            data["_src"] = "partdb"
            if not m:
                data.update({"brand": it.get("brand", ""), "name": it.get("name", ""), "type": it.get("type", "")})
            _save_filament(c, data, fid)
            for l in it.get("links") or []:
                if l.get("url") and not one(c, "SELECT id FROM links WHERE filament_id=? AND url=?", fid, l["url"]):
                    c.execute("INSERT INTO links(filament_id,kind,label,url,price,currency,created) VALUES(?,?,?,?,?,?,?)",
                              (fid, l.get("kind", "buy"), l.get("label") or "", l["url"], l.get("price"), "DKK", now()))
        for im in it.get("images") or []:
            try:
                if im.get("url"):
                    image_url(fid, {"url": im["url"]})
                elif im.get("partdb"):
                    name = _store_image(_pdb(im["partdb"], raw=True))
                    with tx() as c:
                        c.execute("INSERT INTO images(filament_id,file,sort,created) VALUES(?,?,?,?)", (fid, name, _next_sort(c, fid), now()))
            except Exception as e:  # noqa: BLE001
                print("image import failed:", e, flush=True)
        if body.get("spools", True):
            with tx() as c:
                f = one(c, "SELECT * FROM filaments WHERE id=?", fid)
                for l in it.get("lots") or []:
                    loc_id = None
                    if l.get("location"):
                        loc = one(c, "SELECT id FROM locations WHERE name=?", l["location"])
                        loc_id = loc["id"] if loc else c.execute("INSERT INTO locations(name) VALUES(?)", (l["location"],)).lastrowid
                    amt = _num(l.get("amount")) or 0
                    grams_unit = (it.get("unit") or "").lower() in ("g", "gram", "grams", "kg")
                    if grams_unit:
                        n, rem = 1, amt * (1000 if (it.get("unit") or "").lower() == "kg" else 1)
                    else:
                        n, rem = max(0, int(round(amt))), f.get("nominal_g") or 1000
                    for _ in range(n):
                        nid = next_spool_id(c)
                        _set_meta(c, "spool_hw", str(nid))
                        sid = c.execute("""INSERT INTO spools(id,filament_id,location_id,remaining_g,status,notes,created,updated,label_q)
                            VALUES(?,?,?,?,?,?,?,?,?)""", (nid, fid, loc_id, rem, "active", "Importeret fra Part-DB", now(), now(),
                                                         1 if (_meta(c, "label_auto") or "1") == "1" else 0)).lastrowid
                        _log(c, sid, "create", None, rem, "Importeret fra Part-DB")
        made.append(fid)
    return {"ids": made}


# ------------------------------------------------------------------ backup
@app.get("/api/export")
def export():
    with tx() as c:
        out = {"app": APP_NAME, "exported": time.strftime("%Y-%m-%d %H:%M:%S"), "version": SHA}
        for t in ("filaments", "images", "links", "rooms", "areas", "locations", "printers", "spools", "events", "jobs", "job_lines", "pairs", "print_runs", "mounted"):
            out[t] = rows(c.execute(f"SELECT * FROM {t}"))
        for p in out["printers"]:
            p.pop("link_secret", None)      # never put printer passwords/keys in a backup file
    return Response(json.dumps(out, ensure_ascii=False, indent=1), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="{APP_NAME.lower().replace(" ", "-")}-backup-{time.strftime("%Y%m%d")}.json"'})


# ------------------------------------------------------------------ static app
@app.get("/")
def index():
    # never kept by a browser or a proxy/CDN in between (Cloudflare): the page names the versioned files to load
    return FileResponse(os.path.join(STATIC, "index.html"), headers={"Cache-Control": "no-store", "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store"})



# ------------------------------------------------------------------ MCP: ask your own AI (Claude etc.) about your stock – read only
# Streamable-HTTP MCP endpoint at /mcp/<key> (or /mcp with "Authorization: Bearer <key>"). The key is made under Settings and is
# separate from the app's access code; turning it off stops it at once. Only reading tools – nothing here changes your data.
MCP_VERSION = "2025-06-18"


def _mcp_key(c):
    return _meta(c, "mcp_key") or ""


@app.get("/api/mcp")
def mcp_settings(request: Request):
    with tx() as c:
        k = _mcp_key(c)
    return {"on": bool(k), "url": f"{base_url(request)}/mcp/{k}" if k else ""}


@app.put("/api/mcp")
def mcp_settings_set(request: Request, body: dict = Body(...)):
    import secrets
    with tx() as c:
        _set_meta(c, "mcp_key", secrets.token_urlsafe(24) if body.get("on") else "")
    return mcp_settings(request)


# ------------------------------------------------------------------ AI look-up (OpenRouter)
# The user's own OpenRouter key fills in a filament from a product page, an EAN or a name.
# The key stays on the server (meta 'openrouter_key' or env OPENROUTER_KEY): never sent to the browser, never in a backup.
AI_BASE = os.environ.get("OPENROUTER_BASE", "https://openrouter.ai/api/v1").rstrip("/")
AI_PROVIDERS = ["anthropic", "google", "openai", "deepseek", "mistralai", "qwen", "x-ai"]
AI_SKIP = re.compile(r"(image|audio|tts|embed|guard|vision|cyber|search|deep-research|realtime|transcribe|moderation|preview-\d{2}-\d{2}|:)", re.I)
AI_EST = (9000, 900)          # tokens for one look-up (page text in, fields out) – for the price shown in the list
_ai_models = {"t": 0.0, "list": []}


def _ai_key(c):
    return (_meta(c, "openrouter_key") or os.environ.get("OPENROUTER_KEY", "")).strip()


def _ai_model_list():
    """OpenRouter's live model list (cached 6 h) – only models that can return structured JSON."""
    if time.time() - _ai_models["t"] < 6 * 3600 and _ai_models["list"]:
        return _ai_models["list"]
    try:
        req = urllib.request.Request(f"{AI_BASE}/models", headers={"User-Agent": APP_NAME})
        data = json.loads(urllib.request.urlopen(req, timeout=15).read()).get("data", [])
    except Exception as e:
        applog("ai", f"Kunne ikke hente modellisten fra OpenRouter: {e}", "warn")
        return _ai_models["list"]
    out = []
    for m in data:
        sp = set(m.get("supported_parameters") or [])
        if not ({"structured_outputs", "response_format"} & sp):
            continue
        pr = m.get("pricing") or {}
        try:
            cost = float(pr.get("prompt") or 0) * AI_EST[0] + float(pr.get("completion") or 0) * AI_EST[1]
        except ValueError:
            continue
        out.append({"id": m["id"], "name": m.get("name") or m["id"], "created": m.get("created") or 0, "cost": round(cost, 5),
                    "ctx": m.get("context_length") or 0})
    if out:
        _ai_models.update(t=time.time(), list=out)
    return out


def _ai_recommended(models):
    """Per big provider: its newest model, and its cheapest model from the last year – the list a person picks from."""
    rec = []
    for prov in AI_PROVIDERS:
        ms = [m for m in models if m["id"].startswith(prov + "/") and not AI_SKIP.search(m["id"]) and m["ctx"] >= 32000 and m["cost"] > 0]
        if not ms:
            continue
        ms.sort(key=lambda m: -m["created"])
        newest = ms[0]
        recent = [m for m in ms if m["created"] >= newest["created"] - 365 * 86400]
        cheap = min(recent, key=lambda m: m["cost"])
        for m in ([newest, cheap] if cheap["id"] != newest["id"] else [newest]):
            rec.append(dict(m, tier="cheap" if m is cheap and m is not newest else "best"))
    return rec


def _ai_default_web(models, rec):
    """Searching the web means picking the right page among similar products – worth a stronger model: newest Claude Sonnet, else the newest big-three model."""
    son = sorted([m for m in models if m["id"].startswith("anthropic/") and "sonnet" in m["id"] and not AI_SKIP.search(m["id"])], key=lambda m: -m["created"])
    if son:
        return son[0]["id"]
    best = [m for m in rec if m["tier"] == "best" and m["id"].split("/")[0] in ("anthropic", "google", "openai")]
    return min(best, key=lambda m: m["cost"])["id"] if best else _ai_default(rec)


def _ai_default(rec):
    """A good, cheap default: the cheapest 'cheap' pick from the big three, else anything recommended."""
    big = [m for m in rec if m["id"].split("/")[0] in ("google", "openai", "anthropic")]
    pool = [m for m in big if m["tier"] == "cheap"] or big or rec
    return min(pool, key=lambda m: m["cost"])["id"] if pool else "openrouter/auto"


@app.get("/api/ai")
def ai_settings():
    with tx() as c:
        key, model = _ai_key(c), _meta(c, "openrouter_model") or ""
        from_env = bool(os.environ.get("OPENROUTER_KEY")) and not _meta(c, "openrouter_key")
    models = _ai_model_list()
    rec = _ai_recommended(models)
    rec_ids = {m["id"] for m in rec}
    strip = lambda m: {k: m[k] for k in ("id", "name", "cost")} | ({"tier": m["tier"]} if "tier" in m else {})
    with tx() as c:
        model_web = _meta(c, "openrouter_model_web") or ""
    dweb = _ai_default_web(models, rec)
    with tx() as c:
        mgmt_set = bool(_meta(c, "openrouter_mgmt_key") or os.environ.get("OPENROUTER_MGMT_KEY"))
    return {"key_set": bool(key), "key_from_env": from_env, "mgmt_set": mgmt_set, "model": model or _ai_default(rec), "default": _ai_default(rec),
            "model_web": model_web or dweb, "default_web": dweb, "fav_shops": _fav_shops(False), "read_shops": [d for d in _fav_shops() if d not in _fav_shops(False)],
            "recommended": [strip(m) for m in rec],
            "all": [strip(m) for m in sorted(models, key=lambda m: m["id"]) if m["id"] not in rec_ids],
            "est_tokens": AI_EST}


_ai_credit = {"t": 0, "v": None}


@app.get("/api/ai/credit")
def ai_credit(fresh: int = 0):
    """What the OpenRouter key has spent (the key itself tells this) and – with a management key – the credit left
    on the whole account (other apps such as Part-DB spend from it too). Cached 60 s. Keys never leave the server."""
    if not fresh and time.time() - _ai_credit["t"] < 60 and _ai_credit["v"]:
        return _ai_credit["v"]
    with tx() as c:
        key, mkey = _ai_key(c), (_meta(c, "openrouter_mgmt_key") or os.environ.get("OPENROUTER_MGMT_KEY", "")).strip()
    out = {"key_set": bool(key), "mgmt_set": bool(mkey)}

    def get(path, k):
        req = urllib.request.Request(AI_BASE + path, headers={"Authorization": f"Bearer {k}", "User-Agent": APP_NAME})
        return json.loads(urllib.request.urlopen(req, timeout=10).read()).get("data") or {}
    if key:
        try:
            d = get("/key", key)
            out["key"] = {k: d.get(k) for k in ("usage", "usage_daily", "usage_monthly", "limit", "limit_remaining", "limit_reset", "is_free_tier")}
        except Exception as e:  # noqa: BLE001
            out["key_error"] = str(e)[:160]
    if mkey:
        try:
            d = get("/credits", mkey)
            tc, tu = float(d.get("total_credits") or 0), float(d.get("total_usage") or 0)
            out["account"] = {"credits": round(tc, 4), "used": round(tu, 4), "left": round(tc - tu, 4)}
        except urllib.error.HTTPError as e:
            out["account_error"] = "Nøglen er ikke en management key" if e.code in (401, 403) else f"OpenRouter svarede {e.code}"
        except Exception as e:  # noqa: BLE001
            out["account_error"] = str(e)[:160]
    _ai_credit.update(t=time.time(), v=out)
    return out


@app.put("/api/ai")
def ai_settings_set(body: dict = Body(...)):
    with tx() as c:
        if body.get("clear_mgmt"):
            _set_meta(c, "openrouter_mgmt_key", "")
        elif str(body.get("mgmt_key") or "").strip():
            k = str(body["mgmt_key"]).strip()
            if not re.fullmatch(r"[A-Za-z0-9_\-\.]{20,200}", k):
                raise HTTPException(400, "Det ligner ikke en OpenRouter-nøgle (den starter med sk-or-)")
            _set_meta(c, "openrouter_mgmt_key", k)
        if "mgmt_key" in body or "clear_mgmt" in body or "key" in body or "clear_key" in body:
            _ai_credit.update(t=0)
        if body.get("clear_key"):
            _set_meta(c, "openrouter_key", "")
        elif str(body.get("key") or "").strip():
            k = str(body["key"]).strip()
            if not re.fullmatch(r"[A-Za-z0-9_\-\.]{20,200}", k):
                raise HTTPException(400, "Det ligner ikke en OpenRouter-nøgle (den starter med sk-or-)")
            _set_meta(c, "openrouter_key", k)
        if "fav_shops" in body:
            out = []
            for d in (body.get("fav_shops") or [])[:12]:
                d = _shop_domain(d)
                if not d:
                    raise HTTPException(400, "~Skriv butikkens adresse, fx www.butik.dk")
                if d not in out:
                    out.append(d)
            _set_meta(c, "fav_shops", json.dumps(out))
        for f, mk in (("model", "openrouter_model"), ("model_web", "openrouter_model_web")):
            if f in body:
                m = str(body.get(f) or "").strip()
                if m and not re.fullmatch(r"[\w\-\.:/~]{3,120}", m):
                    raise HTTPException(400, "Ukendt model")
                _set_meta(c, mk, m)
    applog("ai", "AI-indstillinger gemt")
    return ai_settings()


def _shop_domain(v):
    """A shop as the user types it ("https://www.prusa3d.com/da/", "prusa3d.com") → its bare domain, or '' if it isn't one."""
    d = re.sub(r"^https?://", "", str(v or "").strip().lower()).split("/")[0].split("?")[0]
    d = re.sub(r"^www\.", "", d)
    return d if re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]{2,24}", d) and len(d) <= 80 else ""


def _fav_shops(with_read=True):
    """The user's favourite shops (Settings → Sources and AI): searched on every AI look-up, listed first. The shops
    the app reads (Sources and AI → Shops) count as favourites too – one is where you buy, whichever list it is in."""
    with tx() as c:
        try:
            out = [d for d in json.loads(_meta(c, "fav_shops") or "[]") if _shop_domain(d)]
        except ValueError:
            out = []
        read = _meta(c, "shops")
    if with_read and read:       # only shops the user put in the list themselves – not the built-in default
        for u in read.split("\n"):
            d = _shop_domain(u)
            if d and d not in out:
                out.append(d)
    return out


def _shop_offers(brand, name):
    """Offers for this filament straight from the shops the app has read (no AI): same brand, every word of the name."""
    words = [w for w in re.findall(r"[a-z0-9]+", f"{name}".lower()) if len(w) > 1]
    if not brand or not words:
        return []
    out = []
    for m in _shops_load()["materials"].values():
        if (m.get("brand") or "").lower() != brand.lower():
            continue
        hay = " ".join(re.findall(r"[a-z0-9]+", f"{m.get('name', '')} {m.get('type', '')}".lower()))
        if all(w in hay.split() or w in hay for w in words):
            for pk in m.get("packages") or []:
                if pk.get("url"):
                    out.append({"url": pk["url"], "shop": m.get("source") or "", "price": pk.get("price"), "currency": pk.get("currency"), "net_g": pk.get("w")})
    return out[:6]


AI_FIELDS = {"brand": "string", "name": "string", "type": "string", "color": "string", "diameter": "number", "density": "number",
             "nozzle_min": "integer", "nozzle_max": "integer", "bed_min": "integer", "bed_max": "integer", "chamber": "integer",
             "dry_temp": "integer", "dry_time": "integer", "nominal_g": "number", "empty_g": "number", "gtin": "string",
             "price": "number", "currency": "string", "product_url": "string", "maker_url": "string"}
AI_SCHEMA = {"type": "object", "additionalProperties": False,
             "properties": {**{k: {"type": [t, "null"]} for k, t in AI_FIELDS.items()},
                            "tags": {"type": "array", "items": {"type": "string"}},
                            "sources": {"type": "array", "items": {"type": "string"}},
                            "offers": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                       "properties": {"url": {"type": "string"}, "shop": {"type": "string"}, "price": {"type": ["number", "null"]},
                                                      "currency": {"type": ["string", "null"]}, "net_g": {"type": ["number", "null"]}},
                                       "required": ["url", "shop", "price", "currency", "net_g"]}},
                            "field_sources": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                              "properties": {"field": {"type": "string"}, "url": {"type": "string"}}, "required": ["field", "url"]}}},
             "required": list(AI_FIELDS) + ["tags", "sources", "offers", "field_sources"]}
AI_PROMPT = """You fill in a 3D-printing filament record for a stock app. Use ONLY facts found in the page text or web results – never guess.
Return null for anything you did not find stated for THIS exact product (brand + product line + colour).
Rules: brand = manufacturer brand as printed (e.g. "eSUN", "Prusament", "Bambu Lab"). name = product line and colour without the brand, e.g. "PETG Solid White".
type = base material in capitals (PLA, PETG, ABS, ASA, TPU, PA, PA-CF, PC …). color = the filament colour as #rrggbb.
diameter in mm (1.75 or 2.85). nominal_g = net filament weight in grams; empty_g = weight of the empty spool in grams.
Temperatures in °C as integers (nozzle_min/max, bed_min/max, chamber). dry_temp in °C, dry_time in MINUTES. density in g/cm³.
gtin = the EAN/UPC barcode digits for this exact colour and weight. price + currency (ISO code) as sold on the page.
product_url = the page you took the price from (often a shop). maker_url = the product page on the brand's OWN website (e.g. creality.com for Creality) – null if you did not find that exact page; never a shop or marketplace.
tags: short lower-case properties that are stated (e.g. "matte", "silk", "carbon fiber", "abrasive", "high speed").
offers: EVERY shop page in the results that sells THIS exact product (same material, colour and diameter; any spool size), up to 6 –
each with url, shop (the shop's name), price + currency and net_g (net filament weight of that offer) as shown on that page, null where not shown.
Include the brand's own web shop and printer makers' shops (e.g. Prusa) when they sell it. Shops that sell to the user's country come first.
sources: the URLs you used. field_sources: for every field you filled in, {"field": <key>, "url": <the page it came from>}.
Never combine facts from pages about different products (e.g. "PETG" and "PETG-Basic", or another colour or weight) – if pages disagree, keep the one that matches the product exactly."""
AI_FAV_RULE = ("\nThe web results are ONLY from the user's favourite shops. Put in offers every page among them that sells THIS exact product "
               "(same material, colour and diameter; any spool size), with its price, currency and net weight as shown there. "
               "Fill the other fields only from what those pages state.")
AI_SHOP_RULE = ("\nThis time find a SHOP that sells exactly this filament, with its price – not the brand's own page unless it sells it with a price. "
                "price + currency as on that shop page, product_url = that shop page, nominal_g = the net weight of the spool sold there. "
                "Return null for anything the shop page does not show.")
AI_EAN_RULE = ("\nIt is an EAN/GTIN barcode. Use ONLY pages that show exactly this barcode number ({ean}) for the product – "
               "ignore pages about similar products without it. gtin must be {ean} if you found it; if no page shows it, return null for everything.")


def _page_text(url):
    """A product page as plain text for the model: JSON-LD product data first (EAN, price), then the visible text."""
    html = _get(url, accept="text/html,application/xhtml+xml", timeout=20)
    ld = _ld_products(html)
    meta = " ".join(re.findall(r'<meta[^>]+(?:name|property)="(?:description|og:title|og:description|product:[^"]+)"[^>]+content="([^"]*)"', html, re.I))
    body = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer|header)[^>]*>.*?</\1>", " ", html)
    body = re.sub(r"(?s)<[^>]+>", " ", body)
    body = re.sub(r"&nbsp;|&#160;", " ", body)
    body = re.sub(r"\s+", " ", body)
    return (f"URL: {url}\nPRODUCT DATA (JSON-LD): {json.dumps(ld, ensure_ascii=False)[:6000]}\nMETA: {meta[:1500]}\nPAGE TEXT: {body[:22000]}")


AI_JSON_HINT = ("\n\nAnswer with ONLY one JSON object (no markdown, no text around it) with exactly these keys: "
                + ", ".join(list(AI_FIELDS) + ["tags", "sources", "field_sources"]) + ". Use null for unknown values, [] for empty lists.")


def _ai_post(key, body):
    req = urllib.request.Request(f"{AI_BASE}/chat/completions", data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                                          "HTTP-Referer": f"https://github.com/{APP_REPO}", "X-Title": APP_NAME})
    return json.loads(urllib.request.urlopen(req, timeout=120).read())


def _ai_err(e):
    """OpenRouter's error text – including the provider's own message (error.metadata.raw), which says what was wrong."""
    try:
        j = json.loads(e.read()).get("error", {})
    except Exception:
        return ""
    msg, raw = str(j.get("message") or ""), (j.get("metadata") or {}).get("raw")
    if raw:
        try:
            r = json.loads(raw) if isinstance(raw, str) else raw
            raw = (r.get("error") or {}).get("message") or r.get("message") or json.dumps(r)[:300]
        except (ValueError, AttributeError):
            raw = str(raw)[:300]
        msg = f"{msg}: {raw}" if msg else str(raw)
    return msg[:400]


_ai_mode = {}       # model → the JSON form it accepted last time, so a refused form isn't tried on every look-up


def _ai_call(key, model, messages, web):
    """Ask the model for the record. Not every provider takes the same JSON options, so step down:
    strict JSON schema → plain JSON mode → JSON asked for in the prompt only."""
    base = {"model": model, "messages": messages, "temperature": 0}
    if web:   # web=True: search the whole web; a list of domains: search only those shops (the user's favourites)
        base["plugins"] = [{"id": "web", "max_results": 5} | ({"include_domains": list(web), "max_results": 8} if isinstance(web, (list, tuple)) else {})]
    hinted = [dict(m, content=m["content"] + AI_JSON_HINT) if m["role"] == "system" else m for m in messages]
    tries = [("json_schema", dict(base, response_format={"type": "json_schema", "json_schema": {"name": "filament", "strict": True, "schema": AI_SCHEMA}})),
             ("json_object", dict(base, messages=hinted, response_format={"type": "json_object"})),
             ("prompt", dict(base, messages=hinted))]
    if model in _ai_mode:
        tries = [t for t in tries if t[0] == _ai_mode[model]] + [t for t in tries if t[0] != _ai_mode[model]]
    last = ""
    for how, body in tries:
        try:
            r = _ai_post(key, body)
        except urllib.error.HTTPError as e:
            msg = _ai_err(e)
            if e.code in (400, 422) and how != "prompt":
                applog("ai", f"{model} afviste {how} (HTTP {e.code}: {msg}) – prøver en enklere form", "warn")
                last = msg
                continue
            raise HTTPException(422, {401: "OpenRouter afviste nøglen – tjek den under Indstillinger",
                                      402: "Ingen kredit tilbage på OpenRouter-kontoen",
                                      429: "OpenRouter beder om en pause – prøv igen om lidt"}.get(e.code, f"OpenRouter svarede HTTP {e.code} {msg or last}".strip()))
        except (urllib.error.URLError, TimeoutError) as e:
            raise HTTPException(422, f"Kunne ikke nå OpenRouter: {e}")
        if r.get("error"):
            last = str((r["error"] or {}).get("message") or r["error"])[:300]
            applog("ai", f"{model} svarede med fejl ved {how}: {last}", "warn")
            continue
        txt = ((r.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        if isinstance(txt, list):
            txt = "".join(p.get("text", "") for p in txt if isinstance(p, dict))
        txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt.strip())
        m = re.search(r"\{.*\}", txt, re.S)
        try:
            data = json.loads(m.group(0) if m else txt)
            if how != "json_schema" and _ai_mode.get(model) != how:
                applog("ai", f"{model}: svar hentet med {how}")
            _ai_mode[model] = how
            return data, r.get("usage") or {}
        except ValueError:
            last = "svaret var ikke JSON"
            applog("ai", f"{model} svarede ikke med JSON ved {how}: {txt[:200]}", "warn")
    raise HTTPException(422, f"AI'en svarede ikke med brugbare data – prøv en anden model ({last})" if last else "AI'en svarede ikke med brugbare data – prøv en anden model")


def _ai_clean(d):
    """Make the model's answer fit our fields: right types, sane ranges, diameter 1.75/2.85, colour #rrggbb."""
    out = {}
    num = lambda v: float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else (float(str(v).replace(",", ".")) if re.fullmatch(r"\s*\d+(?:[.,]\d+)?\s*", str(v or "")) else None)
    for k, t in AI_FIELDS.items():
        v = d.get(k)
        if v in (None, "", []):
            continue
        if t == "string":
            v = str(v).strip()[:200]
            if k == "color":
                v = v if re.fullmatch(r"#[0-9a-fA-F]{6}", v) else None
            elif k == "gtin":
                v = re.sub(r"\D", "", v)
                v = v if 8 <= len(v) <= 14 else None
            elif k == "type":
                v = v.upper()[:20]
            elif k in ("product_url", "maker_url"):
                v = v if v.startswith(("http://", "https://")) else None
        else:
            v = num(v)
            if v is None:
                continue
            lim = {"diameter": (1, 4), "density": (0.5, 3), "nozzle_min": (150, 500), "nozzle_max": (150, 500), "bed_min": (0, 160), "bed_max": (0, 160),
                   "chamber": (0, 120), "dry_temp": (30, 150), "dry_time": (10, 48 * 60), "nominal_g": (50, 20000), "empty_g": (20, 2000), "price": (0.01, 100000)}.get(k)
            if lim and not (lim[0] <= v <= lim[1]):
                continue
            if k == "diameter":
                v = snap_diameter(v)
            elif t == "integer":
                v = int(round(v))
        if v is not None:
            out[k] = v
    tags = [str(t).strip().lower()[:30] for t in (d.get("tags") or []) if str(t).strip()][:8]
    if tags:
        out["tags"] = tags
    return out


@app.post("/api/ai/filament")
def ai_filament(body: dict = Body(...)):
    q = str(body.get("q") or "").strip()[:500]
    if not q:
        raise HTTPException(400, "Skriv et produkt-link, en EAN eller et navn")
    with tx() as c:
        key, model, model_web = _ai_key(c), _meta(c, "openrouter_model") or "", _meta(c, "openrouter_model_web") or ""
    if not key:
        raise HTTPException(400, "Ingen OpenRouter-nøgle – sæt den under Indstillinger → AI-opslag")
    url = q if re.match(r"https?://", q) else ""
    ean = re.sub(r"\D", "", q) if re.fullmatch(r"[\d\s-]{8,20}", q) and 8 <= len(re.sub(r"\D", "", q)) <= 14 else ""
    page, web = "", not url
    if url:
        try:
            page = _page_text(url)
        except Exception as e:
            applog("ai", f"Kunne ikke hente {url}: {e} – søger på nettet i stedet", "warn")
            web = True
    country = re.sub(r"[^A-Za-z]", "", str(body.get("country") or ""))[:2].upper()
    ask = (f"Product page:\n{page}" if page else
           f"Find this filament on the web (prefer the manufacturer's own page, then big shops) and fill in the record: {q}"
           + (AI_EAN_RULE.format(ean=ean) if ean else ""))
    if country and not page:
        ask += f"\nThe user lives in {country}: list shops that sell there first."
    hint = body.get("current") or {}
    if hint.get("brand") or hint.get("name"):
        ask += f"\nThe user thinks it is: {str(hint.get('brand') or '')[:60]} {str(hint.get('name') or '')[:100]}".rstrip()
    models = None
    if web:
        if not model_web:
            models = _ai_model_list()
            model_web = _ai_default_web(models, _ai_recommended(models))
        model = model_web
    else:
        model = model or _ai_default(_ai_recommended(models or _ai_model_list()))
    t0 = time.time()
    # the user's favourite shops are searched on every look-up, in parallel with the main search – only their pages
    favs = [d for d in _fav_shops() if not (url and d in url)]
    fav_q = " ".join(x for x in (str(hint.get("brand") or ""), str(hint.get("name") or "")) if x).strip() or ("" if url else q)
    fav_job = None
    if favs and fav_q:
        fav_model = model_web or model
        if not fav_model or not web:
            ms = models or _ai_model_list()
            fav_model = model_web or _ai_default_web(ms, _ai_recommended(ms))
        import concurrent.futures as _cf
        fav_pool = _cf.ThreadPoolExecutor(max_workers=1)
        fav_job = fav_pool.submit(_ai_call, key, fav_model, [{"role": "system", "content": AI_PROMPT + AI_FAV_RULE},
                                                             {"role": "user", "content": f"{fav_q[:160]} filament" + (f" {ean}" if ean else "")}], favs)
        fav_pool.shutdown(wait=False)
    try:
        data, usage = _ai_call(key, model, [{"role": "system", "content": AI_PROMPT}, {"role": "user", "content": ask}], web)
    except HTTPException as e:
        with tx() as c:
            c.execute("INSERT INTO ai_lookups(ts,model,web,kind,secs,error) VALUES(?,?,?,?,?,?)",
                      (time.time(), model, int(web), "link" if url else "ean" if ean else "name", round(time.time() - t0, 1), str(e.detail)[:200]))
        raise
    fields = _ai_clean(data)
    shop_src, fav_offers = [], _shop_offers(fields.get("brand") or hint.get("brand") or "", fields.get("name") or hint.get("name") or "")
    if fav_job:
        try:
            dF, uF = fav_job.result(timeout=90)
            fav_offers += [o for o in (dF.get("offers") or []) if isinstance(o, dict) and any(d in str(o.get("url") or "") for d in favs)]
            fF = _ai_clean(dF)
            for k in ("nominal_g", "empty_g", "gtin"):              # facts a favourite shop states, where the main search had none
                if fF.get(k) not in (None, "") and fields.get(k) in (None, ""):
                    fields[k] = fF[k]
                    fs = next((x for x in dF.get("field_sources") or [] if isinstance(x, dict) and x.get("field") == k), None)
                    if fs:
                        data.setdefault("field_sources", []).append(fs)
            if isinstance(usage.get("cost"), (int, float)) and isinstance(uF.get("cost"), (int, float)):
                usage["cost"] += uF["cost"]
            applog("ai", f"Foretrukne butikker ({', '.join(favs)}) for '{fav_q[:80]}': " + (", ".join(f"{o.get('shop') or o.get('url')} {o.get('price')} {o.get('currency') or ''}".strip() for o in fav_offers) or "intet fundet"))
        except Exception as e:  # noqa: BLE001
            applog("ai", f"Søgningen i de foretrukne butikker fejlede: {getattr(e, 'detail', e)}", "warn")
    # A web search often stops at the maker's own page, which seldom shows a price (FiberThree, Polymaker …). Then ask once
    # more, for a shop that sells it: the web plugin searches on the user message, so that message is a short shop query.
    if web and fields.get("price") is None and not ean and not any(isinstance(o.get("price"), (int, float)) for o in fav_offers):
        who = " ".join(x for x in (fields.get("brand") or hint.get("brand") or "", fields.get("name") or hint.get("name") or q) if x).strip()
        try:
            d2, u2 = _ai_call(key, model, [{"role": "system", "content": AI_PROMPT + AI_SHOP_RULE},
                                           {"role": "user", "content": f"{who[:160]} filament buy price"}], True)
            f2 = _ai_clean(d2)
            data["offers"] = (data.get("offers") or []) + (d2.get("offers") or [])
            if f2.get("price") is not None and f2.get("product_url") and not _is_maker_site(f2["product_url"], fields.get("brand") or hint.get("brand") or ""):
                if fields.get("product_url") and (fields["product_url"] == fields.get("maker_url") or _is_maker_site(fields["product_url"], fields.get("brand") or hint.get("brand") or "")):
                    fields.setdefault("maker_url", fields["product_url"])
                    fields.pop("product_url")                  # the maker's page stays as "maker's page"; the price's page is the shop
                for k in ("price", "currency", "product_url", "nominal_g", "empty_g", "gtin"):
                    if f2.get(k) not in (None, "") and fields.get(k) in (None, ""):
                        fields[k] = f2[k]
                for x in d2.get("field_sources") or []:
                    if isinstance(x, dict) and x.get("field") in ("price", "nominal_g", "empty_g", "gtin") and str(x.get("url", "")).startswith("http"):
                        data.setdefault("field_sources", []).append(x)
                shop_src = [f2["product_url"]]
            if isinstance(usage.get("cost"), (int, float)) and isinstance(u2.get("cost"), (int, float)):
                usage["cost"] += u2["cost"]
            applog("ai", f"Ekstra søgning efter en butik med pris for '{who[:80]}': " + (f"{f2.get('price')} {f2.get('currency') or ''} på {f2.get('product_url')}" if shop_src else "ingen fundet"))
        except HTTPException as e:
            applog("ai", f"Ekstra søgning efter en butik fejlede: {e.detail}", "warn")
    brand = fields.get("brand") or hint.get("brand") or ""
    if fields.get("maker_url") and not _is_maker_site(fields["maker_url"], brand):
        fields.pop("maker_url")                                   # a shop given as the maker's page – drop it
    if url and _is_maker_site(url, brand) and "maker_url" not in fields:
        fields["maker_url"] = url
    if url and "product_url" not in fields:
        fields["product_url"] = url
    src = ([s for s in (data.get("sources") or []) if isinstance(s, str) and s.startswith("http")][:6] + shop_src) or ([url] if url else [])
    offers, seen = [], set()
    for o in fav_offers + [{"url": fields.get("product_url"), "shop": "", "price": fields.get("price"), "currency": fields.get("currency"), "net_g": fields.get("nominal_g")}] + list(data.get("offers") or []):
        if not isinstance(o, dict) or not str(o.get("url") or "").startswith("http"):
            continue
        u = re.sub(r"[?#].*$", "", str(o["url"])).rstrip("/")
        if u in seen or _is_maker_site(u, brand) and o.get("price") is None:
            continue
        seen.add(u)
        pr = o.get("price") if isinstance(o.get("price"), (int, float)) and 0 < o["price"] < 100000 else None
        g = o.get("net_g") if isinstance(o.get("net_g"), (int, float)) and 50 <= o["net_g"] <= 20000 else None
        offers.append({"url": str(o["url"]), "shop": str(o.get("shop") or "")[:60] or re.sub(r"^https?://(www\.)?([^/]+).*", r"\2", u),
                       "price": pr, "currency": (str(o.get("currency") or "").upper()[:3] or None) if pr is not None else None, "net_g": g})
    fav_of = lambda u: next((d for d in favs if re.search(r"(^|[/.])" + re.escape(d) + r"([/:]|$)", re.sub(r"^https?://", "", u))), None)
    for o in offers:
        o["fav"] = bool(fav_of(o["url"]))
    offers = sorted(offers, key=lambda o: not o["fav"])[:8]
    got = {fav_of(o["url"]) for o in offers}
    offers += [{"url": "", "shop": d, "price": None, "currency": None, "net_g": None, "fav": True, "none": True} for d in favs if d not in got and fav_job]
    fsrc = {}
    for x in data.get("field_sources") or []:
        if isinstance(x, dict) and str(x.get("url", "")).startswith("http") and x.get("field") in list(AI_FIELDS) + ["tags"]:
            fsrc[x["field"]] = x["url"]
    warn = []
    if ean:
        if fields.get("gtin") and fields["gtin"].lstrip("0") != ean.lstrip("0"):
            warn.append(f"AI'en fandt en anden EAN ({fields['gtin']}) end den du søgte på ({ean}) – det er sandsynligvis et andet produkt")
        elif not fields.get("gtin"):
            warn.append(f"Ingen af siderne bekræftede EAN {ean} – tjek forslagene ekstra grundigt")
    cost = usage.get("cost")
    applog("ai", f"Opslag '{q[:80]}' med {model}: {len(fields)} felter på {time.time() - t0:.0f} s" + (f" · ${cost:.4f}" if isinstance(cost, (int, float)) else ""))
    with tx() as c:
        lid = c.execute("INSERT INTO ai_lookups(ts,model,web,kind,offered,cost,secs,warned) VALUES(?,?,?,?,?,?,?,?)",
                        (time.time(), model, int(web), "link" if url else "ean" if ean else "name", len(fields),
                         cost if isinstance(cost, (int, float)) else None, round(time.time() - t0, 1), int(bool(warn)))).lastrowid
    return {"id": lid, "fields": fields, "offers": offers, "sources": src, "field_sources": fsrc, "warnings": warn, "model": model, "web": web, "cost": cost}


@app.post("/api/ai/used")
def ai_used(body: dict = Body(...)):
    """How many of a look-up's suggestions were taken with 'Use selected' – the measure of whether a model got it right."""
    with tx() as c:
        c.execute("UPDATE ai_lookups SET used=?, offered=COALESCE(?, offered) WHERE id=?",
                  (max(0, int(body.get("used") or 0)), int(body["offered"]) if str(body.get("offered", "")).isdigit() else None, int(body.get("id") or 0)))
    return {"ok": True}


@app.get("/api/ai/stats")
def ai_stats():
    """Per model and kind: look-ups, errors, suggestions offered and taken, EAN warnings, cost and time."""
    with tx() as c:
        rs = rows(c.execute("""SELECT model, CASE WHEN web=1 THEN 'web' ELSE 'link' END how, COUNT(*) n, SUM(error<>'') errors,
            SUM(warned) warned, AVG(CASE WHEN error='' THEN offered END) offered, SUM(CASE WHEN used IS NOT NULL THEN 1 ELSE 0 END) rated,
            SUM(COALESCE(used,0)) used, SUM(CASE WHEN used IS NOT NULL THEN offered ELSE 0 END) offered_rated,
            SUM(cost) cost, AVG(secs) secs, MAX(ts) last FROM ai_lookups GROUP BY model, how ORDER BY last DESC"""))
    for r in rs:
        r["taken_pct"] = round(100 * r["used"] / r["offered_rated"]) if r["offered_rated"] else None
    return {"items": rs}


def _norm_q(x):
    return re.sub(r"\s+", " ", str(x or "")).strip().lower()


def _spool_line(s):
    f = s.get("filament") or {}
    return {"code": s["code"], "filament": f"{f.get('brand', '')} {f.get('name', '')}".strip(), "material": f.get("type"), "colour": f.get("color"),
            "grams_left": round(s.get("remaining_g") or 0), "percent_left": s.get("pct"), "location": s.get("location") or "", "status": s.get("status"),
            "url": f"/#/spool/{s['id']}"}


def _mcp_find(args):
    q, mat = _norm_q(args.get("query")), _norm_q(args.get("material"))
    col, mn = _norm_q(args.get("colour")), args.get("min_grams")
    out = []
    for s in spools(status="all" if args.get("include_empty") else "active"):
        f = s.get("filament") or {}
        hay = _norm_q(f"{s['code']} {f.get('brand')} {f.get('name')} {f.get('type')} {s.get('location')}")
        if q and not all(w in hay for w in q.split()):
            continue
        if mat and _family(f.get("type")) != _family(mat) and mat not in _norm_q(f.get("type")):
            continue
        if col and col not in _norm_q(f.get("name")):
            continue
        if mn and (s.get("remaining_g") or 0) < float(mn):
            continue
        out.append(_spool_line(s))
    return {"count": len(out), "spools": out[:100]}


def _mcp_enough(args):
    need = float(args.get("grams") or 0)
    r = _mcp_find({"query": args.get("filament"), "material": args.get("material"), "colour": args.get("colour")})
    ok = [x for x in r["spools"] if x["grams_left"] >= need]
    return {"grams_needed": need, "single_spool_enough": ok, "total_grams_matching": sum(x["grams_left"] for x in r["spools"]),
            "matching_spools": len(r["spools"]), "note": "single_spool_enough lists spools that alone hold enough; the total counts all matching spools"}


def _mcp_spool(args):
    m = re.fullmatch(r"(?i)\s*[sk]\s*-?\s*0*(\d+)\s*", str(args.get("code") or ""))
    if not m:
        raise ValueError("code must look like K012")
    s = spool(int(m.group(1)))
    d = _spool_line(s)
    d["history"] = [{"time": time.strftime("%Y-%m-%d %H:%M", time.localtime(e["ts"])), "kind": e["kind"], "change_g": e["delta_g"], "left_g": e["remaining_g"], "note": e["note"]}
                    for e in (s.get("events") or [])[:15]]
    d["empty_spool_g"], d["nfc"] = s.get("empty_eff"), s.get("nfc_uid")
    return d


def _mcp_worked(args):
    q = _norm_q(args.get("filament"))
    with tx() as c:
        fs = [f for f in rows(c.execute("SELECT id, brand, name, type FROM filaments")) if all(w in _norm_q(f"{f['brand']} {f['name']} {f['type']}") for w in q.split())]
    out = []
    for f in fs[:10]:
        try:
            com = community(f["id"])
        except Exception:  # noqa: BLE001
            com = {"groups": []}
        out.append({"filament": f"{f['brand']} {f['name']}", "material": f["type"], "my_prints": runs_summary(f["id"]),
                    "community": [g for g in com.get("groups", []) if g.get("worked")]})
    return {"filaments": out, "note": "worked = median settings of prints rated good; community needs good prints from 3+ people"}


def _mcp_printers(args):
    return [{k: p.get(k) for k in ("name", "model", "tools", "state", "progress", "temp_nozzle", "temp_bed", "file", "mounted", "error") if p.get(k) not in (None, "", [])}
            for p in printers_status()]


def _mcp_friends(args):
    q = _norm_q(args.get("query"))
    out = []
    try:   # the people you share stock with
        ps = pool_stock()
    except Exception:  # noqa: BLE001
        ps = {"members": []}
    for m in ps.get("members") or []:
        items = [i for i in m.get("items") or [] if not q or all(w in _norm_q(f"{i.get('brand')} {i.get('name')} {i.get('type')}") for w in q.split())]
        out.append({"person": m.get("name"), "items": items[:100]})
    return out


MCP_TOOLS = [
    ("stock_summary", "Totals of the filament stock: grams and spools per material, and the stock value.", {}, lambda a: {k: v for k, v in stock().items() if k in ("total", "types", "missing_price")}),
    ("find_spools", "Find spools in stock. Search by words (brand, name, K-number, location), material (PLA, PETG …), a colour word and a minimum of grams left.",
     {"query": "string", "material": "string", "colour": "string", "min_grams": "number", "include_empty": "boolean"}, _mcp_find),
    ("get_spool", "Everything about one spool by its K-number (e.g. K012): filament, grams left, location and recent history.", {"code": "string*"}, _mcp_spool),
    ("enough_filament", "Is there enough of a filament for a print? Give the grams needed and a filament (words), material and/or colour.",
     {"grams": "number*", "filament": "string", "material": "string", "colour": "string"}, _mcp_enough),
    ("what_worked", "Slicer settings that worked for a filament: the median of my own prints rated good (per printer and nozzle) and of other people's shared prints.",
     {"filament": "string*"}, _mcp_worked),
    ("printers", "The printers: state, progress, temperatures, current file and which spool is in each tool.", {}, _mcp_printers),
    ("material_combinations", "For one material: which materials work as support or release layer (don't bond or dissolve), which bond well, which to avoid – with what is in stock.",
     {"material": "string*"}, lambda a: pairs_for(a.get("material") or "")),
    ("next_spool_number", "The K-number the next new spool gets.", {}, lambda a: next_code()),
    ("friends_stock", "Search the stock of the friends I share filament stock with.", {"query": "string"}, _mcp_friends),
]


def _tool_schema(params):
    props, req = {}, []
    for k, t in params.items():
        props[k] = {"type": t.rstrip("*")}
        if t.endswith("*"):
            req.append(k)
    return {"type": "object", "properties": props, **({"required": req} if req else {})}


def _mcp_handle(msg):
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if mid is None:              # a notification – nothing to answer
        return None
    ok = lambda r: {"jsonrpc": "2.0", "id": mid, "result": r}
    if method == "initialize":
        return ok({"protocolVersion": params.get("protocolVersion") or MCP_VERSION, "capabilities": {"tools": {"listChanged": False}},
                   "serverInfo": {"name": "koch-spool", "title": APP_NAME, "version": SHA[:7]},
                   "instructions": "KOCH Spool Tracker: the user's own filament stock (spools with K-numbers, grams left, locations), printers and print results. Read only."})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": [{"name": n, "description": d, "inputSchema": _tool_schema(p), "annotations": {"readOnlyHint": True}} for n, d, p, _ in MCP_TOOLS]})
    if method == "tools/call":
        name = {"support_and_partners": "material_combinations"}.get(params.get("name"), params.get("name"))   # old name still works
        t = next((x for x in MCP_TOOLS if x[0] == name), None)
        if not t:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool {params.get('name')}"}}
        try:
            res = t[3](params.get("arguments") or {})
            return ok({"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, default=str)}], "structuredContent": res if isinstance(res, dict) else {"items": res}})
        except HTTPException as e:
            return ok({"content": [{"type": "text", "text": str(e.detail)}], "isError": True})
        except Exception as e:  # noqa: BLE001
            return ok({"content": [{"type": "text", "text": f"{e.__class__.__name__}: {e}"}], "isError": True})
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}


async def _mcp(request: Request, key: str):
    import hmac
    with tx() as c:
        good = _mcp_key(c)
    if not good or not key or not hmac.compare_digest(good, key):
        time.sleep(0.5)
        return JSONResponse({"error": "MCP is off or the key is wrong"}, status_code=401)
    if request.method == "GET":                      # no server-to-client stream
        if "text/html" in (request.headers.get("accept") or ""):     # opened in a browser: say what the address is for
            da = ui_lang() == "da"
            html = f"""<!DOCTYPE html><html lang="{'da' if da else 'en'}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>KOCH Spool – MCP</title><body style="font:16px/1.5 system-ui,sans-serif;max-width:40rem;margin:3rem auto;padding:0 1rem;color:#1f2933">
<h1 style="font-size:1.4rem">✅ {'MCP-adressen virker' if da else 'The MCP address works'}</h1>
<p>{'Den er lavet til din AI – ikke til browseren. Sådan bruger du den:' if da else 'It is made for your AI – not the browser. How to use it:'}</p>
<ol><li>{'I Claude: <b>Indstillinger → Connectors → Tilføj custom connector</b>.' if da else 'In Claude: <b>Settings → Connectors → Add custom connector</b>.'}</li>
<li>{'Navn: <b>KOCH Spool</b>. URL: denne adresse (kopiér den fra adresselinjen eller fra appen under Indstillinger → AI (MCP)).' if da else 'Name: <b>KOCH Spool</b>. URL: this address (copy it from the address bar or from the app under Settings → AI (MCP)).'}</li>
<li>{'Spørg fx: <i>"Har jeg nok sort PETG til et print på 300 g?"</i>' if da else 'Ask e.g.: <i>"Do I have enough black PETG for a 300 g print?"</i>'}</li></ol>
<p style="color:#5d6874;font-size:.9rem">{'Adressen er en nøgle – del den ikke. Er den blevet vist for andre, så tryk <b>Ny adresse</b> i appen; så holder den gamle op med at virke med det samme. Kun læsning – AI’en kan ikke ændre noget.' if da else 'The address is a key – don’t share it. If others have seen it, press <b>New address</b> in the app; the old one stops working at once. Read only – the AI can’t change anything.'}</p></body></html>"""
            return Response(html, media_type="text/html; charset=utf-8")
        return Response(status_code=405, headers={"Allow": "POST"})
    if request.method == "DELETE":
        return Response(status_code=204)
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}, status_code=400)
    if isinstance(body, list):
        out = [r for r in (_mcp_handle(m) for m in body) if r]
    else:
        out = _mcp_handle(body)
    if not out:
        return Response(status_code=202)
    return JSONResponse(out, headers={"MCP-Protocol-Version": MCP_VERSION})


@app.api_route("/mcp/{key}", methods=["GET", "POST", "DELETE"])
async def mcp_keyed(request: Request, key: str):
    return await _mcp(request, key)


@app.api_route("/mcp", methods=["GET", "POST", "DELETE"])
async def mcp_bearer(request: Request):
    return await _mcp(request, (request.headers.get("authorization") or "").removeprefix("Bearer ").strip())


@app.middleware("http")
async def _static_revalidate(request, call_next):
    # app files: the browser must ask each time (a quick 304 when unchanged) – an old app.js/app.css is never used by mistake
    # a file asked for with the app's version (?v=…) never changes under that address: kept for a year. Any other: the
    # browser asks each time, and Cloudflare's edge may not keep it – the edge had kept an old logo for a phone.
    r = await call_next(request)
    if request.url.path.startswith("/static/") and "cache-control" not in r.headers:
        if request.query_params.get("v") and request.query_params.get("v") not in ("__APP_SHA__", "dev"):
            r.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            r.headers["Cache-Control"] = "no-cache"
            r.headers["CDN-Cache-Control"] = "no-store"
            r.headers["Cloudflare-CDN-Cache-Control"] = "no-store"
    return r


app.mount("/static", StaticFiles(directory=STATIC), name="static")
# the brochure (docs/ in the repo, copied into the image) – public, no access code
_DOCS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs")
if os.path.isdir(_DOCS):
    app.mount("/brochure", StaticFiles(directory=_DOCS, html=True), name="brochure")


def fix_285_imports():
    """Once: filaments imported from the catalogue landed on 2.85 mm only because that package came first in the list.
    Nothing here uses 2.85 mm, so move those to the same material's 1.75 mm package (diameter and EAN), and log it."""
    try:
        with tx() as c:
            if _meta(c, "fix285"):
                return 0
            cat, n = catalog()["by_slug"], 0
            for f in c.execute("SELECT id, catalog_slug, nominal_g, gtin FROM filaments WHERE catalog_slug IS NOT NULL AND diameter=2.85").fetchall():
                m = cat.get(f["catalog_slug"])
                if not m or not m.get("packages"):
                    continue
                pk = _best_package(m["packages"], 1.75, f["nominal_g"])
                if abs((pk.get("d") or 0) - 1.75) < .05:
                    c.execute("UPDATE filaments SET diameter=1.75, gtin=? WHERE id=?", (pk.get("gtin") or f["gtin"], f["id"]))
                    n += 1
            _set_meta(c, "fix285", "1")
        if n:
            applog("catalog", f"{n} filament(er) rettet fra 2,85 til 1,75 mm (pakken fra kataloget var valgt tilfældigt ved import)")
        return n
    except Exception as e:  # noqa: BLE001
        applog("catalog", f"Kunne ikke rette 2,85 mm-filamenter: {e}", "warn")
        return 0


threading.Thread(target=fix_285_imports, daemon=True).start()
