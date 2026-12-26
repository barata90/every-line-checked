"""The report for an audit committee: four pages, written from the results. The words follow the numbers.

python -m reports.committee
"""

import datetime as dt
import json
import shutil
import subprocess
import tempfile
from html import escape as esc
from pathlib import Path

from audit.paths import DATA, SITE, SQL
from pages.shell import eur, n, pct, usd

from . import steady

OUT = SITE / "files" / "audit-report.pdf"
CHROME = next((c for c in ("google-chrome", "chromium", "chromium-browser", "chrome") if shutil.which(c)), "google-chrome")

CSS = """
@font-face { font-family: Atkinson; src: url(FONT); font-weight: 200 800; }
@page { size: A4; margin: 0; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; }
body { margin: 0; font: 430 10.2pt/1.44 Atkinson; color: #244638; }
.page { width: 210mm; height: 297mm; padding: 15mm 18mm 0; position: relative; break-after: page; overflow: hidden; }
.page:last-child { break-after: auto; }
h1, h2, h3, p, ol, table { margin: 0; padding: 0; } h1, h2, h3, b { color: #0d3324; }
h1 { font-size: 33pt; line-height: 1; font-weight: 740; letter-spacing: -.036em; text-wrap: balance; max-width: 160mm; }
h2 { font-size: 20pt; line-height: 1.06; font-weight: 720; letter-spacing: -.026em; text-wrap: balance; margin-bottom: 3mm; }
h3 { font-size: 12pt; line-height: 1.25; font-weight: 700; margin-bottom: .8mm; }
p + p { margin-top: 2mm; } .gap { margin-top: 7.4mm; } .first .gap { margin-top: 8.5mm; }
.top { display: flex; justify-content: space-between; font-size: 9.6pt; font-weight: 600; color: #0d3324; margin-bottom: 11mm; }
.lead { font-size: 13pt; line-height: 1.42; max-width: 160mm; margin-top: 5mm; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 9mm; } .wide { display: grid; grid-template-columns: 1.22fr 1fr; gap: 9mm; }
table { width: 100%; border-collapse: collapse; font-size: 9.6pt; line-height: 1.34; }
th { text-align: left; vertical-align: bottom; font-weight: 650; color: #0d3324; border-bottom: 1.2pt solid #0d3324; padding: 0 2.2mm 1.3mm; font-size: 9pt; line-height: 1.25; }
td { padding: 1.55mm 2.2mm; vertical-align: top; } tbody tr:nth-child(odd) td { background: #e6f3ea; }
.r { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; } th.r { white-space: normal; }
.first .top { margin-bottom: 15mm; } .second .top { margin-bottom: 8.5mm; }
.ledger { font-size: 11pt; } .ledger td { padding: 2.1mm 3mm; } .ledger td:first-child { width: 27mm; text-align: right; font-weight: 720; color: #0d3324; font-variant-numeric: tabular-nums; }
.ledger .last td { background: #fdeaf2 !important; border-top: 1.2pt solid #0d3324; }
.says { background: #e6f3ea; border-radius: 1.6mm; padding: 4.6mm 5.4mm; } .says b { font-size: 12.6pt; line-height: 1.3; display: block; margin-bottom: 1.4mm; }
ol { list-style: none; counter-reset: i; } ol li { counter-increment: i; display: grid; grid-template-columns: 7mm 1fr auto; gap: 2mm; padding: 2.8mm 0; border-top: .6pt solid #bcd6c5; }
ol li::before { content: counter(i); font-weight: 740; color: #0d3324; font-size: 12pt; line-height: 1.25; } ol li > b { white-space: nowrap; font-size: 12pt; line-height: 1.25; }
ul { margin: 0; padding: 0 0 0 4.2mm; } ul li { margin-bottom: 1.5mm; padding-left: .6mm; } ul li::marker { color: #086b47; }
.bar { height: 3.4mm; background: #de2a78; border-radius: 0 1mm 1mm 0; margin-top: 1mm; min-width: .8mm; }
.level { padding: 2.6mm 0; border-top: .6pt solid #bcd6c5; } .level p { display: flex; justify-content: space-between; gap: 6mm; } .level .note { font-size: 9pt; color: #4d665a; }
footer { position: absolute; left: 18mm; right: 18mm; bottom: 9mm; display: flex; justify-content: space-between; font-size: 8.4pt; color: #4d665a; }
svg { display: block; width: 100%; } svg text { font-family: Atkinson; }
.tests { font-size: 8.4pt; } .tests td { padding: 1.25mm 1.4mm; } .tests th { padding: 0 1.4mm 1.3mm; font-size: 8.4pt; }
.acts { font-size: 8.8pt; } .acts td { padding: 1.35mm 2mm; }
.trend { display: grid; grid-template-columns: 58mm 1fr; gap: 6mm; align-items: center; }
.small { font-size: 9pt; line-height: 1.4; color: #4d665a; }
a { color: #086b47; }
"""


