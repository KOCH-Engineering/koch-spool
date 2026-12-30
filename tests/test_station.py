"""The station program (station/koch_station.py) without real hardware: a fake DYMO report and a fake ISO 15693 tag."""
import os, sys, types, json, threading, urllib.request, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "station"))
import koch_station as ks


def test_dymo_reports():
    assert ks.parse_dymo(bytes([3, 4, 2, 0, 0xD2, 0x04]))[:2] == (1234.0, True)      # 1234 g, stable
    assert ks.parse_dymo(bytes([3, 2, 2, 0, 0, 0]))[:2] == (0.0, True)                # zero
    assert ks.parse_dymo(bytes([3, 4, 2, 0xFF, 206, 0]))[:2] == (206.0, True)         # DYMO M5 in grams: exponent -1 is ignored
    assert ks.parse_dymo(bytes([3, 3, 2, 0, 10, 0]))[:2] == (10.0, False)              # still moving
    g, _, _ = ks.parse_dymo(bytes([3, 4, 11, 0xFF, 100, 0]))                            # 10.0 oz
    assert abs(g - 283.5) < 0.1
    assert ks.parse_dymo(bytes([3, 6, 2, 0, 0, 0]))[2] == "over capacity"
    assert ks.parse_dymo(bytes([4, 4, 2, 0xFF, 0x34, 0x12]))[2] == "skip"              # not a weight report
    ks._LAST_UNIT.clear()
    assert ks.parse_dymo_full(bytes([3, 2, 11, 0xFF, 0, 0]))["unit"] == "g"             # just switched on, nothing weighed: grams
    r = ks.parse_dymo_full(bytes([3, 4, 12, 0xFF, 5, 0]))                                # 0.5 lb on the display
    assert (r["unit"], r["value"], r["grams"]) == ("lb", 0.5, 226.8)
    r = ks.parse_dymo_full(bytes([3, 4, 11, 0xFF, 72, 0]))                               # 7.2 oz
    assert (r["unit"], r["value"]) == ("oz", 7.2)
    ks.parse_dymo_full(bytes([3, 4, 2, 0xFF, 204, 0]))                                  # weighed in grams …
    assert ks.parse_dymo_full(bytes([3, 2, 11, 0xFF, 0, 0]))["unit"] == "g"             # … zero reported as oz keeps grams


class FakeTag:
    def __init__(self, blocks=80):
        self.mem = bytearray(blocks * 4)
        self.blocks = blocks

    def transmit(self, apdu):
        if apdu[:2] == [0xFF, 0xCA]:
            return list(bytes.fromhex("E004010812345678")), 0x90, 0x00
        b = apdu[2]
        if b >= self.blocks:
            return [], 0x6A, 0x82
        if apdu[1] == 0xB0:
            return list(self.mem[b * 4:b * 4 + 4]), 0x90, 0x00
        if apdu[1] == 0xD6:
            self.mem[b * 4:b * 4 + 4] = bytes(apdu[5:9])
            return [], 0x90, 0x00
        return [], 0x6D, 0x00

    def disconnect(self):
        pass


def test_tag_write_and_read_back():
    tag = FakeTag()
    ks.READER._conn = lambda: (tag, "ACS ACR1552U 00 00")
    img = bytes(range(256)) + bytes(64)
    r = ks.READER.write(img)
    assert r["ok"] and r["bytes"] == 320 and bytes(tag.mem) == img
    back = ks.READER.read()
    assert back["uid"] == "E004010812345678" and bytes.fromhex(back["data"]) == img


def test_http_needs_the_key():
    d = tempfile.mkdtemp()
    kf = os.path.join(d, "key")
    open(kf, "w").write("sekret-123")
    ks.KEY_FILE = kf
    srv = ks.ThreadingHTTPServer(("127.0.0.1", 0), ks.H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    assert json.loads(op.open(base + "/health").read())["ok"]
    try:
        op.open(base + "/scale")
        assert False, "no key must be refused"
    except urllib.error.HTTPError as e:
        assert e.code == 401
    tag = FakeTag()
    ks.READER._conn = lambda: (tag, "ACS ACR1552U")
    req = urllib.request.Request(base + "/tag/write", data=json.dumps({"data": "e1402801" * 80}).encode(), method="POST",
                                 headers={"X-Station-Key": "sekret-123", "Content-Type": "application/json"})
    assert json.loads(op.open(req).read())["ok"] and tag.mem[:4] == bytes.fromhex("e1402801")
    srv.shutdown()
