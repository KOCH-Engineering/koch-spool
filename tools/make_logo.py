#!/usr/bin/env python3
"""Draw the KOCH Spool logo as pure SVG paths (no fonts needed in the browser).

KOCH in Archivo Black where the O is a filament spool, and SPOOL spread across an orange bar below.
Usage: make_logo.py <out-dir>
"""
import math, os, sys
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen

DARK, ORANGE, ORANGE2, WHITE = "#1f2933", "#e8590c", "#a8430a", "#ffffff"
ARCHIVO = "/usr/share/fonts/truetype/google-fonts/ofl/archivoblack/ArchivoBlack-Regular.ttf"
INTER = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
MAIN = os.environ.get("LOGO_FONT", ARCHIVO)
SPOOL_GAP = float(os.environ.get("LOGO_SPOOL_GAP", "9"))
SUB = os.environ.get("LOGO_SUBFONT", INTER)


class Font:
    def __init__(self, path):
        self.f = TTFont(path)
        self.gs = self.f.getGlyphSet()
        self.cmap = self.f.getBestCmap()
        self.upm = self.f["head"].unitsPerEm

    def glyph(self, ch):
        return self.gs[self.cmap[ord(ch)]]

    def path(self, ch, x, y, size):
        """SVG path for ch with its baseline at (x, y) and the given font size."""
        s = size / self.upm
        pen = SVGPathPen(self.gs)
        self.glyph(ch).draw(TransformPen(pen, (s, 0, 0, -s, x, y)))
        return pen.getCommands()

    def adv(self, ch, size):
        return self.glyph(ch).width * size / self.upm

    def bounds(self, ch, size):
        bp = BoundsPen(self.gs)
        self.glyph(ch).draw(bp)
        s = size / self.upm
        return [v * s for v in bp.bounds]


def spool(cx, cy, R, fil=ORANGE, ring=ORANGE2, dark=DARK, hole=WHITE, layers=2):
    k = R / 38
    def win(a0, a1, r1, r2):
        p = lambda r, a: (cx + r * k * math.cos(math.radians(a)), cy + r * k * math.sin(math.radians(a)))
        x1, y1 = p(r2, a0); x2, y2 = p(r2, a1); x3, y3 = p(r1, a1); x4, y4 = p(r1, a0)
        return (f'<path d="M{x1:.2f} {y1:.2f}A{r2*k:.2f} {r2*k:.2f} 0 0 1 {x2:.2f} {y2:.2f}'
                f'L{x3:.2f} {y3:.2f}A{r1*k:.2f} {r1*k:.2f} 0 0 0 {x4:.2f} {y4:.2f}Z" fill="{hole}"/>')
    g = f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{R:.2f}" fill="{dark}"/>'
    g += f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{34.5*k:.2f}" fill="{fil}"/>'
    # filament layers: a few clear grooves between the hub and the rim (more just blurs at small sizes)
    r_in, r_out = 21.0, 34.5
    for i in range(1, layers + 1):
        r = r_in + (r_out - r_in) * i / (layers + 1)
        g += f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r*k:.2f}" fill="none" stroke="{ring}" stroke-width="{2.2*k:.2f}"/>'
    g += f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{21*k:.2f}" fill="{dark}"/>'
    g += "".join(win(a + 18, a + 102, 10.5, 17) for a in (-90, 30, 150))
    g += f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{7*k:.2f}" fill="{hole}"/>'
    return g


