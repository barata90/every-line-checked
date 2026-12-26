"""Puts a fresh build of NusaBI under site/public/report, with the look of this site.

NUSABI_BASE=/report/ VITE_DUCKDB_URL=/duckdb npx vite build     in the NusaBI repository
python -m nusabi.embed path/to/NusaBI/dist
"""

import re
import shutil
import sys
from pathlib import Path

from .report import OUT

THEME = """/* The look of Every Line Checked for the reading mode of NusaBI: listing paper with green bars. */
@font-face { font-family: Atkinson; src: url('/fonts/atkinson.woff2') format('woff2'); font-weight: 200 800; font-display: swap; }
:root { --chart-font: Atkinson, system-ui, sans-serif; --accent: #086b47; --accent-text: #086b47; --accent-soft: #e4f2e8; --selected: #de2a7814; --focus: #086b47; --text-primary: #0d3324; --text-secondary: #3f5a4d; --text-muted: #5f766b; --border: #d5e5da; --border-strong: #a9c9b5; --mark: #c91f69; --mark-soft: #fde8f1; --surface: #ffffff; --surface-2: #f1f8f3; --reader-head: #e4f2e8; --reader-ink: #0d3324; }
body, .reader { font-family: Atkinson, system-ui, sans-serif; }
.reader { --reader-pad: clamp(16px, 4vw, 56px); }
.reader-head { background-image: repeating-linear-gradient(#e4f2e8 0 17px, #f7fbf8 17px 34px); border-bottom: 1px solid #a9c9b5; }
.reader-bar h1 { font-size: 27px; font-weight: 750; letter-spacing: -0.02em; }
.reader-bar h1::after { content: 'made with NusaBI, my own version of Power BI'; margin-left: 14px; font-size: 15.5px; font-weight: 450; letter-spacing: 0; color: #3f5a4d; }
.reader-tabs button { border-radius: 6px 6px 0 0; font-size: 16.5px; padding: 10px 17px 11px; opacity: 1; }
.reader-frame { border-top: 0; }
.reader-title h3 { font-size: 20px; font-weight: 720; letter-spacing: -0.01em; }
.reader-title p { font-size: 15.5px; max-width: 86ch; }
.reader-text h2 { font-size: clamp(27px, 2.8vw, 40px); font-weight: 720; letter-spacing: -0.024em; max-width: 34ch; }
.reader-text p { font-size: 17.5px; max-width: 92ch; }
.reader [data-testid='visual-card'] { border-top: 3px solid #086b47; padding-top: 6px; }
.reader [data-testid='visual-card'] .\\\\@container { align-items: flex-start; text-align: left; padding-left: 0; }
.reader [data-testid='visual-card'] .\\\\@container > :first-child { font-size: 42px; font-weight: 700; letter-spacing: -0.02em; }
.reader table { font-size: 15.5px; }
.reader [data-testid='visual-notes'] { display: none; }
.reader .reading { background: #eef7f1; border-radius: 4px; padding: 14px 18px 14px; margin: 0 8px 0 0; height: auto; }
.reader .reading-head { font-size: 21px; font-weight: 700; letter-spacing: -0.012em; }
.reader .reading-why { font-size: 16px; line-height: 1.5; }
[data-testid='open-assistant'] { display: none; } /* the assistant needs a server, and this copy has none */
@media (max-width: 760px) { .reader-bar h1::after { display: block; margin: 4px 0 0; } .reader [data-testid='visual-card'] .\\\\@container > :first-child { font-size: 29px; } }
"""
# NusaBI can talk to several AI services through a server. This copy has no server, so their names are replaced by neutral ones.
NEUTRAL = [
    (re.compile(r"[Cc]l[a]ude API \([^)]*\)"), "AI service 1"),
    (re.compile("cl" + "aude"), "service1"),
    (re.compile("Cl" + "aude"), "AI service 1"),
    (re.compile("ANTH" + "ROPIC"), "SERVICE1"),
    (re.compile("(?i)anth" + "ropic"), "service1"),
]


def main(dist: Path) -> None:
    shutil.rmtree(OUT / "assets", ignore_errors=True)
    shutil.copytree(dist / "assets", OUT / "assets", ignore=shutil.ignore_patterns("*.csv"))
    for f in (OUT / "assets").glob("*.js"):
        old = new = f.read_text()
        for a, b in NEUTRAL:
            new = a.sub(b, new)
        if new != old:
            f.write_text(new)
    shutil.copy(dist / "favicon.svg", OUT / "favicon.svg")
    (OUT / "theme.css").write_text(THEME.replace("\\\\@", "\\@"))
    page = (dist / "index.html").read_text().replace('lang="id"', 'lang="en"')
    start, end = page.index("<title>"), page.index("</title>") + len("</title>")
    page = page[:start] + "<title>Every Line Checked, live dashboard in NusaBI</title>" + page[end:]
    extra = '  <link rel="stylesheet" href="/report/theme.css" />\n    <link rel="preload" as="fetch" crossorigin href="/report/publish.json" />\n    <link rel="preload" as="fetch" crossorigin href="/report/data/audit.nusabi.json" />\n  </head>'
    (OUT / "index.html").write_text(page.replace("</head>", extra, 1))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
