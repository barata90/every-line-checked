"""The briefing for the board: six slides with notes for the speaker. All numbers come from the results.

python -m reports.briefing        (needs node with pptxgenjs, see reports/package.json)
"""

import datetime as dt
import json
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

from PIL import Image

from audit.paths import DATA, SITE
from pages.shell import eur, n, pct, usd

from . import steady

OUT = SITE / "files" / "briefing.pptx"
THEME = dict(dk1="0D3324", lt1="FFFFFF", dk2="4D665A", lt2="E6F3EA", accent1="086B47", accent2="4A8FD0", accent3="DE2A78", accent4="BF8210", accent5="A9D3B9", accent6="FDEAF2", hlink="086B47", folHlink="4D665A")


def facts(tmp):
    r, plan = (json.loads((DATA / f"{f}.json").read_text()) for f in ("results", "actions"))
    v = json.loads((DATA / "ai" / "verdicts.json").read_text())
    i, p, x, left = r["invoices"], r["purchases"], r["exposure"], plan["time_left"]
    twice, by, pair = i["paid_twice"], i["paid_twice"]["by_status"], i["paid_twice"]["biggest_pair"]
    trend = r["trend"]["paid_twice"]
    fair, every = [t["unexplained_stopped"] / t["unexplained"] for t in trend], [t["stopped"] / t["n"] for t in trend]
    share = sum(t["unexplained_stopped"] for t in trend) / sum(t["unexplained"] for t in trend)
    weak = [str(t["y"]) for t, f in zip(trend, fair, strict=True) if f < 0.85]
    day = f"{dt.date.fromisoformat(r['as_of']):%-d %B %Y}"
    low, mid, high = (x["levels"][k]["money"] for k in (2, 1, 0))
    limit = lambda k, name: next(a for a in v[k]["limits"] if a["id"] == name)
    met = lambda k: f"{sum(a['passed'] for a in v[k]['limits'])} of {len(v[k]['limits'])}"
    buy = {t["id"]: t for t in p["tests"]}
    kinds = {k["pattern"]: k for k in x["patterns"]}
    picture = Path(tmp) / "sheet.png"
    im = Image.open(SITE / "img" / "sheet-wide.webp").convert("RGB")
    im.save(picture)
    done = [k for k in v if v[k]["approved"]]
    return {
        "title": "Every Line Checked: briefing for the board",
        "one": {
            "title": f"{n(by['open']['n'])} of {i['lines'] / 1e6:.1f} million invoice lines need a question",
            "body": f"They repeat a line that was already paid, and no record explains why. Every line in the file of a public telecom fund was checked, not a sample. State of the data: {day}.",
            "image": str(picture),
            "height": 13.333 * im.height / im.width,
            "alt": f"All {n(i['lines'])} invoice lines as dots, in the order they arrived. The {n(by['open']['n'])} lines with a question are pink.",
            "notes": f"Each dot on this picture is an invoice line. The pink ones are the {n(by['open']['n'])} lines that need a question. They were paid although an equal line had been paid before, and no record explains why.\n\nThe message of today: the review of the fund works. What is left is a short list, and we can start with fifty requests.\n\nImportant: nobody has been asked yet. A question is not a finding and not an accusation.",
        },
        "two": {
            "title": f"The review works, with {'two' if len(weak) == 2 else len(weak)} weak years",
            "source": "Repeated invoice lines by the year in which they arrived. The scale starts at 40%.",
            "years": [str(t["y"]) for t in trend],
            "series": [{"name": "Unexplained repeats that were stopped", "values": [round(f, 4) for f in fair]}, {"name": "All repeats that were stopped", "values": [round(f, 4) for f in every]}],
            "alt": "Share of repeated lines that the reviewer stopped, for each year from 2017 to 2026, counted in two ways",
            "big": pct(share, 1),
            "text": "of the repeated lines that no record explains were stopped before the payment.",
            "weak": f"{' and '.join(weak)}: {min(fair):.0%}",
            "why": "The blue line looks worse, but it also counts repeats that are fine. Use the green line.",
            "notes": f"A repeated line has the same request, the same supplier, the same date and the same amount as an earlier line.\n\nThe blue line counts all repeats. It would tell you that the review got much worse. That is misleading, because repeats with a good explanation became more common. The green line counts only the repeats that no record explains. The review stopped {pct(share, 1)} of them.\n\nThe years {' and '.join(weak)} are lower, at {min(fair):.0%}. The proposal is to read 25 of the lines that got through in 2025 and to ask the reviewers what was different.",
        },
        "three": {
            "title": f"Fifty requests hold {pct(twice['top50']['share'])} of the open money",
            "source": f"{n(by['open']['n'])} open lines in {n(by['open']['requests'])} requests. The three assumptions use the same lines, so the amounts must not be added up.",
            "left": f"Where the {usd(high)} are",
            "parts": [
                {"name": f"{pair['requests']} requests of one supplier", "value": pair["money"] / 1e6},
                {"name": f"{50 - pair['requests']} more requests", "value": (twice["top50"]["money"] - pair["money"]) / 1e6},
                {"name": f"{n(by['open']['requests'] - 50)} other requests", "value": (high - twice["top50"]["money"]) / 1e6},
            ],
            "partsAlt": "Open money in US$ million for three groups of requests",
            "right": "How much of it could be a loss",
            "levels": [{"name": "If every repeat is a mistake", "value": high / 1e6}, {"name": "Only above the agreed month", "value": mid / 1e6}, {"name": "Only above the agreed year", "value": low / 1e6}],
            "levelsAlt": "Possible loss in US$ million under three assumptions",
            "text": f"Both charts are in US$ million. In {n(kinds['Another month was never paid']['requests'])} requests another month was never paid. There the second line may simply carry a wrong date.",
            "notes": f"On the left you see where the money is. {('Three' if pair['requests'] == 3 else pair['requests'])} requests of one supplier hold {usd(pair['money'])}. Fifty requests together hold {pct(twice['top50']['share'])}. So a small team can cover most of the money in a few weeks.\n\nOn the right you see why I do not give you one number. If every repeated line is a mistake, the loss is {usd(high)}. If only the part above the agreed cost of the month is a mistake, it is {usd(mid)}. If only the part above the agreed cost of the year counts, it is {usd(low)}.\n\nIf somebody asks which number is right: we know that after the letters are answered.",
        },
        "four": {
            "title": "In purchases, one account did two jobs",
            "source": f"{n(p['lines'])} purchase lines of a large company. The publisher multiplied all amounts by a secret number: the proportions are real, the euros are not.",
            "steps": ["Order written", "Goods delivered", "Invoice recorded", "Payment released", "Invoice paid"],
            "questions": [
                {
                    "name": "One account orders and receives",
                    "amount": eur(p["one_account"]["value"]),
                    "text": f"The account {p['one_account']['account']} did both on {n(p['one_account']['lines'])} lines, also at night.",
                },
                {
                    "name": "The order comes after the invoice",
                    "amount": eur(buy["order_after_invoice"]["value"]),
                    "text": f"On {n(buy['order_after_invoice']['found'])} lines nobody had approved the purchase when the bill was written.",
                },
                {"name": "One person records and releases", "amount": eur(p["one_person"]["value"]), "text": f"{n(p['one_person']['lines'])} lines, half of them within {p['one_person']['minutes']:.0f} minutes."},
            ],
            "notes": f"The same way of working on another kind of data: the purchase system of a large company, {n(p['lines'])} lines.\n\nThe normal way is on top, from the order to the payment. Below are three places where the duties are not separated. The account {p['one_account']['account']} ordered and received the same goods on {n(p['one_account']['lines'])} lines. It also works at night and at weekends, so it may be a program or a shared account. That is the first question to ask, and it goes to IT security.\n\nThe amounts were changed by the publisher. Compare them with each other, but do not quote them.",
        },
        "five": {
            "title": f"Of three uses of AI, {('none', 'one', 'two', 'all')[len(done)]} is approved",
            "source": "The limits were written down and dated before the first test. The language model needs no outside service, so no document has to leave the house.",
            "head": ["What the AI does", "Limits met", "The result that decided", "Decision"],
            "rows": [
                ["Chooses what to check first", met("rank"), f"In its worst month it found {pct(limit('rank', 'worst_month')['value'], 1)} of the refused money. The limit was 30%.", "Not approved"],
                ["Reads audit reports", met("read"), f"Both amounts were right in {pct(limit('read', 'amounts')['value'], 1)} of the reports. The limit was 95%.", "Not approved"],
                [
                    "Writes a first draft of a letter",
                    met("draft"),
                    f"No wrong number and no accusation in 100 drafts. Allowed for {len(v['draft']['allowed'])} of {len(v['draft']['allowed']) + len(v['draft']['not_allowed'])} kinds of question.",
                    "Approved, a person reads every letter",
                ],
            ],
            "ok": [v[k]["approved"] for k in ("rank", "read", "draft")],
            "text": "A close miss is still a miss. The limits stay as they were written, and the first two uses go back to work before the next test.",
            "notes": "Three uses of AI were tested. For each one, the limits were written down before the first test. That is why two of them failed, although their numbers look good.\n\nThe first one finds almost four times as many refused lines as checking the largest amounts first. But in its weakest month it found less than the limit. The second one reads the number of findings well and the amounts not well enough.\n\nThe third one may be used. It writes a first draft of a letter. A person reads and sends every letter. In the test, a second AI read all 100 drafts next to their records. For two kinds of question the wording was not good enough, so these two are blocked.",
        },
        "six": {
            "title": "Three decisions today",
            "source": f"The full list with twelve actions is in the report. State of the data: {day}.",
            "decisions": [
                {
                    "name": "Send three letters to one supplier",
                    "amount": usd(pair["money"]),
                    "owner": "Payment review team",
                    "text": f"{n(pair['lines'])} repeated lines hold {pct(pair['share'])} of the open money. The letters are ready to read.",
                },
                {
                    "name": f"Ask about funding year {left['next']['year']} now",
                    "amount": usd(left["next"]["money"]),
                    "owner": f"Before 30 June {left['next']['aim'][:4]}",
                    "text": f"Inquiries should end within five years. For {n(left['next']['requests'])} requests that day is near.",
                },
                {"name": "Run the check every month", "amount": "31 days", "owner": "Owner of the invoice system", "text": "A new repeat is then seen within a month. The run is built and waits for a yes."},
            ],
            "notes": f"I would like a yes or a no on each of these.\n\nFirst: three letters to one supplier. They ask for the contract, the invoices and the proof of delivery.\n\nSecond: the questions about funding year {left['next']['year']}. The regulator aims to finish inquiries within five years after the service ended. For {usd(left['passed']['money'])} that day has already passed. It is an aim and not a legal limit, but every month makes the answer harder to get.\n\nThird: the monthly run. It checks new lines, compares them with the last approved result and writes a report for a person. It never sends anything by itself.",
        },
    }