def logo(colors=None, bg=None, round_px=0.0, tail=False, printed=False):
    c = {"ink": DARK, "bar": ORANGE, "bartext": WHITE, **(colors or {})}
    A, I = Font(MAIN), Font(SUB)
    size = 100
    track = 2.0
    x, base = 0.0, 100.0
    parts, xmin, xmax = [], None, None
    prev_right, force_left = None, None
    for ch in "KOCH":
        b = A.bounds(ch, size)
        if force_left is not None:          # letter right after the spool: same gap as before it
            x = force_left - b[0] + round_px / 2
            force_left = None
        if ch == "O":
            h = b[3] - b[1]
            R = h * 0.53
            cx = prev_right + SPOOL_GAP + R
            cy = base - (b[1] + b[3]) / 2
            parts.append(spool(cx, cy, R, dark=c.get("flange", DARK)))
            scx, scy = cx, cy
            if tail:  # the loose end of the filament: leaves the spool at the top and arcs up and out to the right
                k = R / 38
                r0 = 32.5 * k
                sx, sy = cx, cy - r0
                ex, ey = cx + R * 2.15, cy - R * 1.42
                tail_top = ey - 3
                tail_svg = (f'<path d="M{sx:.2f} {sy:.2f} C{cx + R*0.9:.2f} {sy - 1:.2f} {cx + R*1.55:.2f} {cy - R*1.05:.2f} {ex:.2f} {ey:.2f}" '
                            f'fill="none" stroke="{ORANGE}" stroke-width="{3.2*k:.2f}" stroke-linecap="round"/>')
            lo, hi = cx - R, cx + R
            force_left = hi + SPOOL_GAP
        else:
            rs = (f' stroke="{c["ink"]}" stroke-width="{round_px:.2f}" stroke-linejoin="round"') if round_px else ""
            parts.append(f'<path d="{A.path(ch, x, base, size)}" fill="{c["ink"]}"{rs}/>')
            lo, hi = x + b[0] - round_px / 2, x + b[2] + round_px / 2
            x += A.adv(ch, size) + track + round_px / 2
        prev_right = hi
        xmin = lo if xmin is None else min(xmin, lo)
        xmax = hi if xmax is None else max(xmax, hi)
    cap_top = base - A.bounds("K", size)[3] - round_px / 2
    if tail:
        parts.append(tail_svg)
        cap_top = min(cap_top, tail_top)
    # orange bar with SPOOL spread over the whole width of KOCH
    bar_y, bar_h = base + 16, 34
    extra_r = 0.0
    if printed:
        # the bar is 3D printed: stacked layers, the top one still being laid down by the filament from the spool
        n = 5
        lh = bar_h / n
        top_end = xmax - (xmax - xmin) * 0.12
        line = ORANGE2
        parts.append(f'<rect x="{xmin:.2f}" y="{bar_y + lh:.2f}" width="{xmax - xmin:.2f}" height="{bar_h - lh:.2f}" rx="{lh/2:.2f}" fill="{c["bar"]}"/>')
        parts.append(f'<rect x="{xmin:.2f}" y="{bar_y:.2f}" width="{top_end - xmin:.2f}" height="{lh + 1:.2f}" rx="{lh/2:.2f}" fill="{c["bar"]}"/>')
        for i in range(1, n):
            y = bar_y + i * lh
            x1 = top_end - lh / 2 if i == 1 else xmax - lh / 2
            parts.append(f'<line x1="{xmin + lh/2:.2f}" y1="{y:.2f}" x2="{x1:.2f}" y2="{y:.2f}" stroke="{line}" stroke-width="0.9" opacity="0.55"/>')
        k = R / 38
        sx, sy = scx, scy - 32.5 * k
        ey = bar_y + lh / 2
        rx = xmax + 15
        w = lh * 0.8
        extra_r = 15 + w
        parts.append(f'<path d="M{sx:.2f} {sy:.2f} C{scx + R*1.2:.2f} {sy - R*0.95:.2f} {rx:.2f} {sy - R*1.0:.2f} {rx:.2f} {scy:.2f} '
                     f'L{rx:.2f} {ey - 9:.2f} Q{rx:.2f} {ey:.2f} {rx - 9:.2f} {ey:.2f} L{top_end - lh/2:.2f} {ey:.2f}" '
                     f'fill="none" stroke="{ORANGE}" stroke-width="{w:.2f}" stroke-linecap="round" stroke-linejoin="round"/>')
        tail_top_p = sy - R * 0.85
    else:
        parts.append(f'<rect x="{xmin:.2f}" y="{bar_y:.2f}" width="{xmax-xmin:.2f}" height="{bar_h}" rx="5" fill="{c["bar"]}"/>')
    ts = 25
    word = "SPOOL"
    ws = [I.bounds(ch, ts) for ch in word]
    pad = 18
    inner = (xmax - xmin) - 2 * pad
    gaps = inner - sum(w[2] - w[0] for w in ws)
    step = gaps / (len(word) - 1)
    tx = xmin + pad
    tb = bar_y + bar_h / 2 + (I.bounds("S", ts)[3] - I.bounds("S", ts)[1]) / 2 - 0.4
    for ch, w in zip(word, ws):
        parts.append(f'<path d="{I.path(ch, tx - w[0], tb, ts)}" fill="{c["bartext"]}"/>')
        tx += (w[2] - w[0]) + step
    top = min(cap_top, base - A.bounds("O", size)[3] - (R - (A.bounds("O", size)[3] - A.bounds("O", size)[1]) / 2))
    m = 8
    if printed:
        top = min(top, tail_top_p)
    vb = (xmin - m, top - m, (xmax - xmin) + 2 * m + extra_r, (bar_y + bar_h) - top + 2 * m)
    bgr = f'<rect x="{vb[0]:.2f}" y="{vb[1]:.2f}" width="{vb[2]:.2f}" height="{vb[3]:.2f}" fill="{bg}"/>' if bg else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb[0]:.2f} {vb[1]:.2f} {vb[2]:.2f} {vb[3]:.2f}" '
            f'role="img" aria-label="KOCH Spool"><title>KOCH Spool</title>{bgr}{"".join(parts)}</svg>\n')


def icon():
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-40 -40 80 80"><rect x="-40" y="-40" width="80" height="80" rx="16" fill="#fff"/>'
            f'{spool(0, 0, 36)}</svg>\n')


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "logo.svg"), "w").write(logo())
    open(os.path.join(out, "logo-dark.svg"), "w").write(logo({"ink": WHITE, "flange": "#3a4754"}, bg=DARK))
    open(os.path.join(out, "icon.svg"), "w").write(icon())
    if os.environ.get("LOGO_PRINTED"):
        open(os.path.join(out, "logo.svg"), "w").write(logo(printed=True))
    if os.environ.get("LOGO_TAIL"):
        rb = float(os.environ.get("LOGO_BOLD", "0"))
        open(os.path.join(out, "logo.svg"), "w").write(logo(tail=True, round_px=rb))
        # for dark backgrounds (GitHub dark mode): white letters, lighter spool rim, transparent background
        open(os.path.join(out, "logo-dark.svg"), "w").write(logo({"ink": WHITE, "flange": "#5b6b7a"}, tail=True, round_px=rb))
    if len(sys.argv) > 2:
        open(os.path.join(out, "logo-round.svg"), "w").write(logo(round_px=float(sys.argv[2])))
    print("ok")

# The current logo was made with:
#   LOGO_BOLD=4.5 LOGO_TAIL=1 LOGO_FONT=OPTIVagRound-Bold.otf LOGO_SUBFONT=OPTIVagRound-Bold.otf python3 tools/make_logo.py app/static
# (the font file is not kept in this repo)
