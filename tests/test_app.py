import time
import os
"""Tests for KOCH Spool Tracker – run before every build (GitHub Actions) and locally: python -m pytest tests"""
import json, os, sys, tempfile, importlib
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "app"))


@pytest.fixture()
def srv(monkeypatch):
    d = tempfile.mkdtemp()
    monkeypatch.setenv("DATA_DIR", d)
    monkeypatch.setenv("ACCESS_CODE", "")
    monkeypatch.setenv("PARTDB_URL", "http://partdb.test")
    monkeypatch.setenv("PARTDB_TOKEN", "x")
    monkeypatch.setenv("SHOPS_AUTO", "0")
    sys.modules.pop("server", None)
    s = importlib.import_module("server")
    monkeypatch.setattr(s, "shops_refresh", s.shops_refresh)   # keep real
    from fastapi.testclient import TestClient
    return s, TestClient(s.app)


# ---------------- shop crawler: the real shape of a 3D Eksperten (Shopify) product
TBL = lambda rows: "<table><tbody>" + "".join(f"<tr><td><p><span>{a}</span></p></td><td><p><span>{b}</span></p></td></tr>" for a, b in rows) + "</tbody></table>"
PBT = {"title": "3DE Premium - PBT+ - Pirate Black - 1.75mm - 1kg", "handle": "pbt-pirate-black", "vendor": "3DE Premium", "product_type": "Filament",
       "tags": ["Filament"], "body_html": TBL([("Mærke", "3DE Premium"), ("Materiale", "PBT+"), ("Farve", "Pirate Black"), ("Diameter", "1.75mm"),
                                                ("Vægt", "1 kg"), ("Dyse temperatur", "235 °C"), ("Byggeplade temperatur", "65 °C")]),
       "variants": [{"sku": "201601", "price": "299.95", "available": True}], "images": [{"src": "https://cdn.shopify.com/a.jpg"}]}
SUP = {"title": "3DSUPREME - PETG - Bright White - 1.75mm - 1kg", "handle": "3dsupreme-petg-bright-white", "vendor": "3DSUPREME", "product_type": "Filament",
       "tags": [], "body_html": "", "variants": [{"price": "149.95"}], "images": []}
GLUE = {"title": "3DSUPREME Lim - Buildplate Adhesive Glue - 50ml", "handle": "glue", "vendor": "3DSUPREME", "product_type": "Tilbehør", "tags": ["Lim"], "body_html": "", "variants": [{}], "images": []}


def test_shop_product_parse(srv):
    s, _ = srv
    m = s.shop_product(PBT, "https://3deksperten.dk/collections/filament")
    assert (m["brand"], m["name"], m["type"], m["color"]) == ("3DE Premium", "PBT+ Pirate Black", "PBT", "#1a1a1a")
    assert m["props"]["min_print_temperature"] == 235 and m["props"]["max_bed_temperature"] == 65
    assert m["packages"][0]["w"] == 1000 and m["packages"][0]["price"] == 299.95
    assert s.shop_product(GLUE, "https://3deksperten.dk") is None          # accessories are not filament


def test_shop_crawl_and_barcode(srv, monkeypatch):
    s, c = srv
    page = {"n": 0}
    def fake_get(u, accept="application/json", timeout=20):
        if "products.json" in u:
            return json.dumps({"products": [PBT, SUP] if "page=1" in u else []})
        if "3dsupreme-petg-bright-white" in u:
            return '<script type="application/ld+json">{"@type":"Product","offers":{"gtin13":"7426934816617"}}</script>'
        return "<html></html>"
    monkeypatch.setattr(s, "_get", fake_get)
    monkeypatch.setattr(s.time, "sleep", lambda x: None)
    r = s.shops_refresh()
    assert r["count"] == 2 and not r["errors"]
    assert c.get("/api/catalog?q=3dsupreme").json()["total"] == 1
    hit = c.post("/api/scan/resolve", json={"code": "7426934816617"}).json()
    assert hit["kind"] == "catalog", hit                                     # the EAN was learnt from the product page
    assert any("filamenter fundet" in e["msg"] for e in c.get("/api/log?area=shops").json()["items"])


# ---------------- Part-DB: categories given only by @id, and sub-categories
CATS = [{"@id": "/api/categories/1", "name": "3D-print", "parent": None}, {"@id": "/api/categories/64", "name": "Filament", "parent": "/api/categories/1"},
        {"@id": "/api/categories/70", "name": "PLA", "parent": {"@id": "/api/categories/64"}}, {"@id": "/api/categories/63", "name": "Reservedele", "parent": "/api/categories/1"}]
PARTS = [{"@id": "/api/parts/1", "name": "Prusament PETG Jet Black 1kg", "category": {"@id": "/api/categories/64", "name": "Filament"}, "manufacturer": {"name": "Prusament"}, "partLots": []},
         {"@id": "/api/parts/2", "name": "Nozzle 0.6", "category": {"@id": "/api/categories/63", "name": "Reservedele"}, "manufacturer": {"name": "Prusa"}, "partLots": []},
         {"@id": "/api/parts/4", "name": "Prusament PLA Galaxy Black", "category": {"@id": "/api/categories/70", "name": "PLA"}, "manufacturer": {"name": "Prusament"}, "partLots": []},
         {"@id": "/api/parts/5", "name": "Bowden coupler", "category": "/api/categories/64", "manufacturer": {"name": "X"}, "partLots": []}]


def test_partdb(srv, monkeypatch):
    s, c = srv
    import urllib.parse as up
    asked = []
    def fake_pdb(path, raw=False):
        # behaves like Part-DB: category=64++ is 64 and every category under it; an IRI matches nothing
        if path.startswith("/api/categories"):
            return {"hydra:member": CATS}
        asked.append(path)
        qs = up.parse_qs(up.urlparse(path).query)
        c = (qs.get("category") or [""])[0]
        if not c:
            return {"hydra:member": PARTS, "hydra:totalItems": len(PARTS)}
        if c.startswith("/"):
            return {"hydra:member": [], "hydra:totalItems": 0}
        ids = {"64++": {64, 70}}.get(c, {int(x) for x in c.split(",") if x.isdigit()})
        cid = lambda p: int(str(p["category"]["@id"] if isinstance(p["category"], dict) else p["category"]).rsplit("/", 1)[-1])
        m = [p for p in PARTS if cid(p) in ids]
        return {"hydra:member": m, "hydra:totalItems": len(m)}
    monkeypatch.setattr(s, "_pdb", fake_pdb)
    cats = c.get("/api/import/partdb/categories").json()["items"]
    assert {"id": "70", "path": "3D-print → Filament → PLA"} in cats
    r = c.get("/api/import/partdb?category=64").json()
    names = {i["name"]: i["filament_like"] for i in r["items"]}
    assert names == {"Prusament PETG Jet Black 1kg": True, "Prusament PLA Galaxy Black": True, "Bowden coupler": False}
    assert "category=64%2B%2B" in asked[0]                                    # Part-DB's own filter, with sub-categories
    assert any("Spurgte Part-DB" in e["msg"] for e in c.get("/api/log?area=partdb").json()["items"])
    assert c.get("/api/import/partdb").status_code == 400                    # a category must be chosen


# ---------------- spools: K-number change and swap
def test_renumber(srv):
    s, c = srv
    fid = c.post("/api/filaments", json={"brand": "Test", "name": "PLA Red", "type": "PLA"}).json()["id"]
    a = c.post("/api/spools", json={"filament_id": fid, "count": 1}).json()["ids"][0]
    b = c.post("/api/spools", json={"filament_id": fid, "count": 1}).json()["ids"][0]
    assert c.post(f"/api/spools/{a}/renumber", json={"to": "K050"}).json()["code"] == "K050"
    assert c.post(f"/api/spools/50/renumber", json={"to": f"K{b:03d}"}).status_code == 409
    r = c.post(f"/api/spools/50/renumber", json={"to": f"K{b:03d}", "swap": True}).json()
    assert r["swapped"] == "K050"
    assert c.get("/api/next-code").json()["code"] == f"K{b + 1:03d}"         # a jump to K050 doesn't move the counter


# ---------------- locations: room → area → place
def test_areas(srv):
    s, c = srv
    rid = c.post("/api/rooms", json={"name": "Kontor"}).json()["id"]
    aid = c.post("/api/areas", json={"room_id": rid, "name": "Gulv"}).json()["id"]
    lid = c.post("/api/locations", json={"name": "Under skrivebordet", "room_id": rid, "area_id": aid}).json()["id"]
    l = next(x for x in c.get("/api/locations").json() if x["id"] == lid)
    assert l["label"] == "Kontor · Gulv · Under skrivebordet"
    c.delete(f"/api/areas/{aid}")
    l = next(x for x in c.get("/api/locations").json() if x["id"] == lid)
    assert l["area_id"] is None and l["label"] == "Kontor · Under skrivebordet"


def test_pages_load(srv):
    s, c = srv
    for u in ("/", "/api/version", "/api/stock", "/api/log", "/api/shops", "/api/catalog?q=prusament"):
        assert c.get(u).status_code == 200, u


def test_get_waits_on_429(srv, monkeypatch):
    s, _ = srv
    import io, urllib.error
    calls = {"n": 0}
    class R(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False
    def fake_open(req, timeout=20):
        if "shop.test" not in req.full_url:          # a background read from another test – not ours
            raise urllib.error.URLError("offline in tests")
        calls["n"] += 1
        if calls["n"] < 3:
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {"Retry-After": "7"}, None)
        return R(b'{"ok": 1}')
    slept = []
    monkeypatch.setattr(s.urllib.request, "urlopen", fake_open)
    monkeypatch.setattr(s.time, "sleep", lambda x: slept.append(x))
    monkeypatch.setattr(s, "applog", lambda *a, **k: None)
    assert s._get("https://shop.test/x") == '{"ok": 1}' and slept == [7, 7]
    calls["n"] = -10
    with pytest.raises(s.TooBusy):
        s._get("https://shop.test/x")


def test_shop_busy_keeps_list(srv, monkeypatch):
    s, c = srv
    def fake_get(u, accept="application/json", timeout=20):
        if "products.json" in u:
            return json.dumps({"products": [PBT, SUP] if "page=1" in u else []})
        raise s.TooBusy("busy")
    monkeypatch.setattr(s, "_get", fake_get)
    monkeypatch.setattr(s.time, "sleep", lambda x: None)
    r = s.shops_refresh()
    assert r["count"] == 2                                                   # the list is kept even when the product pages are refused
    assert c.get("/api/catalog?q=3dsupreme").json()["total"] == 1


