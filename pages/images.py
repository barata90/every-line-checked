"""Pictures of the finished pages, taken by a browser, and of the first page of each document. Start a server for site/public first.

    python -m pages.images http://127.0.0.1:8123
"""

import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

from audit.paths import SITE

OUT = SITE / "img"
CARD = """<!doctype html><meta charset=utf-8><style>@font-face{font-family:Atkinson;src:url('/fonts/atkinson.woff2');font-weight:200 800}
body{margin:0;width:1200px;height:630px;background:#fff;font-family:Atkinson;color:#0d3324;position:relative;overflow:hidden}
.bars{position:absolute;inset:0;background:repeating-linear-gradient(#e6f3ea 0 35px,#fff 35px 70px)} img{position:absolute;left:0;right:0;bottom:0;width:1200px;height:330px;object-fit:cover;object-position:left top}
h1{position:absolute;left:64px;top:52px;margin:0;font-size:78px;line-height:1;letter-spacing:-.04em;font-weight:750} p{position:absolute;left:66px;top:240px;margin:0;font-size:33px;font-weight:560}</style>
<div class=bars></div><h1>Most audits check a sample.<br>This one checks every line.</h1><p>3,258,830 real invoice lines. 2,796 need a question.</p><img src='/img/sheet-wide.webp'>"""


def save(png, name, width=None, quality=84):
    im = Image.open(io.BytesIO(png)).convert("RGB")
    if width and im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(OUT / name, quality=quality, method=6) if name.endswith("webp") else im.save(OUT / name)
    print(name, im.size, (OUT / name).stat().st_size)


def documents():
    """The report, the slides and the workbook as small pictures. LibreOffice turns the last two into PDF first."""
    office = os.environ.get("SOFFICE", "soffice").split()
    with tempfile.TemporaryDirectory() as tmp:
        for file, page, name, width in (("audit-report.pdf", 1, "doc-report.webp", 760), ("briefing.pptx", 3, "doc-slides.webp", 1100), ("working-papers.xlsx", 4, "doc-workbook.webp", 1100)):
            source = SITE / "files" / file
            if source.suffix != ".pdf":
                subprocess.run([*office, "--headless", "--convert-to", "pdf", "--outdir", tmp, str(source)], check=True, capture_output=True, timeout=240)
                source = Path(tmp) / f"{source.stem}.pdf"
            subprocess.run(["pdftoppm", "-png", "-r", "130", "-f", str(page), "-l", str(page), "-singlefile", str(source), f"{tmp}/page"], check=True)
            im = Image.open(f"{tmp}/page.png").convert("RGB")
            if name == "doc-workbook.webp":  # the printed sheet has white margins
                im = im.crop((60, 70, im.width - 60, round(im.height * 0.86)))
            save(png(im), name, width, 82)


def png(im):
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


def main(base):
    documents()
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1.5)
        for name, wide, tall, quality in (("sheet.webp", 1440, 1000, 70), ("sheet-wide.webp", 1240, 800, 80)):  # the wide one is for the first slide and the card
            pg.set_viewport_size({"width": wide, "height": tall})
            pg.goto(base + "/")
            pg.wait_for_timeout(2500)
            pg.click("[data-do=check]")
            pg.wait_for_timeout(6000)
            save(pg.locator(".paper").first.screenshot(), name, 1800, quality)

        def report(page, visual, name, width, height=None):
            pg.goto(f"{base}/report/#{page}")
            pg.reload()
            pg.wait_for_selector(".reader-tabs", timeout=90000)
            pg.wait_for_timeout(5000)
            if visual:
                save(pg.locator(f"[data-visual-id={visual}]").screenshot(), name, width)
            else:
                save(pg.screenshot(clip={"x": 0, "y": 0, "width": 1440, "height": height}), name, width)

        pg.set_viewport_size({"width": 1440, "height": 1300})
        report("purchases", "p_map", "purchases.webp", 1800)
        report("risk", None, "dashboard.webp", 1800, 1030)
        report("risk", "r_dots", "nusabi-dots.webp", 1800)
        report("risk", "r_map", "nusabi-map.webp", 1400)
        report("risk", "r_say1", "nusabi-reading.webp", 1400)
        pg.set_viewport_size({"width": 1440, "height": 900})
        pg.goto(base + "/report/?edit")
        pg.wait_for_timeout(8000)
        pg.locator("[data-visual-id=r_dots]").click(position={"x": 200, "y": 12})
        pg.wait_for_timeout(1200)
        save(pg.screenshot(), "nusabi-editor.webp", 1800)
        card = b.new_page(viewport={"width": 1200, "height": 630})
        card.goto(base + "/icon.svg")
        card.route("**/card-page", lambda r: r.fulfill(body=CARD, content_type="text/html"))
        card.goto(base + "/card-page")
        card.wait_for_timeout(1500)
        save(card.screenshot(), "card.jpg", None, 86)
        b.close()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8123")
