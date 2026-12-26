"""The frame of every page and the parts that several pages share. No framework: Python writes the text, small modules add the interaction."""

import json
from html import escape as esc

from audit.paths import DATA, SITE

NAME, URL = "Every Line Checked", "https://every-line-checked.vercel.app"
REPO = "https://github.com/barata90/every-line-checked"
MENU = [("Start", "/"), ("Dashboard", "/report"), ("Tests", "/tests"), ("Review desk", "/review"), ("AI", "/ai"), ("Your own file", "/your-file"), ("Skills", "/skills")]
MORE = [("Plan", "/plan"), ("Training", "/training"), ("Evidence", "/evidence"), ("NusaBI", "/nusabi"), ("Downloads", "/downloads")]


def load(name):
    return json.loads((DATA / f"{name}.json").read_text())


def code(path, label=None):
    return f'<a href="{REPO}/blob/main/{path}">{esc(label or path)}</a>'


def n(v):
    return f"{v:,.0f}"


def usd(v, digits=1):
    if abs(v) >= 1e9:
        return f"US${v / 1e9:,.{digits}f} billion"
    return f"US${v / 1e6:,.{digits}f} million" if abs(v) >= 1e6 else f"US${v:,.0f}"


def eur(v, digits=1):
    return f"€{v / 1e6:,.{digits}f} million" if abs(v) >= 1e6 else f"€{v:,.0f}"


def pct(v, digits=0):
    return f"{v:.{digits}%}"


def table(head, rows, *, cls="", caption="", right=()):
    """Green-bar table. `right` lists the columns with numbers. With the class "folds" each row becomes a block on a phone, and with
    "named" each cell then says which column it comes from."""
    side = lambda i: ' class="r"' if i in right else ""
    top = "".join(f"<th scope=col{side(i)}>{h}</th>" for i, h in enumerate(head))
    label = lambda i: f' data-h="{esc(head[i])}"' if "named" in cls and i else ""
    body = "".join("<tr>" + "".join(f"<td{side(i)}{label(i)}>{c}</td>" for i, c in enumerate(r)) + "</tr>" for r in rows)
    title = f"<caption>{caption}</caption>" if caption else ""
    reach = "" if "folds" in cls else ' tabindex="0"'  # a wide table can then be moved with the arrow keys
    return f'<div class="scroll"{reach}><table class="bars {cls}">{title}<thead><tr>{top}</tr></thead><tbody>{body}</tbody></table></div>'


def pic(name, alt, lazy=True):
    """A picture with its real size, so that the page does not jump while it loads."""
    from PIL import Image

    w, h = Image.open(SITE / "img" / name).size
    return f'<img class="shot" src="/img/{name}" width="{w}" height="{h}"{" loading=lazy" if lazy else ""} alt="{esc(alt)}">'


def page(file, title, description, body, current="", scripts=()):
    link = lambda name, href: f'<li><a href="{href}"{" aria-current=page" if href == current else ""}>{name}</a></li>'
    url = URL + ("" if file == "index" else f"/{file}")
    modules = "".join(f'<script type="module" src="/js/{s}.js"></script>' for s in scripts)
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description)}"><meta property="og:image" content="{URL}/img/card.jpg"><meta property="og:url" content="{url}"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="preload" href="/fonts/atkinson.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/style.css">{modules}
</head>
<body>
<a class="skip" href="#main">Skip to the content</a>
<header class="top"><div class="wrap"><a class="brand" href="/">{NAME}</a><nav aria-label="Main pages"><ul>{"".join(link(*m) for m in MENU)}</ul></nav></div></header>
<main id="main">
{body}
</main>
<footer><div class="wrap foot">
<div><p class="by">Built by Amrin Barata, statistician and master's student in artificial intelligence.</p><p><a href="{REPO}">All code on GitHub</a></p></div>
<nav aria-label="More pages"><ul>{"".join(link(*m) for m in MORE)}</ul></nav>
<div class="small"><p>Data: <a href="https://opendata.usac.org/d/jpiu-tj8h">USAC Open Data</a> (public domain) and <a href="https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1">BPI Challenge 2019</a> by B. van Dongen (CC BY 4.0). This is an independent study. Nobody at the fund, the regulator or the companies has reviewed it. A question on these pages is not a finding and not an accusation.</p></div>
</div></footer>
</body>
</html>
"""
    (SITE / f"{file}.html").write_text(html)