def test_mcp_browser_page(srv):
    s, c = srv
    key = c.put("/api/mcp", json={"on": True}).json()["url"].rsplit("/", 1)[-1]
    r = c.get(f"/mcp/{key}", headers={"accept": "text/html"})
    assert r.status_code == 200 and "MCP" in r.text                          # a browser gets a page that says what it is
    assert c.get(f"/mcp/{key}", headers={"accept": "text/event-stream"}).status_code == 405
    assert c.get("/mcp/wrong", headers={"accept": "text/html"}).status_code == 401
    r = c.post(f"/mcp/{key}", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()
    assert any(t["name"] == "enough_filament" for t in r["result"]["tools"])


def test_search_all(srv):
    s, c = srv
    rid = c.post("/api/rooms", json={"name": "Kontor"}).json()["id"]
    lid = c.post("/api/locations", json={"name": "Gulv", "room_id": rid}).json()["id"]
    fid = c.post("/api/filaments", json={"brand": "Prusament", "name": "PETG Mango Yellow", "type": "PETG"}).json()["id"]
    c.post("/api/spools", json={"filament_id": fid, "count": 1, "location_id": lid})
    r = c.get("/api/search?q=mango").json()
    assert len(r["filaments"]) == 1 and len(r["spools"]) == 1
    # one entry: the filament with its spool – not the spool as a second hit
    assert len(r["stock"]) == 1 and r["stock"][0]["filament"]["id"] == fid and len(r["stock"][0]["spools"]) == 1
    # a spool found by its place brings its filament along, with just that spool
    k = c.get("/api/search?q=kontor").json()["stock"]
    assert len(k) == 1 and [x["filament_id"] for x in k[0]["spools"]] == [fid]
    assert len(c.get("/api/search?q=kontor gulv").json()["locations"]) == 1
    assert c.get("/api/search?q=zzzz").json()["spools"] == []


def test_scheduled_build_is_not_pending(srv, monkeypatch):
    """The weekly catalogue build is made from a Deploy commit; the code commit under it must not show as 'being built'."""
    srv, _ = srv
    feed = [("a581d8c" + "0" * 33, "Deploy image sha-277a4893045cb5286087e793514acea3dd03177f-c119 [skip ci]"),
            ("277a489" + "0" * 33, "Deploy image sha-2c393b90253081a486e84e220ba30d297934e1a2 [skip ci]"),
            ("2c393b9" + "0" * 33, "Spools get a batch number")]
    monkeypatch.setattr(srv, "_commits_feed", lambda: feed)
    srv._latest.update(t=0, pending="", pending_msg="")
    srv.latest_built(True)
    assert srv._latest["pending"] == ""
    monkeypatch.setattr(srv, "_is_docs_only", lambda sha: sha.startswith("d0c"))
    feed.insert(0, ("abc1234" + "0" * 33, "New feature"))
    srv._latest["t"] = 0
    srv.latest_built(True)
    assert srv._latest["pending"].startswith("abc1234")


def test_docs_only_commit_is_not_new_software(srv, monkeypatch):
    """A brochure/README push starts no build, so it must not show 'new version on the way'."""
    srv, _ = srv
    feed = [("d0c5555" + "0" * 33, "Brochure page 7"),
            ("a581d8c" + "0" * 33, "Deploy image sha-2c393b90253081a486e84e220ba30d297934e1a2 [skip ci]"),
            ("2c393b9" + "0" * 33, "Spools get a batch number")]
    monkeypatch.setattr(srv, "_commits_feed", lambda: feed)
    monkeypatch.setattr(srv, "_is_docs_only", lambda sha: sha.startswith("d0c"))
    srv._latest.update(t=0, pending="", pending_msg="")
    srv.latest_built(True)
    assert srv._latest["pending"] == ""
    feed.insert(0, ("c0de123" + "0" * 33, "Real change"))     # code above docs → that one is pending
    srv._latest["t"] = 0
    srv.latest_built(True)
    assert srv._latest["pending"].startswith("c0de123")


def test_docs_only_matches_build_paths_ignore(srv):
    srv, _ = srv
    yml = open(os.path.join(os.path.dirname(__file__), "..", ".github", "workflows", "docker.yml")).read()
    assert "'docs/**'" in yml and "'**.md'" in yml and "docker-compose.yml" in yml
    for f, docs in [("docs/brochure/index.html", True), ("README.md", True), ("docker-compose.yml", True),
                    ("app/server.py", False), ("app/static/app.js", False)]:
        assert any(r.search(f) for r in srv.DOCS_ONLY) == docs, f


def test_best_package_prefers_known_diameter_then_175(srv):
    s, _ = srv
    pk = [{"w": 2200, "d": 2.85, "gtin": "637"}, {"w": 750, "d": 1.75, "gtin": "552"}, {"w": 2200, "d": 1.75, "gtin": "620"}]
    assert s._best_package(pk)["d"] == 1.75                       # nothing known: 1.75 mm, not 2.85 by chance
    assert s._best_package(pk, None, 2200)["gtin"] == "620"        # weight from Part-DB
    assert s._best_package(pk, 2.85, 2200)["gtin"] == "637"        # Part-DB says 2.85


def test_fix_285_moves_catalogue_import_to_175(srv, monkeypatch):
    s, cl = srv
    m = {"slug": "x-cf", "brand": "X", "name": "CF", "type": "CPE", "color": "#000000", "tags": [], "props": {},
         "packages": [{"w": 2200, "d": 2.85, "gtin": "637"}, {"w": 2200, "d": 1.75, "gtin": "620"}]}
    monkeypatch.setattr(s, "catalog", lambda: {"by_slug": {"x-cf": m}, "materials": [m]})
    with s.tx() as c:
        c.execute("DELETE FROM meta WHERE k='fix285'")
        fid = s._save_filament(c, {"catalog_slug": "x-cf", "brand": "X", "name": "CF", "type": "CPE", "diameter": 2.85, "nominal_g": 2200, "gtin": "637"})
    assert s.fix_285_imports() == 1
    with s.tx() as c:
        f = s.one(c, "SELECT diameter, gtin FROM filaments WHERE id=?", fid)
    assert f["diameter"] == 1.75 and f["gtin"] == "620"
    assert s.fix_285_imports() == 0                                # only once


def test_diameter_is_always_175_or_285(srv):
    s, cl = srv
    for v, want in (("2,85", 2.85), ("3", 2.85), ("1.75", 1.75), ("", 1.75), ("abc", 1.75), (1.8, 1.75)):
        r = cl.post("/api/filaments", json={"brand": "T", "name": f"d{v}", "type": "PLA", "diameter": v}).json()
        assert cl.get(f"/api/filaments/{r['id']}").json()["diameter"] == want


def test_ai_key_is_never_returned_and_answer_is_cleaned(srv, monkeypatch):
    s, cl = srv
    monkeypatch.setattr(s, "_ai_model_list", lambda: [{"id": "google/x-flash", "name": "X Flash", "created": 2, "cost": 0.004, "ctx": 100000},
                                                       {"id": "openai/y-mini", "name": "Y mini", "created": 1, "cost": 0.002, "ctx": 100000}])
    assert cl.post("/api/ai/filament", json={"q": "123"}).status_code == 400          # no key yet
    assert cl.put("/api/ai", json={"key": "nope"}).status_code == 400
    r = cl.put("/api/ai", json={"key": "sk-or-v1-abcdefghijklmnopqrstuvwxyz"}).json()
    assert r["key_set"] and "abcdefghij" not in str(r) and "abcdefghij" not in cl.get("/api/ai").text
    assert "abcdefghij" not in cl.get("/api/export").text
    assert r["model"] == "openai/y-mini"                                               # cheapest of the big three by default
    seen = {}

    def fake_call(key, model, messages, web):
        seen.update(key=key, model=model, web=web)
        return {"brand": "eSUN", "type": "petg", "diameter": 1.8, "color": "white", "gtin": "69-22572-264090", "nozzle_min": 999,
                "dry_time": "240", "tags": ["Silk"], "sources": ["https://x.test/p"]}, {"cost": 0.001}
    monkeypatch.setattr(s, "_ai_call", fake_call)
    out = cl.post("/api/ai/filament", json={"q": "6922572264090"}).json()
    assert seen["web"] and seen["key"].startswith("sk-or-")
    f = out["fields"]
    assert f["type"] == "PETG" and f["diameter"] == 1.75 and f["gtin"] == "6922572264090" and f["dry_time"] == 240 and f["tags"] == ["silk"]
    assert "color" not in f and "nozzle_min" not in f                                  # not #rrggbb / out of range → dropped
    monkeypatch.setattr(s, "_ai_call", lambda *a: ({"brand": "Creality", "maker_url": "https://motivs.eu/p", "product_url": "https://motivs.eu/p",
                                                     "sources": []}, {}))
    assert "maker_url" not in cl.post("/api/ai/filament", json={"q": "6971636402138"}).json()["fields"]   # a shop is not the maker
    monkeypatch.setattr(s, "_ai_call", lambda *a: ({"brand": "Creality", "maker_url": "https://www.creality.com/p", "sources": []}, {}))
    assert cl.post("/api/ai/filament", json={"q": "6971636402138"}).json()["fields"]["maker_url"].startswith("https://www.creality.com")
    cl.put("/api/ai", json={"clear_key": True})
    assert not cl.get("/api/ai").json()["key_set"]


def test_ai_steps_down_when_provider_refuses_json_schema(srv, monkeypatch):
    s, cl = srv
    import io, urllib.error
    forms = []

    def fake_post(key, body):
        rf = (body.get("response_format") or {}).get("type", "prompt")
        forms.append(rf)
        if rf != "prompt":
            raise urllib.error.HTTPError("u", 400, "Bad", {}, io.BytesIO(b'{"error":{"message":"Provider returned error","metadata":{"raw":"{\\"error\\":{\\"message\\":\\"schema not supported\\"}}"}}}'))
        return {"choices": [{"message": {"content": "```json\n{\"brand\": \"eSUN\", \"type\": \"pla\"}\n```"}}]}
    monkeypatch.setattr(s, "_ai_post", fake_post)
    data, _ = s._ai_call("k", "anthropic/m", [{"role": "system", "content": "x"}, {"role": "user", "content": "y"}], False)
    assert data["brand"] == "eSUN" and forms == ["json_schema", "json_object", "prompt"]
    forms.clear()
    s._ai_call("k", "anthropic/m", [{"role": "system", "content": "x"}, {"role": "user", "content": "y"}], False)
    assert forms == ["prompt"]                      # remembered which form this model takes


def test_ai_lookups_are_counted_per_model(srv, monkeypatch):
    s, cl = srv
    monkeypatch.setattr(s, "_ai_model_list", lambda: [{"id": "openai/y-mini", "name": "Y", "created": 1, "cost": 0.002, "ctx": 100000}])
    cl.put("/api/ai", json={"key": "sk-or-v1-abcdefghijklmnopqrstuvwxyz"})
    monkeypatch.setattr(s, "_page_text", lambda u: "URL: " + u)
    monkeypatch.setattr(s, "_ai_call", lambda *a: ({"brand": "eSUN", "type": "PETG", "density": 1.27}, {"cost": 0.001}))
    r = cl.post("/api/ai/filament", json={"q": "https://x.test/p"}).json()
    cl.post("/api/ai/used", json={"id": r["id"], "used": 2, "offered": 3})

    def boom(*a):
        raise s.HTTPException(422, "OpenRouter svarede HTTP 400")
    monkeypatch.setattr(s, "_ai_call", boom)
    assert cl.post("/api/ai/filament", json={"q": "https://x.test/q"}).status_code == 422
    it = cl.get("/api/ai/stats").json()["items"]
    assert len(it) == 1 and it[0]["n"] == 2 and it[0]["errors"] == 1 and it[0]["taken_pct"] == 67


def test_brother_status_and_probe_never_touch_the_print_port(monkeypatch):
    import sys, os, socket
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
    import brother_pt as b
    def no_tcp(*a, **k):
        raise AssertionError("port 9100 must not be opened just to ask for status")   # it can feed and cut tape
    monkeypatch.setattr(socket, "create_connection", no_tcp)
    data = bytes.fromhex("80 20 42 30 6f 30 04 00 00 00 0c 01" + " 00" * 12 + " 06 08" + " 00" * 6)   # Henrik's printer, over SNMP
    monkeypatch.setattr(b, "_snmp_get", lambda host, oids, raw=False, **k: {oids[0]: (0x04, data)} if raw else {"1.3.6.1.2.1.1.1.0": "Brother"})
    b._variant.clear(); b._snmp_cache.clear()
    st = b.status("p.test")
    assert st["source"] == "snmp" and st["tape_mm"] == 12 and st["media_name"] == "lamineret" and st["tape_color"] == "gul" and st["text_color"] == "sort"
    found, lines = b.probe("p.test")
    assert found and any("Rå bytes" in l for l in lines)


def test_brother_colour_correction_per_cassette(srv, monkeypatch):
    s, cl = srv
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
    import brother_pt as b
    yellow = {"width_mm": 12, "tape_mm": 12, "media": 1, "media_name": "lamineret", "errors": [], "tape_color": "gul", "text_color": "sort",
              "tape_hex": "#ffd600", "text_hex": "#000000", "color_codes": [6, 8], "source": "snmp"}
    monkeypatch.setattr(b, "status", lambda host: dict(yellow))
    with s.tx() as c:
        s._set_meta(c, "brother_host", "p.test")
    r = cl.post("/api/brother/colorfix", json={"tape_code": 1, "text_code": 8}).json()["status"]
    assert r["tape_color"] == "hvid" and r["color_fixed"] and r["reported_tape"] == "gul"
    other = dict(yellow, color_codes=[1, 8], tape_color="hvid")
    monkeypatch.setattr(b, "status", lambda host: dict(other))
    assert not cl.get("/api/brother").json()["status"].get("color_fixed")        # another kind of cassette is shown as reported
    monkeypatch.setattr(b, "status", lambda host: dict(yellow))
    cl.post("/api/brother/colorfix", json={"clear": True})
    assert cl.get("/api/brother").json()["status"]["tape_color"] == "gul"


def test_maker_site_is_the_brands_own(srv):
    s, _ = srv
    assert s._is_maker_site("https://www.creality.com/products/hyper-petg", "Creality")
    assert s._is_maker_site("https://www.prusa3d.com/product/prusament-petg/", "Prusament")
    assert s._is_maker_site("https://esun3d.com/petg", "eSUN")
    assert s._is_maker_site("https://3dsupreme.dk/x", "3DSUPREME")
    assert not s._is_maker_site("https://motivs.eu/creality-hyper-petg", "Creality")
    assert not s._is_maker_site("https://www.amazon.de/dp/B0", "Creality")


def test_shop_link_called_maker_page_is_renamed(srv):
    s, c = srv
    fid = c.post("/api/filaments", json={"brand": "Creality", "name": "Hyper PETG Grey", "type": "PETG"}).json()["id"]
    with s.tx() as db:
        db.execute("INSERT INTO links(filament_id,kind,label,url,created) VALUES(?,?,?,?,?)", (fid, "product", "Producentens produktside", "https://motivs.eu/x", 0))
        db.execute("INSERT INTO links(filament_id,kind,label,url,created) VALUES(?,?,?,?,?)", (fid, "product", "Producentens produktside", "https://www.creality.com/x", 0))
        db.execute("INSERT INTO links(filament_id,kind,label,url,created) VALUES(?,?,?,?,?)", (fid, "buy", "", "https://shop.dk/a", 0))
        db.execute("INSERT INTO links(filament_id,kind,label,url,created) VALUES(?,?,?,?,?)", (fid, "product", "Producentens produktside", "https://shop.dk/a?x", 0))
        s._fix_maker_links(db)
        rows = {r["url"]: (r["kind"], r["label"]) for r in db.execute("SELECT * FROM links WHERE filament_id=?", (fid,))}
    assert rows["https://motivs.eu/x"] == ("buy", "motivs.eu")
    assert rows["https://www.creality.com/x"] == ("product", "Producentens produktside")
    assert "https://shop.dk/a?x" not in rows and "https://shop.dk/a" in rows      # duplicate of a shop link: removed


ECB_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?><gesmes:Envelope><Cube><Cube time='2026-12-28'>
<Cube currency='USD' rate='1.0400'/><Cube currency='DKK' rate='7.4610'/><Cube currency='SEK' rate='11.50'/></Cube></Cube></gesmes:Envelope>"""


def test_ecb_rates_are_dkk_per_unit(srv):
    s, _ = srv
    date, r = s._fx_parse(ECB_SAMPLE)
    assert date == "2026-12-28" and r["EUR"] == 7.461
    assert abs(r["USD"] - 7.461 / 1.04) < 1e-9 and abs(r["SEK"] - 7.461 / 11.5) < 1e-9


def test_stock_rows_keep_their_currency_totals_are_dkk(srv, monkeypatch):
    s, c = srv
    monkeypatch.setattr(s, "_fx", {"t": s.time.time(), "date": "2026-12-28", "rates": s._fx_parse(ECB_SAMPLE)[1]})
    f = c.post("/api/filaments", json={"brand": "Creality", "name": "Hyper PETG Grey", "type": "PETG", "nominal_g": 1000}).json()["id"]
    c.post(f"/api/filaments/{f}/links", json={"url": "https://motivs.eu/x", "kind": "buy", "price": 14.9, "currency": "EUR"})
    c.post("/api/spools", json={"filament_id": f, "count": 1, "remaining_g": 1000})
    g = c.post("/api/filaments", json={"brand": "3DSUPREME", "name": "PETG White", "type": "PETG", "nominal_g": 1000}).json()["id"]
    c.post("/api/spools", json={"filament_id": g, "count": 1, "remaining_g": 500, "price": 100})
    d = c.get("/api/stock").json()
    row = next(x for x in d["spools"] if x["filament_id"] == f)
    assert row["currency"] == "EUR" and row["value"] == 14.9 and row["value_dkk"] == round(14.9 * 7.461, 2)
    it = next(x for x in d["items"] if x["id"] == f)
    assert it["value"] == 14.9 and it["value_currency"] == "EUR"
    assert d["total"]["currency"] == "DKK" and d["total"]["value"] == round(14.9 * 7.461 + 50, 2)
    assert d["fx"]["date"] == "2026-12-28" and d["fx"]["rates"] == {"EUR": 7.461}


def test_portainer_install_keeps_stack_env_and_hides_token(srv, monkeypatch):
    s, c = srv
    calls = []
    stack = {"Id": 7, "Name": "koch-spool", "EndpointId": 3, "Env": [{"name": "OPENROUTER_KEY", "value": "x"}],
             "GitConfig": {"ReferenceName": "refs/heads/main"}}

    def fake(conf, method, path, body=None):
        calls.append((method, path, body))
        return [stack, {"Id": 8, "Name": "partdb"}] if path == "/api/stacks" else {"Id": 7}
    monkeypatch.setattr(s, "_pt_call", fake)
    assert c.put("/api/portainer", json={"url": "https://10.0.0.20:9443/", "token": "short"}).status_code == 400
    assert c.put("/api/portainer", json={"url": "portainer.kocheng.dk/#!/home"}).json()["url"] == "https://portainer.kocheng.dk"
    r = c.put("/api/portainer", json={"url": "https://10.0.0.20:9443", "token": "ptr_" + "a" * 40, "test": True}).json()
    assert r["token_set"] and r["test"]["stack"] == "koch-spool" and "aaaa" not in str(r) and "aaaa" not in c.get("/api/portainer").text
    assert "aaaa" not in c.get("/api/export").text
    s.pt_install("abc1234")
    m, path, body = calls[-1]
    assert m == "PUT" and path == "/api/stacks/7/git/redeploy?endpointId=3"
    assert body["env"] == stack["Env"] and body["pullImage"] and body["repositoryReferenceName"] == "refs/heads/main"
    # automatic: once per new version
    n = len(calls); s._pt.update(sha="", t=0)
    s._pt_auto("def5678"); s.time.sleep(0.3); s._pt_auto("def5678"); s.time.sleep(0.3)
    assert sum(1 for x in calls[n:] if x[0] == "PUT") == 1
    c.put("/api/portainer", json={"stack": "nope", "auto": False})
    assert c.put("/api/portainer", json={"test": True}).status_code == 404


def test_portainer_found_on_the_docker_host(srv, monkeypatch):
    s, c = srv
    monkeypatch.setattr(s, "_gateway", lambda: "172.18.0.1")
    seen = []

    def fake(conf, method, path, body=None):
        seen.append(conf["url"] + path)
        if path == "/api/system/status":
            if conf["url"] == "https://172.18.0.1:9443":
                return {"Version": "2.21.0", "InstanceID": "x"}
            raise RuntimeError("no")
        return [{"Id": 1, "Name": "koch-spool", "EndpointId": 3}]
    monkeypatch.setattr(s, "_pt_call", fake)
    r = c.put("/api/portainer", json={"url": "", "token": "ptr_" + "b" * 40, "test": True})
    assert r.status_code == 200 and r.json()["url"] == "https://172.18.0.1:9443" and r.json()["test"]["stack"] == "koch-spool"
    c.put("/api/portainer", json={"clear_token": True})
    assert "Adgangsnøglen mangler" in c.put("/api/portainer", json={"test": True}).json()["detail"]


def test_ai_credit_never_returns_keys(srv, monkeypatch):
    s, c = srv
    c.put("/api/ai", json={"key": "sk-or-v1-" + "k" * 30, "mgmt_key": "sk-or-v1-" + "m" * 30})
    class R:
        def __init__(self, d): self.d = d
        def read(self): return json.dumps({"data": self.d}).encode()
    def fake(req, timeout=10):
        u = req.full_url if hasattr(req, "full_url") else str(req)
        if "/models" in u:
            return R([])
        return R({"total_credits": 10, "total_usage": 2.5} if u.endswith("/credits") else {"usage": 1.25, "usage_daily": 0.1})
    monkeypatch.setattr(s.urllib.request, "urlopen", fake)
    r = c.get("/api/ai/credit?fresh=1")
    assert r.json()["account"]["left"] == 7.5 and r.json()["key"]["usage"] == 1.25
    for u in ("/api/ai/credit", "/api/ai", "/api/export"):
        assert "kkkkkk" not in c.get(u).text and "mmmmmm" not in c.get(u).text


def test_demo_is_read_only_scrubbed_and_cannot_be_escaped(srv):
    s, c = srv
    f = c.post("/api/filaments", json={"brand": "Prusament", "name": "PETG Galaxy Black", "type": "PETG", "notes": "secret note"}).json()["id"]
    c.post(f"/api/filaments/{f}/links", json={"url": "https://shop.test/x", "price": 199, "currency": "DKK"})
    sid = c.post("/api/spools", json={"filament_id": f, "count": 1, "remaining_g": 800, "price": 250, "notes": "hidden"}).json()["ids"][0]
    c.put("/api/ai", json={"key": "sk-or-v1-" + "z" * 30})
    c.put("/api/demo", json={"on": True, "host": "demo.example.dk"})
    D = {"host": "demo.example.dk"}
    assert c.get("/api/stock", headers=D).status_code == 200
    st = c.get("/api/stock", headers=D).text
    assert '"price"' not in st and '"value"' not in st and "secret note" not in c.get(f"/api/filaments/{f}", headers=D).text
    assert "zzzzzz" not in c.get("/api/ai/credit", headers=D).text           # credit may be read, never a key
    for u in ("/api/ai", "/api/export", "/api/portainer", "/api/mcp", "/api/pool", "/api/smtp", "/api/reports", "/api/demo", "/api/log"):
        assert c.get(u, headers=D).status_code in (403, 404), u
    assert c.get("/mcp/abc", headers=D).status_code == 404
    assert c.put(f"/api/spools/{sid}", json={"remaining_g": 1}, headers=D).status_code == 403
    assert c.post("/api/filaments", json={"name": "x"}, headers=D).status_code == 403
    assert c.delete(f"/api/spools/{sid}", headers=D).status_code == 403
    # a header can only make a request a demo, never the other way round
    for h in ({"host": "demo.example.dk", "x-forwarded-host": "spool.example.dk"}, {"host": "spool.example.dk", "x-forwarded-host": "demo.example.dk"}):
        assert c.get("/api/export", headers=h).status_code in (403, 404)
        assert c.put(f"/api/spools/{sid}", json={"remaining_g": 1}, headers=h).status_code == 403
    assert c.get(f"/api/spools/{sid}").json()["remaining_g"] == 800          # nothing changed
    assert "zzzzzz" not in c.get("/api/version", headers=D).text and c.get("/api/version", headers=D).json()["demo"]
    c.put("/api/demo", json={"on": False})
    assert c.get("/api/stock", headers=D).status_code == 403                  # off = closed


def test_demo_queue_lets_visitors_in_by_turns(srv):
    s, _ = srv
    s._demo_in.clear(); s._demo_wait.clear()
    old = s._demo_max_cur; s._demo_max_cur = 2
    try:
        t = 1000.0
        assert s._demo_queue_pos("a", t) == 0 and s._demo_queue_pos("b", t) == 0
        assert s._demo_queue_pos("c", t) == 1 and s._demo_queue_pos("d", t) == 2
        assert s._demo_queue_pos("c", t + 1) == 1                               # keeps its place
        assert s._demo_queue_pos("b", t + 1) == 0                               # inside stays inside
        # a leaves (idle); c is next
        s._demo_queue_pos("c", t + 20); s._demo_queue_pos("d", t + 20); s._demo_queue_pos("b", t + 170)
        assert s._demo_queue_pos("c", t + s.DEMO_IDLE + 5) == 0
        assert s._demo_queue_pos("d", t + s.DEMO_IDLE + 6) == 1
    finally:
        s._demo_max_cur = old; s._demo_in.clear(); s._demo_wait.clear()


def test_demo_hides_place_names_and_fakes_printing(srv):
    s, c = srv
    g = c.post("/api/rooms", json={"name": "Gang"}).json()["id"]
    a = c.post("/api/areas", json={"name": "Kasser", "room_id": g}).json()["id"]
    l = c.post("/api/locations", json={"name": "Box 1", "room_id": g, "area_id": a}).json()["id"]
    f = c.post("/api/filaments", json={"brand": "Prusament", "name": "PLA Galaxy", "type": "PLA"}).json()["id"]
    sid = c.post("/api/spools", json={"filament_id": f, "count": 1, "remaining_g": 500, "location_id": l}).json()["ids"][0]
    c.put("/api/demo", json={"on": True, "host": "demo.example.dk"})
    s._demo_alias.update(t=0)
    D = {"host": "demo.example.dk"}
    for u in ("/api/locations", "/api/rooms", "/api/areas", "/api/stock", "/api/spools", f"/api/spools/{sid}"):
        t = c.get(u, headers=D).text
        assert "Gang" not in t and "Kasser" not in t and "Box 1" not in t, u
    assert "host" not in c.get("/api/brother", headers=D).json()                 # the printer may be read, not its address
    r = c.post("/api/brother/print", json={"src": f"/label/spool/{sid}.pdf?tape=24"}, headers=D).json()
    assert r["demo"] and r["labels"] == 1
    assert c.get(f"/label/location/{l}/tape.pdf", headers=D).status_code == 403
    assert "Gang" in c.get("/api/rooms").text                                 # the owner still sees the real names


def test_demo_cookie_can_only_make_a_demo(srv):
    s, c = srv
    c.put("/api/demo", json={"on": True, "host": "demo.example.dk"})
    assert c.get("/api/version").json()["demo_host"] == "demo.example.dk"
    c.cookies.set("ksdemoview", "1")
    assert c.get("/api/version").json()["demo"]
    assert c.get("/api/export").status_code in (403, 404) and c.put("/api/demo", json={"on": False}).status_code == 403
    c.cookies.clear()
    c.put("/api/demo", json={"on": False})


def test_demo_part_db_sample_is_small_and_cannot_import(srv):
    s, c = srv
    fake = [{"partdb_id": str(i), "name": f"PLA {i}", "brand": "Prusament", "type": "PLA", "description": "secret note", "lots": [{"amount": 3, "price": 199}],
             "links": ["http://10.0.0.9/x"], "images": [{"partdb": "http://10.0.0.9/m.jpg"}], "catalog": {"photos": ["https://cdn.example/p.jpg"]} if i % 2 else None,
             "filament_like": True} for i in range(9)]
    calls = []
    s.partdb_preview = lambda category="", q="": (calls.append(category), {"count": 9, "items": fake})[1]
    D = {"host": "demo.example.dk"}
    c.put("/api/demo", json={"on": True, "host": "demo.example.dk"})
    assert c.get("/api/demo/partdb", headers=D).json()["on"] is False          # nothing until the owner picks a category
    c.put("/api/demo", json={"partdb_cat": "63"})
    r = c.get("/api/demo/partdb", headers=D).json()
    assert r["on"] and len(r["items"]) == 5 and calls == ["63"]
    t = json.dumps(r)
    for bad in ("secret note", "10.0.0.9", "199", "partdb_id", "lots"):
        assert bad not in t, bad
    c.get("/api/demo/partdb", headers=D)
    assert calls == ["63"]                                                       # cached: visitors never hammer Part-DB
    assert c.get("/api/import/partdb?category=63", headers=D).status_code == 403
    assert c.get("/api/import/partdb/categories", headers=D).status_code == 403
    assert c.post("/api/import/partdb", json={"items": fake}, headers=D).status_code == 403
    assert c.put("/api/demo", json={"partdb_cat": ""}, headers=D).status_code == 403


def test_demo_visitors_are_counted_by_country_without_ip(srv):
    s, c = srv
    c.put("/api/demo", json={"on": True, "host": "demo.example.dk"})
    for cc, ip in (("DK", "1.2.3.4"), ("US", "5.6.7.8")):
        v = __import__("fastapi.testclient", fromlist=["TestClient"]).TestClient(s.app)
        H = {"host": "demo.example.dk", "cf-ipcountry": cc, "cf-connecting-ip": ip}
        v.get("/", headers=H); v.get("/api/stock", headers=H)
    st = c.get("/api/demo/stats").json()
    assert st["visitors"]["today"] == 2 and st["now"]["inside"] == 2
    assert {x["country"] for x in st["countries"]} == {"DK", "US"}
    assert "1.2.3.4" not in json.dumps(st) and "5.6.7.8" not in json.dumps(st)
    with s.tx() as db:
        assert "1.2.3.4" not in json.dumps(s.rows(db.execute("SELECT * FROM demo_visits")))
    assert c.get("/api/demo/stats", headers={"host": "demo.example.dk"}).status_code == 403   # visitors cannot see it


def test_demo_queue_size_can_be_set_and_previewed(srv):
    s, c = srv
    c.put("/api/demo", json={"on": True, "host": "demo.example.dk", "max": 1})
    assert c.get("/api/demo").json()["max"] == 1
    TC = __import__("fastapi.testclient", fromlist=["TestClient"]).TestClient
    a, b = TC(s.app), TC(s.app)
    H = {"host": "demo.example.dk"}
    assert "DEMO" in a.get("/", headers=H).text or a.get("/api/version", headers=H).status_code == 200
    q = b.get("/", headers=H).text
    assert "number 1 in the queue" in q                                        # the second visitor waits
    st = c.get("/api/demo/stats").json()
    assert st["now"] == {"inside": 1, "waiting": 1, "max": 1}
    p = c.get("/api/demo/queue-preview?pos=3").text
    assert "number 3 in the queue" in p and "refresh" not in p
    assert a.get("/api/demo/queue-preview", headers=H).status_code == 403    # not for visitors
    assert c.put("/api/demo", json={"max": 0}).status_code == 400


def test_demo_visit_keeps_city_from_cloudflare(srv):
    s, c = srv
    c.put("/api/demo", json={"on": True, "host": "demo.example.dk", "max": 10})
    TC = __import__("fastapi.testclient", fromlist=["TestClient"]).TestClient
    v = TC(s.app)
    v.get("/", headers={"host": "demo.example.dk", "cf-ipcountry": "DK", "cf-ipcity": "K\u00f8benhavn".encode("utf-8"),
                        "cf-connecting-ip": "9.9.9.9"})
    st = c.get("/api/demo/stats").json()
    assert {"country": "DK", "city": "København", "n": 1} in st["cities"]
    assert st["log"][0]["city"] == "København" and "9.9.9.9" not in json.dumps(st)


def test_demo_load_shows_when_the_cap_was_reached(srv):
    s, c = srv
    s._demo_in.clear(); s._demo_wait.clear(); s._demo_load_mem.update(b=0, **{"in": 0, "wait": 0, "saved": 0})
    c.put("/api/demo", json={"on": True, "host": "demo.example.dk", "max": 1})
    TC = __import__("fastapi.testclient", fromlist=["TestClient"]).TestClient
    a, b = TC(s.app), TC(s.app)
    H = {"host": "demo.example.dk"}
    a.get("/", headers=H); b.get("/", headers=H); b.get("/", headers=H)
    r = c.get("/api/demo/load").json()
    h = r["hours"][int(time.strftime("%H"))]
    assert h["inside"] == 1 and h["waiting"] == 1 and h["cap"] == 1
    assert r["hit"] and r["hit"][0]["waiting"] == 1
    assert a.get("/api/demo/load", headers=H).status_code == 403


def test_demo_never_shows_the_owner_address(srv, monkeypatch):
    s, c = srv
    monkeypatch.setattr(s, "PUBLIC_URL", "https://spool.secret-home.dk")
    c.put("/api/demo", json={"on": True, "host": "demo.example.dk", "max": 10})
    TC = __import__("fastapi.testclient", fromlist=["TestClient"]).TestClient
    v = TC(s.app); H = {"host": "demo.example.dk"}
    v.get("/", headers=H)
    for u in ("/api/version", "/api/overview", "/api/spools", "/api/stock", "/api/locations", "/api/brother", "/"):
        assert "secret-home" not in v.get(u, headers=H).text, u
    req = type("R", (), {"headers": {"host": "demo.example.dk"}, "cookies": {}, "url": type("U", (), {"hostname": "demo.example.dk"})(), "base_url": "http://x/"})()
    assert s.base_url(req) == "https://demo.example.dk"


def test_demo_pages_carry_a_link_preview(srv):
    s, c = srv
    c.put("/api/demo", json={"on": True, "host": "demo.example.dk", "max": 1})
    TC = __import__("fastapi.testclient", fromlist=["TestClient"]).TestClient
    first = TC(s.app).get("/", headers={"host": "demo.example.dk"}).text
    queued = TC(s.app).get("/", headers={"host": "demo.example.dk"}).text
    for page in (first, queued):
        assert 'property="og:image"' in page and 'og:title' in page
    assert "number 1 in the queue" in queued


def test_demo_link_robots_are_counted_apart_and_free_their_place(srv):
    s, c = srv
    s._demo_in.clear(); s._demo_wait.clear()
    c.put("/api/demo", json={"on": True, "host": "demo.example.dk", "max": 10})
    TC = __import__("fastapi.testclient", fromlist=["TestClient"]).TestClient
    TC(s.app).get("/", headers={"host": "demo.example.dk", "cf-ipcountry": "DK"})
    TC(s.app).get("/", headers={"host": "demo.example.dk", "cf-ipcountry": "US", "user-agent": "facebookexternalhit/1.1"})
    st = c.get("/api/demo/stats").json()
    assert st["visitors"]["today"] == 1 and st["visitors"]["robots"] == 1
    assert [x["country"] for x in st["countries"]] == ["DK"]
    assert any(v["bot"] for v in st["log"])
    import time as _t
    assert sum(1 for t in s._demo_in.values() if _t.time() - t <= s.DEMO_IDLE - 60) == 1   # the robot's place runs out in ~10 s


# ---------------- friends only learn where the spools lie when the owner switches it on
def test_shared_stock_hides_locations(srv):
    s, c = srv
    fid = c.post("/api/filaments", json={"brand": "Test", "name": "PETG Black", "type": "PETG"}).json()["id"]
    c.post("/api/spools", json={"filament_id": fid, "count": 2})
    with s.tx() as db:
        rid = db.execute("INSERT INTO rooms(name) VALUES('Værksted')").lastrowid
        lid = db.execute("INSERT INTO locations(name, room_id) VALUES('Hylde 3', ?)", (rid,)).lastrowid
        db.execute("UPDATE spools SET location_id=?", (lid,))
    inv = c.post("/api/pool/invite", json={"name": "Kim"}).json()
    key = c.post("/api/shared/pool/join", json={"code": inv["code"]}).json()["key"]
    out = c.post("/api/shared/pool/sync", json={"hash": "x", "items": []}, headers={"X-Pool-Key": key}).json()["members"][0]   # what Kim sees of the host
    assert out["items"][0]["grams"] > 0 and out["items"][0]["spools"] == 2
    blob = json.dumps(out)
    assert "Værksted" not in blob and "Hylde" not in blob and "locations" not in blob     # default: place not shared
    c.put("/api/pool", json={"locations": True})
    assert "Hylde 3" in json.dumps(c.post("/api/shared/pool/sync", json={"hash": "x"}, headers={"X-Pool-Key": key}).json())


# ---------------- Part-DB's address typed in the app wins over the stack's PARTDB_URL
def test_partdb_url_override(srv):
    s, c = srv
    assert c.get("/api/partdb/url").json()["url"] == "http://partdb.test"
    assert c.put("/api/partdb/url", json={"url": "not an address"}).status_code == 400
    r = c.put("/api/partdb/url", json={"url": "http://10.0.0.5:80/"}).json()
    assert r["url"] == "http://10.0.0.5:80" and s.PARTDB_URL == "http://10.0.0.5:80" and r["stack"] == "http://partdb.test"
    assert c.put("/api/partdb/url", json={"url": ""}).json()["url"] == "http://partdb.test"   # empty = the stack's again


# ---------------- the app's address and the Part-DB token can be set in the app; the token never comes back out
def test_public_url_and_partdb_token(srv):
    s, c = srv
    assert c.put("/api/public-url", json={"url": "spool.example.com"}).status_code == 400
    r = c.put("/api/public-url", json={"url": "https://spool.example.com/"}).json()
    assert r["url"] == "https://spool.example.com" and s.PUBLIC_URL == "https://spool.example.com"
    r = c.put("/api/partdb/url", json={"url": "", "token": "tok-secret-123"}).json()
    assert r["token_from"] == "app" and s.PARTDB_TOKEN == "tok-secret-123"
    for path in ("/api/partdb/url", "/api/export", "/api/version"):
        assert "tok-secret-123" not in c.get(path).text
    assert c.put("/api/partdb/url", json={"url": "", "clear_token": True}).json()["token_from"] == "stack"


# ---------------- OpenPrintTag: a spool's tag image is valid by Prusa's own reader
def test_openprinttag_image(srv):
    s, c = srv
    fid = c.post("/api/filaments", json={"brand": "3DSUPREME", "name": "PETG Solid White", "type": "PETG", "color": "#ffffff",
                                         "nominal_g": 1000, "nozzle_min": 230, "nozzle_max": 255, "gtin": "7426934811520"}).json()["id"]
    sid = c.post("/api/spools", json={"filament_id": fid, "count": 1}).json()["ids"][0]
    r = c.get(f"/api/spools/{sid}/openprinttag").json()
    assert r["bytes"] == 320 and not r["errors"]
    assert r["main"]["brand_name"] == "3DSUPREME" and r["main"]["material_type"] == "PETG" and r["main"]["gtin"] == 7426934811520
    b = c.get(f"/api/spools/{sid}/openprinttag.bin").content
    assert len(b) == 320 and b[0] == 0xE1                         # NFC-V capability container
    assert r["tag_code"] == f"K{sid:03d}" and r["aux"]["general_purpose_range_user"] == "KOCHSPL"   # the K-number in plain text
    import opt_tag
    assert opt_tag.read(b)["main"]["instance_uuid"] == r["main"]["instance_uuid"]
    assert opt_tag.material_type("PA11 CF") == "PA11" and opt_tag.material_type("PC Blend") == "PC" and opt_tag.material_type("Wood") is None


# ---------------- grams per tool from PrusaLink file metadata (per tool first, lists or strings)
def test_grams_from_meta(srv):
    s, c = srv
    assert s._grams_from_meta({"filament used [g]": 42.3, "filament used [g] per tool": [12.5, 0, 29.8]}) == [12.5, 0.0, 29.8]
    assert s._grams_from_meta({"filament used [g]": "12.34, 0, 3.2"}) == [12.3, 0.0, 3.2]
    assert s._grams_from_meta({"filament used [g]": 7.1}) == [7.1]
    assert s._grams_from_meta({"layer_height": 0.2}) is None


# ---------------- a print that is stopped after the app restarted (an update) mid-print is still taken off the spool
def test_deduct_survives_restart_and_pause(srv):
    s, c = srv
    fid = c.post("/api/filaments", json={"brand": "Test", "name": "PETG White", "type": "PETG"}).json()["id"]
    sid = c.post("/api/spools", json={"filament_id": fid, "count": 1, "remaining_g": 1000}).json()["ids"][0]
    with s.tx() as x:
        pid = x.execute("INSERT INTO printers(name,model,tools,link_url) VALUES('P','CORE One',1,'http://p.test')").lastrowid
        x.execute("INSERT INTO mounted(printer_id,tool,spool_id,since) VALUES(?,?,?,?)", (pid, 1, sid, s.now()))
        p = dict(x.execute("SELECT * FROM printers WHERE id=?", (pid,)).fetchone())
    def left():
        j = c.get(f"/api/spools/{sid}").json()
        return (j.get("spool") or j)["remaining_g"]
    left0 = left()
    state = {"st": "PRINTING", "prog": 80}

    def link(pp, path):
        if path == "/api/v1/status":
            jb = {"id": 7, "progress": state["prog"]} if state["st"] != "STOPPED" else {}
            return {"printer": {"state": state["st"]}, "job": jb}
        if path == "/api/v1/job":
            return {"file": {"name": "GROMMET.BGC", "path": "/usb", "display_name": "Grommet.bgcode"}}
        if path.startswith("/api/v1/files/"):
            return {"meta": {"filament used [g]": 10.0}}
        return {}
    s._link_get = link
    s.poll_printer(p)
    s._status.clear()                      # the app restarts during the print
    state.update(st="PAUSED", prog=0)      # pause reports no progress …
    s.poll_printer(p)
    state["st"] = "STOPPED"                # … then the user stops it
    s.poll_printer(p)
    assert round(left0 - left(), 1) == 8.0
    s.poll_printer(p)                      # stays stopped: not taken off twice
    assert round(left0 - left(), 1) == 8.0


# ---------------- the owner's own address in QR codes and share links – the demo address only on the demo
def test_base_url_is_own_address_when_not_demo(srv):
    s, c = srv
    with s.tx() as x:
        s._set_meta(x, "demo_host", "demo.example.com")
    class R:   # a request on the owner's own address
        headers = {"host": "spool.example.com"}; cookies = {}
        class url: hostname = "spool.example.com"
        base_url = "https://spool.example.com/"
    assert s.is_demo(R)[0] is False
    old = s.PUBLIC_URL; s.PUBLIC_URL = "https://spool.example.com"
    try:
        assert s.base_url(R) == "https://spool.example.com"
    finally:
        s.PUBLIC_URL = old


# ---------------- the shared pool: a member only calls OUT to the host, joins once with a short code, and is refused after removal
def test_pool_host_and_member(srv):
    s, c = srv
    assert c.post("/api/shared/pool/join", json={"code": "ABCD-EFGH"}).status_code == 404      # no pool here yet
    assert c.post("/api/pool/invite", json={}).status_code == 400                      # a name is needed
    inv = c.post("/api/pool/invite", json={"name": "Kim", "email": "kim@example.com"}).json()   # inviting makes the app the host by itself
    assert inv["link"].endswith("/api/shared/pool/" + inv["code"]) and len(inv["code"]) == 9
    page = c.get(inv["link"].split("testserver")[1])
    assert page.status_code == 200 and "#/join?i=" in page.text                       # one button that opens the receiver's own app
    assert c.get(inv["link"].split("testserver")[1] + "?info=1").json()["ok"]
    r = c.post("/api/shared/pool/join", json={"code": inv["code"].lower().replace("-", " "), "name": "Kim O."})
    assert r.status_code == 200
    key = r.json()["key"]
    assert c.post("/api/shared/pool/join", json={"code": inv["code"], "name": "Ole"}).status_code == 401     # the code works once
    items = [{"brand": "Bambu", "name": "PLA Red", "type": "PLA", "color": "#c00", "grams": 850, "price": 199}]
    r = c.post("/api/shared/pool/sync", json={"name": "Kim", "items": items}, headers={"X-Pool-Key": key})
    assert r.status_code == 200 and r.json()["members"][0]["host"]
    st = c.get("/api/pool/stock").json()
    assert st["role"] == "host" and st["members"][0]["name"] == "Kim" and "price" not in st["members"][0]["items"][0]   # the host's own name for them
    assert c.post("/api/shared/pool/sync", json={}, headers={"X-Pool-Key": "x" * 40}).status_code == 401
    mid = c.get("/api/pool").json()["members"][0]["id"]
    c.delete(f"/api/pool/member/{mid}")
    assert c.post("/api/shared/pool/sync", json={}, headers={"X-Pool-Key": key}).status_code == 401
    assert c.post("/api/pool/connect", json={"link": "https://example.com/api/shared/pool/ABCD-EFGH"}).status_code == 400   # a host can't also be a member


# ---------------- a member sends its list only when it changed – a call with just the fingerprint keeps the host's copy
def test_pool_sync_unchanged_keeps_list(srv):
    s, c = srv
    inv = c.post("/api/pool/invite", json={"name": "Kim"}).json()
    key = c.post("/api/shared/pool/join", json={"code": inv["code"]}).json()["key"]
    items = [{"brand": "Bambu", "name": "PLA Red", "type": "PLA", "color": "#c00", "grams": 850}]
    r = c.post("/api/shared/pool/sync", json={"hash": "h1", "items": items}, headers={"X-Pool-Key": key}).json()
    assert r["have"] == "h1"
    r = c.post("/api/shared/pool/sync", json={"hash": "h1"}, headers={"X-Pool-Key": key}).json()
    assert r["have"] == "h1" and c.get("/api/pool/stock").json()["members"][0]["items"][0]["grams"] == 850


# ---------------- the sender mail: its password is never sent back to the browser
def test_smtp_password_stays_on_server(srv):
    s, c = srv
    r = c.put("/api/smtp", json={"host": "smtp.example.com", "port": "587", "user": "me@example.com", "pass": "hunter2-secret"}).json()
    assert r["pass_set"] and r["ready"] and "hunter2" not in json.dumps(r)
    assert "hunter2" not in c.get("/api/smtp").text and "hunter2" not in c.get("/api/export").text
    assert c.put("/api/smtp", json={"port": "abc"}).status_code == 400


# ---------------- a sender mail saved wrongly is not used (the invitation falls back to Gmail), and a new invitation replaces the open ones
def test_smtp_broken_not_ready_and_invites_replaced(srv):
    s, c = srv
    with s.tx() as cc:
        s._set_meta(cc, "smtp_host", "me@example.com"); s._set_meta(cc, "smtp_from", "Henrik"); s._set_meta(cc, "smtp_pass", "x")
    assert c.put("/api/smtp", json={"from": "Henrik J. Koch"}).status_code == 200      # a name as From is simply not used
    with s.tx() as cc:
        s._set_meta(cc, "smtp_user", "")
    g = c.get("/api/smtp").json()
    assert not g["ready"] and g["broken"]
    r = c.post("/api/pool/invite", json={"name": "Kim", "email": "kim@example.com"}).json()
    assert r["sent"] is False and not r["smtp"]
    c.post("/api/pool/invite", json={"name": "Kim", "email": "kim@example.com"})
    assert len(c.get("/api/pool").json()["invites"]) == 1
    c.put("/api/smtp", json={"clear_all": True})
    assert not c.get("/api/smtp").json()["broken"]


# ---------------- reports: a member's report lands on the host; only real PNGs are taken
def test_report_to_host(srv):
    s, c = srv
    import base64
    png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 100).decode()
    inv = c.post("/api/pool/invite", json={"name": "Kim"}).json()
    key = c.post("/api/shared/pool/join", json={"code": inv["code"]}).json()["key"]
    assert c.post("/api/shared/pool/report", json={"png": png, "text": "x"}, headers={"X-Pool-Key": "y" * 40}).status_code == 401
    assert c.post("/api/shared/pool/report", json={"png": base64.b64encode(b"GIF89a").decode()}, headers={"X-Pool-Key": key}).status_code == 400
    assert c.post("/api/shared/pool/report", json={"png": png, "text": "tallet er forkert"}, headers={"X-Pool-Key": key}).json()["ok"]
    r = c.post("/api/report", json={"png": "data:image/png;base64," + png, "text": "min egen"}).json()
    assert r["where"] == "here"
    items = c.get("/api/reports").json()["items"]
    assert [x["who"] for x in items] == ["", "Kim"] and c.get(f"/api/reports/{items[1]['id']}.png").status_code == 200


# ---------------- a quick label with your own text
def test_quick_text_label(srv):
    s, c = srv
    r = c.get("/label/text.pdf", params={"t": "RP4 · 10.0.0.212\nKOCH Spool station", "tape": 12})
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert c.get("/label/text.pdf", params={"t": "  ", "tape": 12}).status_code == 400
    assert c.get("/label/preview.png", params={"src": "/label/text.pdf?t=Hej&tape=12"}).headers["content-type"] == "image/png"


# ---------------- which NFC tag a spool has: Prusament made from Oct 2025 has one from the factory
def test_spool_nfc_state(srv):
    s, c = srv
    assert s._prusament_nfc("2025-11-03 10:12") == ("factory", "2025-11-03")
    assert s._prusament_nfc("2025-03-14") == ("none", "2025-03-14")
    assert s._prusament_nfc("03.11.2025")[0] == "factory" and s._prusament_nfc("")[0] == ""
    fid = c.post("/api/filaments", json={"brand": "Prusament", "name": "PETG Prusa Orange", "type": "PETG"}).json()["id"]
    r = c.post("/api/scan/add", json={"filament_id": fid, "ext_id": "prusament:abc123", "made": "2025-12-01"}).json()
    sp = c.get(f"/api/spools/{r['id']}").json()
    assert sp["nfc_state"] == "factory" and sp["nfc_info"] == "2025-12-01"
    assert c.post(f"/api/spools/{r['id']}/nfc", json={"state": "none"}).json()["nfc_state"] == "none"
    assert c.post(f"/api/spools/{r['id']}/nfc", json={"state": "weird"}).status_code == 400
    # a page that sends no date (an older page): the server looks the spool up at Prusa itself
    s._prusament_lookup = lambda pid: {"made": "2026-11-19T04:04:08+01:00"}
    r2 = c.post("/api/scan/add", json={"filament_id": fid, "ext_id": "prusament:17781/7dbb40f983"}).json()
    assert c.get(f"/api/spools/{r2['id']}").json()["nfc_state"] == "factory"
    # and one already saved without a state gets it from the check
    with s.tx() as db:
        db.execute("UPDATE spools SET nfc='', nfc_info='' WHERE id=?", (r2["id"],))
    assert c.post(f"/api/spools/{r2['id']}/nfc/check", json={}).json()["nfc_state"] == "factory"


def test_new_spool_is_full_and_package_by_weight(srv):
    s, c = srv
    pk = [{"d": 1.75, "w": 2000}, {"d": 1.75, "w": 1000}, {"d": 2.85, "w": 1000}]
    assert s._best_package(pk, 1.75, 1047)["w"] == 1000          # a 1047 g spool is the 1 kg package
    assert s._best_package(pk, 1.75, None)["d"] == 1.75
    # a spool that came in heavier than its label weight shows full, not half
    fid = c.post("/api/filaments", json={"brand": "Prusament", "name": "PETG Prusa Orange", "type": "PETG", "nominal_g": 2000}).json()["id"]
    r = c.post("/api/scan/add", json={"filament_id": fid, "remaining_g": 1047, "ext_id": "prusament:1/x", "made": "2025-12-01"}).json()
    sp = c.get(f"/api/spools/{r['id']}").json()
    assert sp["pct"] == 100 and sp["full_g"] == 1047
    fid2 = c.post("/api/filaments", json={"brand": "X", "name": "Y", "type": "PLA", "nominal_g": 1000}).json()["id"]
    r2 = c.post("/api/scan/add", json={"filament_id": fid2, "remaining_g": 400}).json()
    assert c.get(f"/api/spools/{r2['id']}").json()["pct"] == 40   # a part-used spool added by hand


def test_prusa_price(srv, monkeypatch):
    s, c = srv
    fid = c.post("/api/filaments", json={"brand": "Prusament", "name": "PETG Mango Yellow", "type": "PETG"}).json()["id"]
    assert c.post(f"/api/filaments/{fid}/prusa-price", json={}).status_code == 404     # no Prusa link yet
    c.post(f"/api/filaments/{fid}/links", json={"url": "https://www.prusa3d.com/product/prusament-petg-mango-yellow-1kg/", "kind": "product"})
    page = ('<meta property="og:title" content="Prusament PETG Mango Yellow 1kg | Prusa3D"/>'
            '<meta property="product:price:amount" content="28.040000"/><meta property="product:price:currency" content="EUR"/>').encode()
    class R:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, n=-1): return page
    monkeypatch.setattr(s.urllib.request, "urlopen", lambda *a, **k: R())
    r = c.post(f"/api/filaments/{fid}/prusa-price", json={}).json()
    assert r["price"] == 28.04 and r["currency"] == "EUR" and r["title"] == "Prusament PETG Mango Yellow 1kg"


def test_factory_tag_add_code(srv, monkeypatch):
    s, c = srv
    import opt_tag
    from opt_tag import nfc_initialize, Args, Record, default_config_file, SLIX2_BYTES, AUX_BYTES, BLOCK
    fid = c.post("/api/filaments", json={"brand": "Prusament", "name": "PETG Prusa Orange", "type": "PETG", "nominal_g": 2000}).json()["id"]
    sid = c.post("/api/scan/add", json={"filament_id": fid, "remaining_g": 1047, "ext_id": "prusament:1/x", "made": "2026-11-23"}).json()["id"]
    # the app's own tag: sold as 1 kg, this spool held 1047 g
    t = c.get(f"/api/spools/{sid}/openprinttag").json()
    assert t["main"]["nominal_netto_full_weight"] == 1000 and t["main"]["actual_netto_full_weight"] == 1047
    # a factory tag on the station: the K-number goes in the free fields, Prusa's data stays
    img = nfc_initialize(Args(size=SLIX2_BYTES, aux_region=AUX_BYTES, block_size=BLOCK)); img += b"\x00" * (SLIX2_BYTES - len(img))
    rec = Record(default_config_file, memoryview(bytearray(img)))
    rec.regions["main"].update(update_fields={"material_class": "FFF", "brand_name": "Prusament", "material_name": "PETG Prusa Orange", "actual_netto_full_weight": 1047.0})
    tag = {"data": bytes(rec.data).hex()}
    def st(path, body=None, timeout=8):
        if path == "/tag/write":
            tag["data"] = body["data"]
        return {"ok": True, "uid": "E0040", "data": tag["data"]}
    monkeypatch.setattr(s, "_st_call", st)
    r = c.post(f"/api/spools/{sid}/tag/add-code", json={}).json()
    back = opt_tag.read(bytes.fromhex(tag["data"]))
    assert r["tag_code"] == back["code"] == r["code"] and back["main"]["brand_name"] == "Prusament" and back["main"]["actual_netto_full_weight"] == 1047
    assert c.get(f"/api/spools/{sid}").json()["nfc_k"] == 1


def test_connect_login_keeps_tokens_on_server(srv, monkeypatch):
    s, c = srv
    import base64 as b64
    jwt = lambda exp: "x." + b64.urlsafe_b64encode(json.dumps({"exp": exp}).encode()).decode().rstrip("=") + ".y"
    sent = []
    def fake_post(data):
        sent.append(data)
        return 200, {"access_token": jwt(time.time() + 3600), "refresh_token": "secret-refresh", "expires_in": 3600}
    monkeypatch.setattr(s, "_oauth_post", fake_post)
    monkeypatch.setattr(s, "_connect_raw", lambda path, token, timeout=10: (200, {"printers": [{"uuid": "u1", "name": "CoreOne+", "sn": "SN1"}, {"uuid": "u2", "name": "Work MK4", "sn": "W9"}]}))
    pid = c.post("/api/printers", json={"name": "P"}).json()["id"]
    with s.tx() as cx:
        cx.execute("UPDATE printers SET link_info=? WHERE id=?", ('{"summary": {"serial": "SN1"}}', pid))
    url = c.post("/api/connect/login").json()["url"]
    assert "code_challenge=" in url and url.startswith("https://account.prusa3d.com/o/authorize/")
    r = c.post("/api/connect/finish", json={"url": "https://connect.prusa3d.com/login/auth-callback?code=AbC123def"}).json()
    assert r["ok"] and r["printers"] == ["CoreOne+"] and r["others"] == 1 and sent[0]["code"] == "AbC123def" and sent[0]["code_verifier"]
    assert c.get("/api/connect").json()["set"]
    for t in (c.get("/api/connect").text, c.get("/api/export").text, c.get("/api/connect/printers").text):
        assert "secret-refresh" not in t and "x.ey" not in t
    assert c.post("/api/connect/finish", json={"url": "nothing here !"}).status_code == 400
    assert c.put("/api/connect", json={"clear": True}).json()["set"] is False and not c.get("/api/connect").json()["set"]


def test_connect_refresh_when_expired(srv, monkeypatch):
    s, c = srv
    with s.tx() as cx:
        s._set_meta(cx, "connect_oauth", '{"access_token": "old", "refresh_token": "r1", "exp": 1, "rexp": 9999999999}')
    monkeypatch.setattr(s, "_oauth_post", lambda data: (200, {"access_token": "new-token", "expires_in": 3600}) if data["grant_type"] == "refresh_token" else (400, None))
    assert s._connect_token() == "new-token"
    monkeypatch.setattr(s, "_oauth_post", lambda data: (400, {"error": "invalid_grant"}))
    with s.tx() as cx:
        s._set_meta(cx, "connect_oauth", '{"access_token": "old", "refresh_token": "r1", "exp": 1}')
    with pytest.raises(Exception):
        s._connect_token()



def test_connect_signin_with_2fa(srv, monkeypatch):
    s, c = srv
    steps = iter([
        ("https://account.prusa3d.com/login/", '<input name="csrfmiddlewaretoken" value="c1"><input name="next" value="/o/authorize/%3Fx">', None),
        ("https://account.prusa3d.com/login/totp/", '<input name="csrfmiddlewaretoken" value="c2"><input name="otp_token" autocomplete="one-time-code">', None),
        ("https://connect.prusa3d.com/login/auth-callback?code=Zz9", "", "https://connect.prusa3d.com/login/auth-callback?code=Zz9"),
    ])
    posted = []
    def fake_open(opener, url, data=None, referer=None):
        posted.append(data)
        return next(steps)
    monkeypatch.setattr(s, "_signin_open", fake_open)
    monkeypatch.setattr(s, "_oauth_post", lambda d: (200, {"access_token": "a", "refresh_token": "r", "expires_in": 3600}))
    monkeypatch.setattr(s, "_connect_raw", lambda path, token, timeout=10: (200, [{"uuid": "u", "name": "CoreOne+", "sn": "S7"}]))
    pid = c.post("/api/printers", json={"name": "P"}).json()["id"]
    with s.tx() as cx:
        cx.execute("UPDATE printers SET link_info=? WHERE id=?", ('{"summary": {"serial": "S7"}}', pid))
    r = c.post("/api/connect/signin", json={"email": "a@b.dk", "password": "pw-secret"}).json()
    assert r == {"ok": False, "need_otp": True} and posted[1]["password"] == "pw-secret" and posted[1]["next"] == "/o/authorize/?x"
    r = c.post("/api/connect/signin", json={"otp": "123 456"}).json()
    assert r["ok"] and r["printers"] == ["CoreOne+"] and posted[2]["otp_token"] == "123456"
    assert "pw-secret" not in c.get("/api/log?area=printer").text


def test_label_carries_owner_name_in_strip(srv):
    s, c = srv
    fid = c.post("/api/filaments", json={"brand": "Prusament", "name": "PETG Orange", "type": "PETG"}).json()["id"]
    sid = c.post("/api/spools", json={"filament_id": fid, "remaining_g": 900}).json()["ids"][0]
    with s.tx() as cx:
        sp = s.one(cx, "SELECT * FROM spools WHERE id=?", sid); f = s.one(cx, "SELECT * FROM filaments WHERE id=?", fid)
    plain = s._spool_label_plan(sp, f, 24)
    assert plain["owner"] == "" and plain["strip"] == 0          # no name set: no strip
    c.put("/api/me", json={"name": "Henrik J. Koch"})
    assert s._spool_label_plan(sp, f, 24)["owner"] == ""           # the long sharing name is not the label name
    assert c.put("/api/me", json={"label_name": "Henrik"}).json()["label_name"] == "Henrik"
    assert c.get("/api/me").json() == {"name": "Henrik J. Koch", "email": "", "label_name": "Henrik"}
    named = s._spool_label_plan(sp, f, 24)
    assert named["owner"] == "Henrik" and named["strip"] > 0        # on every label, lent or not
    assert named["length_mm"] > plain["length_mm"]
    code = [t for fnt, t, w in named["lines"] if fnt == "CODE"][0]
    assert code[1] == "PETG" and len(code) == 2                     # the material stays after the K-number, the name is not there
    for tape in (12, 18, 24, 36):
        assert c.get(f"/label/spool/{sid}.pdf?tape={tape}").status_code == 200


def test_friends_qr_does_not_open_our_spool(srv):
    s, c = srv
    fid = c.post("/api/filaments", json={"brand": "X", "name": "Y"}).json()["id"]
    sid = c.post("/api/spools", json={"filament_id": fid}).json()["ids"][0]
    r = c.get("/api/lookup", params={"code": f"https://kim.example.dk/#/spool/{sid}"}).json()
    assert r == {"kind": "foreign", "host": "kim.example.dk", "url": f"https://kim.example.dk/#/spool/{sid}"}
    assert c.post("/api/scan/resolve", json={"code": f"https://kim.example.dk/#/spool/{sid}"}).json()["kind"] == "foreign"
    assert c.get("/api/lookup", params={"code": f"http://testserver/#/spool/{sid}"}).json() == {"kind": "spool", "id": sid}
    assert c.get("/api/lookup", params={"code": f"K{sid:03d}"}).json()["kind"] == "spool"


def test_shared_items_carry_k_numbers_only_when_chosen(srv):
    s, c = srv
    fid = c.post("/api/filaments", json={"brand": "Prusament", "name": "PETG Orange", "type": "PETG"}).json()["id"]
    c.post("/api/spools", json={"filament_id": fid, "remaining_g": 900})
    with s.tx() as cx:
        it = s._share_items(cx, True, False, True)[0]
        assert it["ks"][0]["g"] == 900 and it["ks"][0]["k"].startswith("K") and "locations" not in it
        assert "ks" not in s._share_items(cx, True, False, False)[0]
    clean = s._clean_items([{"brand": "B", "name": "N", "grams": 5, "ks": [{"k": "K001", "g": 5}, {"k": "<script>", "g": 1}, {"k": "K2", "g": "x"}]}])
    assert clean[0]["ks"] == [{"k": "K001", "g": 5}, {"k": "K2", "g": None}]


def test_printer_loaded_from_connect_nfc(srv, monkeypatch):
    s, c = srv
    fid = c.post("/api/filaments", json={"brand": "Prusament", "name": "PETG Prusa Orange", "type": "PETG", "gtin": "8594173675094"}).json()["id"]
    a = c.post("/api/spools", json={"filament_id": fid, "remaining_g": 1040}).json()["ids"][0]
    b = c.post("/api/spools", json={"filament_id": fid, "remaining_g": 1046}).json()["ids"][0]
    pid = c.post("/api/printers", json={"name": "CORE One+", "model": "CORE One", "tools": 1}).json()["id"]
    with s.tx() as cx:
        cx.execute("UPDATE printers SET link_info=? WHERE id=?", (s.json.dumps({"summary": {"serial": "SN1"}}), pid))
    mpi = {"uuid": "84ea4ae6-9772-5088-8ec2-c396c8dac705", "is_from_nfc": True, "actual_netto_full_weight": 1046, "dynamic_data": {"consumed_weight": 6.0},
           "package": {"gtin": 8594173675094, "material": {"name": "PETG Prusa Orange", "type": "PETG", "brand": {"name": "Prusament"}, "primary_color": {"color_rgba": "#ef5200"}}}}
    monkeypatch.setattr(s, "connect_get", lambda: {"set": True})
    monkeypatch.setattr(s, "_connect_printers", lambda token=None: ("/app/printers", [{"uuid": "U1", "sn": "SN1"}]))
    monkeypatch.setattr(s, "_connect_slicer", lambda: {"printers": [{"uuid": "U1", "tools": {"0": {"material_package_instance": mpi}, "1": {"material_package_instance": None}}}]})
    t = c.get("/api/printers/loaded").json()["items"][0]["tools"][0]
    assert t["name"] == "PETG Prusa Orange" and t["color"] == "#ef5200" and t["grams"] == 1040 and t["nfc"]
    assert t["confirmed"] is None and [x["id"] for x in t["candidates"]] == [a, b]          # two alike: the user chooses
    r = c.post(f"/api/printers/{pid}/tool", json={"tool": 0, "spool_id": b, "instance": mpi["uuid"]}).json()
    assert r["items"][0]["tools"][0]["confirmed"]["id"] == b
    assert c.get(f"/api/printers/{pid}/mounted").json()[0]["spool"]["id"] == b              # mounted, so a print is taken off it
    c.put(f"/api/printers/{pid}/mounted", json={"tool": 1, "spool_id": None})
    assert c.get("/api/printers/loaded").json()["items"][0]["tools"][0]["confirmed"]["id"] == b   # known by its tag: mounted again by itself
    assert c.get(f"/api/printers/{pid}/mounted").json()[0]["spool"]["id"] == b


def test_printer_loaded_matches_by_name_and_size(srv, monkeypatch):
    s, c = srv
    fid = c.post("/api/filaments", json={"brand": "Prusament", "name": "PETG Prusa Orange", "type": "PETG"}).json()["id"]   # no EAN here
    big = c.post("/api/spools", json={"filament_id": fid, "remaining_g": 2000}).json()["ids"][0]
    one_kg = c.post("/api/spools", json={"filament_id": fid, "remaining_g": 1047}).json()["ids"][0]
    pid = c.post("/api/printers", json={"name": "P", "model": "CORE One", "tools": 1}).json()["id"]
    with s.tx() as cx:
        cx.execute("UPDATE printers SET link_info=? WHERE id=?", (s.json.dumps({"summary": {"serial": "SN9"}}), pid))
    mpi = {"uuid": "aa", "is_from_nfc": True, "actual_netto_full_weight": 1046, "package": {"gtin": 8594173675094,
           "material": {"name": "PETG Prusa Orange", "type": "PETG", "brand": {"name": "Prusament"}}}}
    monkeypatch.setattr(s, "connect_get", lambda: {"set": True})
    monkeypatch.setattr(s, "_connect_printers", lambda token=None: ("/app/printers", [{"uuid": "U9", "sn": "SN9"}]))
    monkeypatch.setattr(s, "_connect_slicer", lambda: {"printers": [{"uuid": "U9", "tools": {"0": {"material_package_instance": mpi}}}]})
    t = c.get("/api/printers/loaded").json()["items"][0]["tools"][0]
    assert [x["id"] for x in t["candidates"]] == [one_kg] and big != one_kg     # the 2 kg spool can't be the 1 kg tag's spool


def test_printer_loaded_ties_tag_to_mounted_spool_that_fits(srv, monkeypatch):
    s, c = srv
    fid = c.post("/api/filaments", json={"brand": "Prusament", "name": "PETG Prusa Orange", "type": "PETG"}).json()["id"]
    other = c.post("/api/filaments", json={"brand": "3DSUPREME", "name": "PETG Sort", "type": "PETG"}).json()["id"]
    k30 = c.post("/api/spools", json={"filament_id": fid, "remaining_g": 1047}).json()["ids"][0]
    k29 = c.post("/api/spools", json={"filament_id": other, "remaining_g": 1000}).json()["ids"][0]
    pid = c.post("/api/printers", json={"name": "P", "model": "CORE One", "tools": 1}).json()["id"]
    with s.tx() as cx:
        cx.execute("UPDATE printers SET link_info=? WHERE id=?", (s.json.dumps({"summary": {"serial": "SN7"}}), pid))
    mpi = {"uuid": "bb", "is_from_nfc": True, "actual_netto_full_weight": 1046,
           "package": {"material": {"name": "PETG Prusa Orange", "type": "PETG", "brand": {"name": "Prusament"}}}}
    monkeypatch.setattr(s, "connect_get", lambda: {"set": True})
    monkeypatch.setattr(s, "_connect_printers", lambda token=None: ("/app/printers", [{"uuid": "U7", "sn": "SN7"}]))
    monkeypatch.setattr(s, "_connect_slicer", lambda: {"printers": [{"uuid": "U7", "tools": {"0": {"material_package_instance": mpi}}}]})
    c.put(f"/api/printers/{pid}/mounted", json={"tool": 1, "spool_id": k29})       # the wrong spool, by hand
    t = c.get("/api/printers/loaded").json()["items"][0]["tools"][0]
    assert t["confirmed"] is None and t["mounted_id"] == k29 and [x["id"] for x in t["candidates"]] == [k30]   # → "doesn't fit"
    c.put(f"/api/printers/{pid}/mounted", json={"tool": 1, "spool_id": k30})       # the right one, by hand
    t = c.get("/api/printers/loaded").json()["items"][0]["tools"][0]
    assert t["confirmed"]["id"] == k30                                             # tied to the tag by itself
    with s.tx() as cx:
        assert s.one(cx, "SELECT connect_instance FROM spools WHERE id=?", k30)["connect_instance"] == "bb"


def test_static_files_cache_rules(srv):
    s, c = srv
    r = c.get("/static/logo.svg")
    assert r.headers["cache-control"] == "no-cache" and r.headers["cdn-cache-control"] == "no-store"   # unversioned: never an old copy
    assert "immutable" in c.get("/static/logo.svg?v=abc123").headers["cache-control"]                  # versioned: safe to keep


def test_pool_member_email_and_rename(srv):
    s, c = srv
    with s.tx() as cx:
        s._set_meta(cx, "pool_host", "1")
        cx.execute("INSERT INTO pool_invites(code,name,email,created,used) VALUES('ABC','Kim','kim@example.dk',?,?)", (s.now(), s.now()))
        cx.execute("INSERT INTO pool_members(name,key,created) VALUES('Kim','k',?)", (s.now(),))   # joined before e-mails were kept
    m = c.get("/api/pool").json()["members"][0]
    assert m["email"] == "kim@example.dk"                                   # taken from the invitation he used
    assert c.put(f"/api/pool/member/{m['id']}", json={"name": "Kim Ørsted", "email": "kim@example.dk"}).json()["ok"]
    assert c.get("/api/pool").json()["members"][0]["name"] == "Kim Ørsted"
    assert c.put(f"/api/pool/member/{m['id']}", json={"name": "", "email": ""}).status_code == 400
    assert c.put(f"/api/pool/member/{m['id']}", json={"name": "Kim", "email": "nope"}).status_code == 400


def test_filament_history(srv):
    s, c = srv
    fid = c.post("/api/filaments", json={"brand": "Prusament", "name": "PETG Orange", "type": "PETG", "nozzle_min": 240}).json()["id"]
    with s.tx() as cx:                                              # pretend the creation was a while ago
        cx.execute("UPDATE fil_events SET ts=ts-600 WHERE filament_id=?", (fid,))
    f = c.get(f"/api/filaments/{fid}").json()
    c.put(f"/api/filaments/{fid}", json={**{k: f[k] for k in ("brand", "name", "type")}, "nozzle_min": 230, "_src": "ai"})
    lid = c.post(f"/api/filaments/{fid}/links", json={"url": "https://www.prusa3d.com/product/x/", "price": 28.04, "currency": "EUR", "_src": "ai"}).json()["id"]
    h = c.get(f"/api/filaments/{fid}").json()["history"]
    assert [e["kind"] for e in h] == ["ai", "create"]               # the form and its link saved together: one line
    ks = {x["k"]: x for x in h[0]["changes"]}
    assert ks["nozzle_min"]["old"] == "240" and ks["nozzle_min"]["new"] == "230" and ks["price"]["new"] == "28.04 EUR" and "link" in ks
    with s.tx() as cx:
        cx.execute("UPDATE fil_events SET ts=ts-600 WHERE filament_id=?", (fid,))
    c.put(f"/api/links/{lid}", json={"price": 24.99})               # a price changed by hand: its own line, old → new
    h = c.get(f"/api/filaments/{fid}").json()["history"]
    assert h[0]["kind"] == "edit" and h[0]["changes"] == [{"k": "price", "old": "28.04 EUR", "new": "24.99 EUR"}]
    c.put(f"/api/filaments/{fid}", json={**{k: f[k] for k in ("brand", "name", "type")}, "nozzle_min": 230})
    assert len(c.get(f"/api/filaments/{fid}").json()["history"]) == 3   # nothing changed: nothing written
    rec = c.get("/api/overview").json()["recent"]
    assert rec[0]["fil"] and rec[0]["filament_id"] == fid and not any(r.get("kind") == "create" and r.get("fil") for r in rec)


def test_ai_asks_for_a_shop_when_only_the_maker_page_was_found(srv, monkeypatch):
    s, cl = srv
    monkeypatch.setattr(s, "_ai_model_list", lambda: [{"id": "openai/y-mini", "name": "Y mini", "created": 1, "cost": 0.002, "ctx": 100000}])
    cl.put("/api/ai", json={"key": "sk-or-v1-abcdefghijklmnopqrstuvwxyz"})
    asked = []

    def fake_call(key, model, messages, web):
        asked.append(messages[-1]["content"])
        if len(asked) == 1:        # the maker's own page: data, but no price
            return {"brand": "FiberThree", "name": "F3 PA-GF30 Pro", "type": "PA6", "maker_url": "https://www.fiberthree.de/de/material/f3-pa-gf30-pro",
                    "product_url": "https://www.fiberthree.de/de/material/f3-pa-gf30-pro", "sources": ["https://www.fiberthree.de/de/material/f3-pa-gf30-pro"]}, {"cost": 0.03}
        return {"price": 39.99, "currency": "EUR", "product_url": "https://www.prusa3d.com/product/fiberthree-f3-pa-gf30-pro-500g/", "nominal_g": 500,
                "field_sources": [{"field": "price", "url": "https://www.prusa3d.com/product/fiberthree-f3-pa-gf30-pro-500g/"}]}, {"cost": 0.02}
    monkeypatch.setattr(s, "_ai_call", fake_call)
    out = cl.post("/api/ai/filament", json={"q": "FiberThree F3 PA-GF30 Pro"}).json()
    assert len(asked) == 2 and "buy price" in asked[1]
    f = out["fields"]
    assert f["price"] == 39.99 and "prusa3d.com" in f["product_url"] and f["nominal_g"] == 500 and "fiberthree.de" in f["maker_url"]
    assert abs(out["cost"] - 0.05) < 1e-9 and any("prusa3d.com" in u for u in out["sources"])


def test_same_link_is_not_added_twice(srv):
    s, c = srv
    fid = c.post("/api/filaments", json={"brand": "FiberThree", "name": "F3 PA-GF30 Pro", "type": "PA6"}).json()["id"]
    u = "https://www.fiberthree.de/de/material/f3-pa-gf30-pro"
    a = c.post(f"/api/filaments/{fid}/links", json={"url": u, "kind": "product"}).json()
    b = c.post(f"/api/filaments/{fid}/links", json={"url": u + "/", "kind": "product"}).json()
    assert a["id"] == b["id"] and b.get("existing")
    c.post(f"/api/filaments/{fid}/links", json={"url": u, "price": 41, "currency": "EUR"})
    ls = c.get(f"/api/filaments/{fid}").json()["links"]
    assert len(ls) == 1 and ls[0]["price"] == 41


def test_ai_lists_every_shop_offer(srv, monkeypatch):
    s, cl = srv
    monkeypatch.setattr(s, "_ai_model_list", lambda: [{"id": "openai/y-mini", "name": "Y mini", "created": 1, "cost": 0.002, "ctx": 100000}])
    cl.put("/api/ai", json={"key": "sk-or-v1-abcdefghijklmnopqrstuvwxyz"})
    seen = []
    monkeypatch.setattr(s, "_ai_call", lambda k, m, msgs, w: (seen.append(msgs[-1]["content"]) or {
        "brand": "FiberThree", "price": 120, "currency": "GBP", "product_url": "https://3dgbire.com/products/fiberthree-f3-pa-gf", "nominal_g": 1000,
        "maker_url": "https://www.fiberthree.de/de/material/f3-pa-gf30-pro",
        "offers": [{"url": "https://3dgbire.com/products/fiberthree-f3-pa-gf?variant=1", "shop": "3DGBIRE", "price": 120, "currency": "GBP", "net_g": 1000},
                   {"url": "https://www.prusa3d.com/product/fiberthree-f3-pa-gf30-pro-30-glass-fiber-filament-500g/", "shop": "Prusa Research", "price": 34.99, "currency": "eur", "net_g": 500},
                   {"url": "https://www.fiberthree.de/de/material/f3-pa-gf30-pro", "shop": "FiberThree", "price": None, "currency": None, "net_g": None},
                   {"url": "ftp://nope", "shop": "x", "price": 1, "currency": "EUR", "net_g": 1}]}, {}))
    out = cl.post("/api/ai/filament", json={"q": "FiberThree F3 PA-GF30 Pro", "country": "DK"}).json()
    assert "DK" in seen[0]
    o = out["offers"]
    assert [x["shop"] for x in o] == ["3dgbire.com", "Prusa Research"]           # same page once, the maker page without price and bad urls left out
    assert o[1]["price"] == 34.99 and o[1]["currency"] == "EUR" and o[1]["net_g"] == 500


def test_favourite_shops_are_always_searched_and_listed_first(srv, monkeypatch):
    s, cl = srv
    monkeypatch.setattr(s, "_ai_model_list", lambda: [{"id": "openai/y-mini", "name": "Y mini", "created": 1, "cost": 0.002, "ctx": 100000}])
    cl.put("/api/ai", json={"key": "sk-or-v1-abcdefghijklmnopqrstuvwxyz"})
    assert cl.put("/api/ai", json={"fav_shops": ["nope"]}).status_code == 400
    r = cl.put("/api/ai", json={"fav_shops": ["https://www.prusa3d.com/da/", "3deksperten.dk", "prusa3d.com"]}).json()
    assert r["fav_shops"] == ["prusa3d.com", "3deksperten.dk"]
    calls = []

    def fake(key, model, msgs, web):
        calls.append(web)
        if isinstance(web, list):            # only the favourites' pages
            return {"offers": [{"url": "https://www.prusa3d.com/product/fiberthree-f3-pa-gf30-pro-500g/", "shop": "Prusa Research", "price": 34.99, "currency": "EUR", "net_g": 500},
                               {"url": "https://elsewhere.test/x", "shop": "Elsewhere", "price": 1, "currency": "EUR", "net_g": 500}], "nominal_g": 500}, {"cost": 0.01}
        return {"brand": "FiberThree", "maker_url": "https://www.fiberthree.de/p", "offers": [
            {"url": "https://3dmensionals.de/p", "shop": "3Dmensionals", "price": 109.4, "currency": "EUR", "net_g": 500}]}, {"cost": 0.03}
    monkeypatch.setattr(s, "_ai_call", fake)
    out = cl.post("/api/ai/filament", json={"q": "", "current": {"brand": "FiberThree", "name": "F3 PA-GF30 Pro"}} | {"q": "FiberThree F3 PA-GF30 Pro"}).json()
    assert ["prusa3d.com", "3deksperten.dk"] in calls
    o = out["offers"]
    assert o[0]["shop"] == "Prusa Research" and o[0]["fav"] and o[0]["price"] == 34.99
    assert any(x["shop"] == "3deksperten.dk" and x.get("none") for x in o)          # searched, not found there – still shown
    assert not any("elsewhere" in x["url"] for x in o) and out["fields"]["nominal_g"] == 500
    assert abs(out["cost"] - 0.04) < 1e-9


def test_amount_corrected_before_use_sets_what_the_spool_held(srv):
    s, c = srv
    fid = c.post("/api/filaments", json={"brand": "FiberThree", "name": "F3 PA-GF30 Pro", "type": "PA6"}).json()["id"]
    sid = c.post("/api/spools", json={"filament_id": fid, "remaining_g": 1000}).json()["ids"][0]    # an import guessed 1 kg
    c.put(f"/api/spools/{sid}", json={"remaining_g": 500})                                          # it is a 500 g spool
    sp = c.get(f"/api/spools/{sid}").json()
    assert sp["remaining_g"] == 500 and sp["full_g"] == 500 and sp["pct"] == 100
    c.post(f"/api/spools/{sid}/use", json={"grams": 100})
    c.put(f"/api/spools/{sid}", json={"remaining_g": 350})                                          # after use: a correction is just less left
    sp = c.get(f"/api/spools/{sid}").json()
    assert sp["full_g"] == 500 and sp["pct"] == 70


def test_shops_the_app_reads_are_favourites_and_give_offers_without_ai(srv, monkeypatch):
    s, cl = srv
    monkeypatch.setattr(s, "_ai_model_list", lambda: [{"id": "openai/y-mini", "name": "Y mini", "created": 1, "cost": 0.002, "ctx": 100000}])
    cl.put("/api/ai", json={"key": "sk-or-v1-abcdefghijklmnopqrstuvwxyz"})
    with s.tx() as cx:
        s._set_meta(cx, "shops", "https://www.prusa3d.com")
    monkeypatch.setattr(s, "_shops_load", lambda: {"materials": {"x": {"brand": "FiberThree", "name": "F3 PA-GF30 Pro 500g", "type": "PA6", "source": "www.prusa3d.com",
                                                                         "packages": [{"url": "https://www.prusa3d.com/product/f3-pa-gf30/", "price": 34.99, "currency": "EUR", "w": 500}]}}, "sources": {}})
    webs = []
    monkeypatch.setattr(s, "_ai_call", lambda k, m, msgs, w: (webs.append(w) or {"brand": "FiberThree", "name": "F3 PA-GF30 Pro"}, {}))
    out = cl.post("/api/ai/filament", json={"q": "FiberThree F3 PA-GF30 Pro", "current": {"brand": "FiberThree", "name": "F3 PA-GF30 Pro"}}).json()
    assert ["prusa3d.com"] in webs                                                   # the read shop is searched like a favourite
    assert out["offers"][0]["url"] == "https://www.prusa3d.com/product/f3-pa-gf30/" and out["offers"][0]["fav"] and out["offers"][0]["price"] == 34.99
    assert cl.get("/api/ai").json()["read_shops"] == ["prusa3d.com"]


def test_spool_size_set_in_edit_spool(srv):
    s, c = srv
    fid = c.post("/api/filaments", json={"brand": "FiberThree", "name": "F3 PA-GF30 Pro", "type": "PA6", "nominal_g": 1000}).json()["id"]
    sid = c.post("/api/spools", json={"filament_id": fid}).json()["ids"][0]
    c.put(f"/api/spools/{sid}", json={"full_g": 500})                          # new spool, wrong size: fixed in one field
    sp = c.get(f"/api/spools/{sid}").json()
    assert sp["full_g"] == 500 and sp["remaining_g"] == 500 and sp["pct"] == 100
    c.post(f"/api/spools/{sid}/use", json={"grams": 200})
    c.put(f"/api/spools/{sid}", json={"full_g": 750})                          # used already: only the size changes, not what is left
    sp = c.get(f"/api/spools/{sid}").json()
    assert sp["full_g"] == 750 and sp["remaining_g"] == 300 and sp["pct"] == 40


def test_prints_are_found_in_the_search(srv):
    s, c = srv
    fid = c.post("/api/filaments", json={"brand": "Prusament", "name": "PETG Galaxy Black", "type": "PETG"}).json()["id"]
    sid = c.post("/api/spools", json={"filament_id": fid, "count": 1}).json()["ids"][0]
    with s.tx() as cx:
        for f, n in (("Grommet_0.4n_PETG.bgcode", "Passede i hullet"), ("Bracket.bgcode", "")):
            cx.execute("INSERT INTO print_runs(ts,file,state,spools,note) VALUES(?,?,?,?,?)",
                       (1e9, f, "finished", json.dumps([{"tool": 1, "spool_id": sid, "filament_id": fid, "brand": "Prusament", "name": "PETG Galaxy Black", "type": "PETG"}]), n))
    r = c.get("/api/search", params={"q": "grommet"}).json()["runs"]
    assert r["total"] == 1 and r["items"][0]["file"].startswith("Grommet") and r["items"][0]["spools"][0]["code"].startswith("K")
    assert c.get("/api/search", params={"q": "galaxy"}).json()["runs"]["total"] == 2       # by filament
    assert c.get("/api/search", params={"q": "hullet"}).json()["runs"]["total"] == 1       # by note