def colours(path):
    """pptxgenjs always writes the colours of Office into the theme. This puts ours there, so that a change of theme changes every slide."""
    scheme = '<a:clrScheme name="Every Line Checked">' + "".join(f'<a:{k}><a:srgbClr val="{v}"/></a:{k}>' for k, v in THEME.items()) + "</a:clrScheme>"
    old = zipfile.ZipFile(path)
    parts = [(i, old.read(i)) for i in old.infolist() if not i.is_dir()]
    old.close()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as new:
        for info, data in parts:
            if info.filename == "ppt/theme/theme1.xml":
                xml, count = re.subn(r"<a:clrScheme\b.*?</a:clrScheme>", scheme, data.decode(), flags=re.S)
                assert count == 1, "no colour scheme in the theme"
                data = re.sub(r'(<a:(?:theme|fontScheme)\b[^>]*?\bname=")[^"]*"', r'\1Every Line Checked"', xml).encode()
            new.writestr(info.filename, data)


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        numbers = Path(tmp) / "facts.json"
        numbers.write_text(json.dumps(facts(tmp)))
        subprocess.run(["node", str(Path(__file__).with_name("briefing.cjs")), str(numbers), str(OUT)], check=True, timeout=120)
    colours(OUT)
    steady(OUT)
    print(OUT.name, OUT.stat().st_size)


if __name__ == "__main__":
    main()