def lines(rows):
    """Two lines over the years. Both carry their name, so no separate key is needed."""
    w, h, left, right, top = 110, 45, 10, 4, 7
    x = lambda i: left + i * (w - left - right) / (len(rows) - 1)
    y = lambda v: top + (1 - (v - 0.5) / 0.5) * (h - top - 7)
    out = [
        f'<path d="M{left} {y(g):.1f}H{w - right}" stroke="#d5e6db" stroke-width=".25"/><text x="{left - 1.8}" y="{y(g) + 1.1:.1f}" font-size="3" text-anchor="end" fill="#4d665a">{g:.0%}</text>' for g in (0.5, 0.75, 1)
    ]
    for key, colour in (("all", "#4a8fd0"), ("fair", "#086b47")):
        pts = [(x(i), y(r[key])) for i, r in enumerate(rows)]
        out.append(f'<path d="M{" L".join(f"{a:.1f} {b:.1f}" for a, b in pts)}" fill="none" stroke="{colour}" stroke-width=".8" stroke-linejoin="round"/>')
        out += [f'<circle cx="{a:.1f}" cy="{b:.1f}" r="1.15" fill="{colour}" stroke="#fff" stroke-width=".4"/>' for a, b in pts]
    text = '<text x="{:.1f}" y="{:.1f}" font-size="3.3" font-weight="{}" text-anchor="{}" fill="#0d3324" stroke="#fff" stroke-width="1.1" paint-order="stroke">{}</text>'
    out.append(text.format(left + 9, 3.4, 650, "start", "Only the unexplained ones"))
    k = next(i for i, r in enumerate(rows) if r["y"] == 2020)
    out.append(text.format(x(k) + 1, y(rows[k]["all"]) + 7.4, 650, "end", "All repeats"))
    worst = min(r["fair"] for r in rows)
    out += [text.format(x(i), y(r["fair"]) + 4.7, 700, "middle", f"{r['fair']:.0%}") for i, r in enumerate(rows) if round(r["fair"], 2) == round(worst, 2)]
    out += [f'<text x="{x(i):.1f}" y="{h - 1}" font-size="3" text-anchor="middle" fill="#4d665a">{r["y"]}</text>' for i, r in enumerate(rows)]
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Share of repeated lines that the reviewer stopped, by year">{"".join(out)}</svg>'


def years(rows, today):
    """Open money by funding year. Pink: the five years are over. Green: there is still time."""
    w, h, step = 174, 43, 174 / len(rows)
    top = max(r["money"] for r in rows)
    out = []
    for i, r in enumerate(rows):
        x, tall = i * step, max(0.5, r["money"] / top * (h - 17))
        gone = r["aim"] < today
        out.append(f'<rect x="{x + 2:.1f}" y="{h - 10 - tall:.1f}" width="{step - 4:.1f}" height="{tall:.1f}" rx=".8" fill="{"#de2a78" if gone else "#086b47"}"/>')
        out.append(f'<text x="{x + step / 2:.1f}" y="{h - 11.6 - tall:.1f}" font-size="3.2" font-weight="650" text-anchor="middle" fill="#0d3324">{r["money"] / 1e6:.1f}</text>')
        out.append(
            f'<text x="{x + step / 2:.1f}" y="{h - 6}" font-size="3.2" font-weight="650" text-anchor="middle" fill="#0d3324">{r["year"]}</text><text x="{x + step / 2:.1f}" y="{h - 2}" font-size="2.7" text-anchor="middle" fill="#4d665a">{r["aim"][:4]}</text>'
        )
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Open money by funding year, in US$ million">{"".join(out)}</svg>'


