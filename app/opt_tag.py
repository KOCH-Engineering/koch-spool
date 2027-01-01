"""OpenPrintTag: the bytes to write on a blank ICODE SLIX2 tag for one spool, and reading a tag back.

Uses Prusa Research's own reference implementation (openprinttag/, MIT licence), so the printer reads exactly
what it expects. A tag image is the whole user memory of the chip: capability container + NDEF message with
the OpenPrintTag record (meta, main and auxiliary regions).
"""
import io
import os
import re
import sys
import uuid

_UT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "openprinttag", "utils")
if _UT not in sys.path:
    sys.path.insert(0, _UT)

from nfc_initialize import Args, nfc_initialize  # noqa: E402
from record import Record  # noqa: E402
from common import default_config_file  # noqa: E402
import opt_check as _opt_check  # noqa: E402

SLIX2_BYTES = 320          # ICODE SLIX2: 80 blocks of 4 bytes – Prusa's blank OpenPrintTag tags
AUX_BYTES = 32             # room for what changes while printing (consumed weight), as Prusa recommends
BLOCK = 4

_TYPES = None


def _types():
    """Material type abbreviations the standard knows (PLA, PETG, PA11 …)."""
    global _TYPES
    if _TYPES is None:
        import yaml
        with open(os.path.join(_UT, "..", "data", "material_type_enum.yaml"), encoding="utf-8") as fh:
            _TYPES = {str(x.get("abbreviation", "")).upper() for x in yaml.safe_load(fh) if x.get("abbreviation")}
    return _TYPES


def material_type(t):
    """'PETG' → PETG, 'PA11 CF' → PA11, 'PC Blend' → PC; None when the standard has no such type."""
    s = str(t or "").upper().replace("+", " ").replace("-", " ")
    for w in [s.replace(" ", "")] + s.split():
        if w in _types():
            return w
    return None


