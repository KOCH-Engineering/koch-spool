"""Build docs/install/index.html (and, with --pdf, docs/KOCH-Spool-Tracker-install.pdf) from docs/INSTALL.md.

    pip install markdown playwright && playwright install chromium
    python tools/make_install.py --pdf
"""
import os
import sys

import markdown

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "docs", "INSTALL.md")
OUT_DIR = os.path.join(ROOT, "docs", "install")
OUT = os.path.join(OUT_DIR, "index.html")
PDF = os.path.join(ROOT, "docs", "KOCH-Spool-Tracker-install.pdf")
BLOB = "https://github.com/KOCH-Engineering/koch-spool/blob/main/docs/"

CSS = """
:root { --ink:#1f2933; --muted:#5d6874; --acc:#e8590c; --acc2:#b8470a; --line:#e3e6ea; --soft:#fff4ec; }
* { box-sizing: border-box; }
html, body { margin: 0; background: #e9ecef; color: var(--ink); font: 15px/1.55 "Inter", "Segoe UI", system-ui, -apple-system, Helvetica, Arial, sans-serif; }
.doc { max-width: 210mm; margin: 10mm auto; background: #fff; padding: 14mm 16mm 12mm; box-shadow: 0 2px 14px rgba(0,0,0,.12); }
.head { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 4mm; }
.head img { height: 18mm; }
.head .dl a { color: var(--acc2); font-weight: 600; text-decoration: none; font-size: 13px; }
.kicker { color: var(--acc2); font-weight: 700; text-transform: uppercase; letter-spacing: .08em; font-size: 12px; margin: 2mm 0 1mm; }
.bar { height: 6px; background: var(--acc); border-radius: 3px; width: 46mm; margin: 2mm 0 5mm; }
h1 { font-size: 28px; line-height: 1.15; margin: 0; letter-spacing: -.01em; }
h2 { font-size: 19px; margin: 8mm 0 2mm; padding-top: 3mm; border-top: 1px solid var(--line); break-after: avoid; }
p, li { margin: 0 0 7px; }
ul, ol { padding-left: 22px; margin: 0 0 8px; }
a { color: var(--acc2); }
code { font: 12.5px/1.4 "JetBrains Mono", Consolas, "SFMono-Regular", Menlo, monospace; background: #f2f4f6; padding: 1px 4px; border-radius: 4px; overflow-wrap: anywhere; }
pre { background: #1f2933; color: #f3f4f6; padding: 10px 12px; border-radius: 8px; white-space: pre-wrap; word-break: break-all; break-inside: avoid; margin: 0 0 10px; }
pre code { background: none; color: inherit; padding: 0; font-size: 12px; }
blockquote { margin: 0 0 10px; padding: 8px 12px; background: var(--soft); border-left: 4px solid var(--acc); border-radius: 0 8px 8px 0; }
blockquote p { margin: 0 0 4px; }
table { border-collapse: collapse; width: 100%; margin: 0 0 10px; font-size: 14px; break-inside: avoid; }
th, td { text-align: left; vertical-align: top; padding: 6px 8px; border-bottom: 1px solid var(--line); }
th { color: var(--muted); font-weight: 600; }
hr { border: 0; border-top: 1px solid var(--line); margin: 8mm 0 4mm; }
.foot { color: var(--muted); font-size: 13px; }
@media (max-width: 700px) { .doc { margin: 0; padding: 18px 16px; box-shadow: none; } .head img { height: 48px; } }
@media print { html, body { background: #fff; } .doc { margin: 0; box-shadow: none; max-width: none; padding: 0; } .head .dl { display: none; } }
@page { size: A4; margin: 14mm 16mm 14mm; }
"""


def build():
    md = open(SRC, encoding="utf-8").read()
    # links to files next to INSTALL.md point to GitHub, so they work from Pages, the app and the PDF
    md = md.replace("](docker-compose.example.yml)", "](" + BLOB + "docker-compose.example.yml)")
    md = md.replace("](install.sh)", "](" + BLOB + "install.sh)")
    md = md.replace("](brochure/", "](../brochure/")          # pictures: INSTALL.md sits in docs/, the page in docs/install/
    md = "\n".join(("    " + l[3:]) if l.startswith("   - ") else l for l in md.splitlines())  # nested lists need 4 spaces here
    md = "\n".join(l for l in md.splitlines() if not l.startswith("[Web page]("))  # the page has its own PDF link
    lines = md.splitlines()
    title = lines[0].lstrip("# ").strip()
    body = markdown.markdown("\n".join(lines[1:]), extensions=["fenced_code", "tables", "toc", "sane_lists"])
    body = body.replace("<hr />\n<p>KOCH Engineering", '<hr />\n<p class="foot">KOCH Engineering')
    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<!-- generated from docs/INSTALL.md by tools/make_install.py – edit INSTALL.md, not this file -->
<style>{CSS}</style></head>
<body><div class="doc">
<div class="head"><img src="../brochure/img/logo.svg" alt="KOCH Spool"><div class="dl"><a href="../KOCH-Spool-Tracker-install.pdf">📄 PDF</a> · <a href="../brochure/">Brochure</a></div></div>
<div class="kicker">KOCH Spool Tracker</div>
<h1>{title}</h1><div class="bar"></div>
{body}
</div></body></html>
"""
    os.makedirs(OUT_DIR, exist_ok=True)
    open(OUT, "w", encoding="utf-8").write(html)
    print("wrote", OUT)


def pdf():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page()
        pg.goto("file://" + OUT)
        pg.wait_for_timeout(600)
        pg.pdf(path=PDF, format="A4", print_background=True, prefer_css_page_size=True,
               display_header_footer=True, header_template="<span></span>",
               footer_template='<div style="width:100%;font:9px Helvetica,Arial,sans-serif;color:#777;padding:0 16mm;display:flex;justify-content:space-between"><span>KOCH Spool Tracker – installation</span><span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>')
        b.close()
    print("wrote", PDF)


if __name__ == "__main__":
    build()
    if "--pdf" in sys.argv:
        pdf()