def question(area, test):
    from audit.invoices import head

    return head(SQL / area / f"{test}.sql")["question"]


def html():
    r, plan, control = (json.loads((DATA / f"{f}.json").read_text()) for f in ("results", "actions", "control"))
    verdicts = json.loads((DATA / "ai" / "verdicts.json").read_text())
    i, p, x, left = r["invoices"], r["purchases"], r["exposure"], plan["time_left"]
    twice, by, pair = i["paid_twice"], i["paid_twice"]["by_status"], i["paid_twice"]["biggest_pair"]
    day = dt.date.fromisoformat(r["as_of"])
    trend = [{"y": t["y"], "all": t["stopped"] / t["n"], "fair": t["unexplained_stopped"] / t["unexplained"]} for t in r["trend"]["paid_twice"]]
    seen, stopped = sum(t["unexplained"] for t in r["trend"]["paid_twice"]), sum(t["unexplained_stopped"] for t in r["trend"]["paid_twice"])
    weak = [str(t["y"]) for t in trend if t["fair"] < 0.85]
    rest = [t for t in trend if t["fair"] >= 0.85]
    low, high = x["levels"][2]["money"], x["levels"][0]["money"]
    head = f'<div class="top"><span>Every Line Checked</span><span>Prepared by Amrin Barata</span><span>State of the data: {day:%-d %B %Y}</span></div>'
    foot = lambda k: f"<footer><span>Independent study with public data. Nobody has been asked yet, so nothing in this report is a finding.</span><span>{k} of 4</span></footer>"

    ledger = [
        (n(i["lines"]), f"invoice lines were read, for {usd(i['paid'])} of payments"),
        (n(twice["found"]), "repeat an earlier line: same request, supplier, date and amount"),
        (n(by["stopped"]["n"]), "of those were refused by the reviewer of the fund"),
        (n(by["explained"]["n"] + by["returned"]["n"]), "are explained by a record, or the money has come back"),
        (n(by["cannot be checked"]["n"]), "cannot be checked, because no agreement is on file"),
        (n(by["open"]["n"]), f"are left, for {usd(by['open']['money'])}, in {n(by['open']['requests'])} requests"),
    ]
    ledger = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in ledger) + f'<tr class="last"><td>50</td><td><b>requests hold {pct(twice["top50"]["share"])} of that money</b></td></tr>'
    first = f"""
<section class="page first">{head}
<h1>{n(by["open"]["n"])} of {n(i["lines"])} invoice lines need a question</h1>
<p class="lead">They repeat a line that was already paid, and no record explains why. This report is for an audit committee. It covers every line in the invoice file of a public telecom fund, not a sample.</p>
<div class="says" style="margin-top:9mm"><b>The review of the fund works, with two weak years.</b><p>It stopped {pct(stopped / seen, 1)} of the repeated lines that no record explains. In {" and ".join(weak)} it stopped only {min(t["fair"] for t in trend):.0%}. The possible loss is between {usd(low)} and {usd(high)}. The range is wide because it depends on one assumption, explained on page 3.</p></div>
<div class="gap"><h2>From all lines to a short list</h2><table class="ledger"><tbody>{ledger}</tbody></table></div>
<div class="gap"><h2>Three decisions for the committee</h2><ol>
<li><div><h3>Send three letters to one supplier</h3>{n(pair["lines"])} repeated lines in {pair["requests"]} requests hold {pct(pair["share"])} of the open money.</div><b>{usd(pair["money"])}</b></li>
<li><div><h3>Ask about funding year {left["next"]["year"]} before 30 June {left["next"]["aim"][:4]}</h3>Inquiries should end five years after the service. For {n(left["next"]["requests"])} requests that day is near.</div><b>{usd(left["next"]["money"])}</b></li>
<li><div><h3>Run the check every month</h3>The monthly run is built. It is switched off until somebody approves it.</div><b>31 days</b></li>
</ol></div>{foot(1)}</section>"""

    rows = []
    for t in r["tests"]:
        rows.append(
            (
                "Invoices",
                t["name"],
                question("invoices", t["id"]),
                n(t["found"]),
                n(t["stopped"]),
                n(t["explained"] + t["unknown"]),
                n(t["open"]) if t["monthly"] else "not used",
                f"US${t['open_amount'] / 1e6:,.1f}" if t["monthly"] and t["open_amount"] else "",
            )
        )
    for t in p["tests"]:
        k = lambda s, t=t: t["by_status"].get(s, {}).get("n", 0)
        rows.append(
            ("Purchases", t["name"], question("purchases", t["id"]), n(t["found"]), "", n(k("explained") + k("cannot be checked")), n(k("open")), f"€{t['by_status']['open']['value'] / 1e6:,.1f}" if k("open") else "")
        )
    body = "".join(f"<tr><td><b>{esc(a[1])}.</b> {esc(a[2])}</td>" + "".join(f'<td class="r">{c}</td>' for c in a[3:]) + "</tr>" for a in rows)
    second = f"""
<section class="page second">{head}
<h2>What was checked</h2>
<p style="max-width:174mm;margin-bottom:4mm">Fifteen tests, on {n(i["lines"])} invoice lines and on {n(p["lines"])} purchase lines of a large company.</p>
<table class="tests"><thead><tr><th style="width:101mm">Test and question</th><th class="r">Found</th><th class="r">Stopped before</th><th class="r" style="width:18mm">Explained or unclear</th><th class="r">Open</th><th class="r" style="width:15mm">Open, in million</th></tr></thead><tbody>{body}</tbody></table>
<p class="small" style="margin-top:3mm">The first test is the main one. A line can stand in more than one test, so the open amounts must not be added up. A line is open only when no record explains it. Two tests are not used, because they agreed too rarely with the decisions of the reviewer. The publisher multiplied all euro amounts by a secret number, so only their proportions are real.</p>
<div class="gap"><h2>Has the review become better or worse?</h2><div class="trend"><div><p>Counted over all repeats, the review looks much worse than in 2017. That is misleading: repeats with a good explanation became more common.</p><p>Of the unexplained ones it stopped {min(t["fair"] for t in rest):.0%} to {max(t["fair"] for t in rest):.0%} in {len(rest)} years, and {min(t["fair"] for t in trend):.0%} in {" and ".join(weak)}.</p></div><div>{lines(trend)}</div></div><p class="small" style="margin-top:1.5mm">Share of repeated lines that the reviewer stopped, by the year in which the line arrived. The scale starts at 50%.</p></div>
{foot(2)}</section>"""

    top = x["levels"][0]["money"]
    levels = "".join(
        f'<div class="level"><p><b>{esc(v["assumption"])}</b><b style="white-space:nowrap">{usd(v["money"])}</b></p><div class="bar" style="width:{v["money"] / top * 100:.1f}%"></div><p class="note">{esc(v["note"])}</p></div>'
        for v in x["levels"]
    )
    kinds = "".join(f'<tr><td><b>{esc(v["pattern"])}</b></td><td>{esc(v["ask"])}</td><td class="r">{n(v["requests"])}</td><td class="r">{usd(v["repeated"])}</td></tr>' for v in x["patterns"])
    third = f"""
<section class="page">{head}
<h2>How much could be lost depends on one assumption</h2>
<p style="max-width:165mm;margin-bottom:3.5mm">A repeated line is not always a loss. The same {n(by["open"]["n"])} lines are counted three times below, each time with another assumption. The amounts must not be added up.</p>
{levels}
<div class="gap"><h2>What kind of question is it?</h2><table><thead><tr><th>What the records show</th><th>What to ask</th><th class="r">Requests</th><th class="r">Amount</th></tr></thead><tbody>{kinds}</tbody></table>
<p style="margin-top:3mm;max-width:168mm">Where a month was never paid, the second line may simply carry a wrong date. Of all unexplained repeats that were paid, {pct(x["share_that_came_back"])} of the money has already come back. So some of these questions were right.</p></div>
<div class="gap"><h2>How much time is left?</h2><p style="max-width:168mm;margin-bottom:3mm">The regulator aims to finish its inquiries within five years after the service ended. For {usd(left["passed"]["money"])} that date has passed. It is an aim and not a legal limit, so a question can still be asked.</p>{years(left["years"], left["today"])}<p class="small" style="margin-top:1mm">Open money in US$ million by funding year. The small number is the year in which the five years end, always on 30 June. Pink: over. Green: still time.</p></div>
{foot(3)}</section>"""

    money = lambda a: "" if a["money"] is None else (usd if a["currency"] == "US$" else eur)(a["money"])
    acts = "".join(
        f'<tr><td class="r">{a["id"]}</td><td><b>{esc(a["action"])}</b><br>{esc(a["first_step"])}</td><td>{esc(a["owner"])}</td><td>{a["priority"]}</td><td class="r">{money(a)}</td></tr>' for a in plan["actions"]
    )
    ok = [v for v in verdicts.values() if v["approved"]]
    fourth = f"""
<section class="page">{head}
<h2>Twelve actions, each with an owner</h2>
<table class="acts"><thead><tr><th class="r">No.</th><th>Action and first step</th><th style="width:36mm">Owner</th><th>Priority</th><th class="r">Amount</th></tr></thead><tbody>{acts}</tbody></table>
<div class="two" style="margin-top:6mm"><div><h3>What this report cannot say</h3><ul style="margin-top:1.6mm">
<li>Whether a line is a mistake. Only the supplier and the fund can show the invoices.</li>
<li>Anything about {n(by["cannot be checked"]["n"])} repeated lines without an agreement on file, or about {n(i["no_discount"])} lines without a discount rate.</li>
<li>Whether AI may decide. {len(ok)} of {len(verdicts)} uses of AI passed the limits set before the test: a first draft of a letter, which a person must read.</li></ul></div>
<div><h3>How to check this report</h3><ul style="margin-top:1.6mm">
<li>The publisher counts {n(control["invoices"]["publisher"]["rows"])} invoice lines and {usd(float(control["invoices"]["publisher"]["sum"]))} of payments. The numbers here are equal, to the cent.</li>
<li>The working papers in Excel add up all {n(by["open"]["n"])} open lines again with formulas.</li>
<li>Anybody can run the seven invoice tests again in a browser: <a href="https://every-line-checked.vercel.app/tests">every-line-checked.vercel.app/tests</a></li></ul></div></div>
<p class="small" style="margin-top:4mm">Data: USAC Open Data (public domain) and BPI Challenge 2019 by B. van Dongen, 4TU.ResearchData (CC BY 4.0).</p>
{foot(4)}</section>"""
    font = (SITE / "fonts" / "atkinson.woff2").as_uri()
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Every Line Checked: report for the audit committee</title><meta name="author" content="Amrin Barata"><style>{CSS.replace("FONT", font)}</style></head><body>{first}{second}{third}{fourth}</body></html>'


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "report.html"
        source.write_text(html())
        subprocess.run(
            [CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=4000", f"--user-data-dir={tmp}/profile", f"--print-to-pdf={OUT}", source.as_uri()],
            check=True,
            capture_output=True,
            timeout=120,
        )
    steady(OUT)
    print(OUT.name, OUT.stat().st_size)


if __name__ == "__main__":
    main()
