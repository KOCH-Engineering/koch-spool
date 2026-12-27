#!/usr/bin/env python3
"""Turn the OpenPrintTag material database (YAML) into one compact catalog.json.gz.

Usage: build_catalog.py <openprinttag-database/data> <out.json.gz>

Only FFF materials (filament) are kept. Per material: brand, name, type, colour, print
properties, tags, photo URLs, and its packages (net weight, GTIN, shop URL, spool empty weight).
"""
import gzip, json, os, sys, time
import yaml

try:
    Loader = yaml.CSafeLoader
except AttributeError:  # pragma: no cover
    Loader = yaml.SafeLoader


def load_dir(path):
    out = []
    for root, _, files in os.walk(path):
        for f in files:
            if f.endswith((".yaml", ".yml")):
                try:
                    with open(os.path.join(root, f), encoding="utf-8") as fh:
                        d = yaml.load(fh, Loader=Loader)
                    if isinstance(d, dict):
                        out.append(d)
                except Exception as e:  # noqa: BLE001
                    print("skip", f, e, file=sys.stderr)
    return out


def slug_of(x):
    return x.get("slug") if isinstance(x, dict) else x


PROPS = ["density", "hardness_shore_a", "hardness_shore_d", "min_print_temperature", "max_print_temperature",
         "preheat_temperature", "min_bed_temperature", "max_bed_temperature", "chamber_temperature",
         "min_chamber_temperature", "max_chamber_temperature", "drying_temperature", "drying_time"]


def main(src, dst):
    t0 = time.time()
    brands = {b["slug"]: b.get("name", b["slug"]) for b in load_dir(os.path.join(src, "brands")) if b.get("slug")}
    cont = {}
    for c in load_dir(os.path.join(src, "material-containers")):
        if c.get("slug"):
            cont[c["slug"]] = {"name": c.get("name", ""), "empty": c.get("empty_weight"),
                               "od": c.get("outer_diameter"), "w": c.get("width")}
    pk = {}
    for p in load_dir(os.path.join(src, "material-packages")):
        if p.get("class", "FFF") != "FFF":
            continue
        m = slug_of(p.get("material"))
        if not m:
            continue
        c = cont.get(slug_of(p.get("container")) or "", {})
        pk.setdefault(m, []).append({k: v for k, v in {
            "w": p.get("nominal_netto_full_weight"), "gtin": str(p["gtin"]) if p.get("gtin") else None,
            "url": p.get("url"), "d": p.get("filament_diameter"), "len": p.get("nominal_full_length"),
            "empty": c.get("empty"), "spool": c.get("name")}.items() if v not in (None, "")})
    mats = []
    for m in load_dir(os.path.join(src, "materials")):
        if m.get("class", "FFF") != "FFF" or not m.get("slug"):
            continue
        b = slug_of(m.get("brand")) or ""
        col = (m.get("primary_color") or {}).get("color_rgba") or ""
        props = {k: v for k, v in (m.get("properties") or {}).items() if k in PROPS and v is not None}
        photos = [p.get("url") for p in (m.get("photos") or []) if isinstance(p, dict) and p.get("url")][:4]
        rec = {"uuid": m.get("uuid"), "slug": m["slug"], "brand": brands.get(b, b), "name": m.get("name", ""),
               "type": m.get("type") or m.get("abbreviation") or "", "color": col[:7] if col else "",
               "tags": [t for t in (m.get("tags") or []) if isinstance(t, str)], "props": props,
               "photos": photos, "packages": pk.get(m["slug"], [])}
        sec = [s.get("color_rgba", "")[:7] for s in (m.get("secondary_colors") or []) if isinstance(s, dict)]
        if sec:
            rec["colors2"] = sec
        mats.append(rec)
    mats.sort(key=lambda r: (r["brand"].lower(), r["name"].lower()))
    data = {"built": time.strftime("%Y-%m-%d %H:%M"), "count": len(mats), "materials": mats}
    with gzip.open(dst, "wt", encoding="utf-8") as fh:
        json.dump(data, fh, separators=(",", ":"), ensure_ascii=False)
    print(f"{len(mats)} materials, {sum(len(v) for v in pk.values())} packages, {time.time()-t0:.1f}s -> {dst}",
          f"({os.path.getsize(dst)//1024} KB)")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