def instance_uuid(salt, spool_id):
    """One stable UUID per spool in this installation – the tag and the app recognise each other by it."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"koch-spool:{salt}:{spool_id}"))


def _num(v, cast=float):
    try:
        if v in (None, ""):
            return None
        x = cast(float(v))
        return x if x >= 0 else None
    except (TypeError, ValueError):
        return None


def main_fields(f, s, salt):
    """The static data of a spool (main region)."""
    d = {"material_class": "FFF", "instance_uuid": instance_uuid(salt, s["id"])}
    if f.get("brand"):
        d["brand_name"] = str(f["brand"])[:40]
    if f.get("name"):
        d["material_name"] = str(f["name"])[:40]
    mt = material_type(f.get("type"))
    if mt:
        d["material_type"] = mt
    c = str(f.get("color") or "")
    if re.match(r"^#[0-9a-fA-F]{6}$", c):
        d["primary_color"] = c.lower()
    g = re.sub(r"\D", "", str(f.get("gtin") or ""))
    if 8 <= len(g) <= 14:
        d["gtin"] = int(g)
    for key, src, cast in (("nominal_netto_full_weight", "nominal_g", float), ("filament_diameter", "diameter", float),
                           ("density", "density", float), ("min_print_temperature", "nozzle_min", int),
                           ("max_print_temperature", "nozzle_max", int), ("min_bed_temperature", "bed_min", int),
                           ("max_bed_temperature", "bed_max", int), ("chamber_temperature", "chamber", int),
                           ("min_chamber_temperature", "chamber_min", int), ("max_chamber_temperature", "chamber_max", int),
                           ("preheat_temperature", "preheat", int), ("drying_temperature", "dry_temp", int),
                           ("drying_time", "dry_time", int), ("hardness_shore_a", "shore_a", int), ("hardness_shore_d", "shore_d", int)):
        v = _num(f.get(src), cast)
        if v:
            d[key] = v
    a = _num(s.get("full_g"), float)
    if a and a != d.get("nominal_netto_full_weight"):
        d["actual_netto_full_weight"] = a      # what this spool really held when full (Prusa weighs each one)
    e = _num(s.get("empty_g"), float) or _num(f.get("empty_g"), float)
    if e:
        d["empty_container_weight"] = e
    return d


GP_USER = "KOCHSPL"        # our name in the standard's free "general purpose" key range (aux region, keys 65400–65534)
GP_KEY_CODE = 65400         # … where the K-number stands in plain text, e.g. "K029"


def aux_fields(f, s):
    """What changes while printing (aux region): how much of the spool has been used – plus whose free fields follow."""
    nom, left = _num(s.get("full_g")) or _num(f.get("nominal_g")), _num(s.get("remaining_g"))
    d = {"general_purpose_range_user": GP_USER}
    if nom and left is not None:
        d["consumed_weight"] = round(max(0.0, nom - left), 1)
    return d


def _gp_code(code):
    import cbor2
    return {cbor2.dumps(GP_KEY_CODE).hex(): cbor2.dumps(str(code)[:12]).hex()}


def build(f, s, salt, size=SLIX2_BYTES, code=None):
    """The full tag image (bytes) for spool s of filament f."""
    img = nfc_initialize(Args(size=size, aux_region=AUX_BYTES, block_size=BLOCK))
    img = img + b"\x00" * (size - len(img))             # pad to whole blocks
    rec = Record(default_config_file, memoryview(bytearray(img)))
    rec.regions["main"].update(update_fields=main_fields(f, s, salt))
    if "aux" in rec.regions:
        rec.regions["aux"].update(update_fields=aux_fields(f, s), update_unknown_fields=_gp_code(code) if code else {})
    return bytes(rec.data)


def add_code(data, code):
    """Put our K-number in the free fields (aux region) of an existing tag – e.g. a factory Prusament tag – and leave
    everything else on it as it is. Raises ValueError with a reason the user can act on."""
    rec = Record(default_config_file, memoryview(bytearray(data)))
    if "aux" not in rec.regions:
        raise ValueError("NFC-tagget har intet frit område (aux) – K-nummeret kan ikke skrives på det")
    user = rec.regions["aux"].read().get("general_purpose_range_user")
    if user and user != GP_USER:
        raise ValueError(f"De frie felter på NFC-tagget bruges allerede af {user}")
    rec.regions["aux"].update(update_fields={"general_purpose_range_user": GP_USER}, update_unknown_fields=_gp_code(code))
    return bytes(rec.data)


def read(data, uid=None):
    """Parse a tag image: {'main': {...}, 'aux': {...}, 'errors': [...], 'warnings': [...]} – never raises."""
    out = {"main": {}, "aux": {}, "code": None, "errors": [], "warnings": []}
    try:
        rec = Record(default_config_file, memoryview(bytearray(data)))
        import cbor2
        for name, reg in rec.regions.items():
            if name in ("main", "aux"):
                unk = {}
                out[name] = {k: (str(v) if isinstance(v, (bytes, uuid.UUID)) else v) for k, v in reg.read(out_unknown_fields=unk).items()}
                if name == "aux" and out[name].get("general_purpose_range_user") == GP_USER:
                    for k, v in unk.items():
                        if cbor2.loads(bytes.fromhex(k)) == GP_KEY_CODE:
                            out["code"] = cbor2.loads(bytes.fromhex(v))      # the K-number we wrote
        v = rec.validate() or {}
        out["errors"] += list(v.get("errors", []))
        out["warnings"] += [w for w in v.get("warnings", []) if not (w == "Region 'aux' contains unknown fields" and out["code"])]
        try:
            chk = _opt_check.opt_check(rec, uid) or {}
            out["errors"] += list(chk.get("errors", []))
        except Exception as e:  # noqa: BLE001 – the semantic check is extra; a failure there is a warning
            out["warnings"].append(f"opt_check: {e}")
    except Exception as e:  # noqa: BLE001
        out["errors"].append(f"Ikke et OpenPrintTag-tag: {e}")
    return out
