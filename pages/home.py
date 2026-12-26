"""The front page: the whole file on one sheet, then what is left of it, then why."""

import json

from audit.paths import DATA

from .shell import code, eur, load, n, page, pct, pic, usd

DO = "data-do"


def ledger(r):
    i, twice = r["invoices"], r["invoices"]["paid_twice"]
    by = twice["by_status"]
    rows = [
        (n(i["lines"]), f"invoice lines, for {usd(i['paid'])} of payments. All of them were read."),
        (n(twice["found"]), "lines repeat an earlier line: same request, same supplier, same date and same amount."),
        (n(by["stopped"]["n"]), "of those were refused by the reviewer of the fund. The control worked."),
        (n(twice["paid_again"]["n"]), f"were paid again, {usd(twice['paid_again']['money'])} in total."),
        (n(by["explained"]["n"] + by["returned"]["n"]), "of those are fine. A record explains them, or the money has already come back."),
        (n(by["cannot be checked"]["n"]), "cannot be checked, because no agreement is on file. That is written down, not hidden."),
        (n(by["open"]["n"]), f"are left, worth {usd(by['open']['money'])}. They belong to {n(by['open']['requests'])} funding requests."),
    ]
    body = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in rows)
    last = f'<tr class="last"><td>50</td><td><b>requests hold {pct(twice["top50"]["share"])} of that money.</b> That is the list a team can start with on Monday.</td></tr>'
    return f'<div class="scroll"><table class="bars ledger"><tbody>{body}{last}</tbody></table></div>'


def others(r):
    """What the other approved tests leave open, in one sentence."""
    words = {"too_late": "{} payments after the last day for invoices ({})", "cost_times_discount": "{} sums above cost times discount ({})", "above_agreement": "{} requests with more paid than is approved today ({})"}
    parts = [words[t["id"]].format(n(t["open"]), usd(t["open_amount"])) for k in words for t in r["tests"] if t["id"] == k]
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def switches(r):
    tested = {e["rule"]: e for e in r["explanations"]}
    names = [
        ("The money already came back", None),
        ("Several equal lines stand on one invoice", "Several equal lines on one invoice"),
        ("The total for the month stays within the agreement", "Within the agreed cost of that period"),
        ("Each line pays for several months of the agreed year", "Each line covers several months of the agreed year"),
        ("The total stays within the agreed one-time cost", "Within the agreed one-time cost"),
    ]
    out = []
    for text, key in names:
        proof = (
            f"Tried on {n(tested[key]['tried_on'])} repeats that the reviewer had refused: it would have cleared {pct(tested[key]['share'])} of them."
            if key
            else "Seen by comparing two systems that hold the same payments."
        )
        out.append(f'<label><input type="checkbox" checked><span>{text}<small>{proof}</small></span><output></output></label>')
    bad = tested["No more payments than months"]
    note = f"A sixth rule was tried and thrown out: “no more payments than months”. It would have cleared {pct(bad['share'])} of the repeats that the reviewer had refused. The limit was 25%, set before the test."
    return f'<div class="switches" id="rules">{"".join(out)}</div><p class="note" style="margin-top:14px">{note}</p>'


def levels(r):
    top = r["exposure"]["levels"][0]["money"]
    return "".join(
        f'<label><input type="radio" name="level" value="{x["id"]}"{" checked" if x["id"] == "above_month" else ""}><span>{x["assumption"]}</span><b class="num">{usd(x["money"])}</b><i style="width:{max(0.6, x["money"] / top * 100):.1f}%"></i></label>'
        for x in r["exposure"]["levels"]
    )


def pilots():
    v = json.loads((DATA / "ai" / "verdicts.json").read_text())
    words = {
        "rank": (
            "A model that ranks the lines by risk, so that a small team checks the right ones first.",
            "It finds almost four times as many refused lines as “largest first”, but in its weakest month it found 29.2% of the money and the limit was 30%.",
        ),
        "read": ("A small language model reads audit reports and copies the number of findings and the amounts. It runs without any outside service.", ""),
        "draft": ("The same model writes the first draft of a letter with a question.", ""),
    }
    out = []
    for key, x in v.items():
        some = f" for {len(x['allowed'])} of {len(x['allowed']) + len(x['not_allowed'])} kinds" if x.get("not_allowed") else ""
        stamp = f'<span class="stamp yes">Approved{some}, with a person</span>' if x["approved"] else '<span class="stamp no">Not approved</span>' if x["run"] else '<span class="stamp wait-for">Test is running</span>'
        met = sum(bool(a["passed"]) for a in x["limits"])
        why = words[key][1] or said(key)
        out.append(f"<div><h3>{x['name']}</h3><p>{words[key][0]}</p>{stamp}<p class='small'>{met} of {len(x['limits'])} limits met. {why}</p></div>")
    return f'<div class="pilots">{"".join(out)}</div>'


def said(key):
    f = DATA / "ai" / f"{key}.json"
    return json.loads(f.read_text()).get("sentence", "") if f.exists() else ""


def main():
    r, plan = load("results"), load("actions")
    i, p = r["invoices"], r["purchases"]
    by, pair, left = i["paid_twice"]["by_status"], i["paid_twice"]["biggest_pair"], plan["time_left"]
    home = json.loads((DATA.parent / "site" / "public" / "data" / "home.json").read_text())
    wait = home["waiting"]["median"] / 365.25
    buy = {t["id"]: t for t in p["tests"]}
    body = f"""
<section class="wall"><div class="wrap">
<h1>Most audits check a sample. <br>This one checks every line.</h1>
<div class="intro"><p class="lead">This sheet holds {n(i["lines"])} real invoice lines of a telecom fund, in the order they arrived. {usd(i["paid"])} was paid on them. Try both ways.</p>
<div class="row"><button type="button" class="main" {DO}="check">Check every line</button><button type="button" {DO}="sample">Take a sample of 25</button></div></div>
</div>
<div class="sheet" id="sheet" data-result="{n(by["open"]["n"])} of {n(i["lines"])} lines need a question.">
<span class="holes left" aria-hidden="true"></span><span class="holes right" aria-hidden="true"></span>
<div class="paper"><canvas role="img" aria-label="All {n(i["lines"])} invoice lines as dots in order of arrival. The result stands in words below the sheet." style="aspect-ratio:3.2"></canvas><div class="years" aria-hidden="true"></div><div class="wait"><p>Loading {n(i["lines"])} lines</p></div><div class="lens" id="lens" hidden><canvas></canvas><p></p></div></div>
</div>
<div class="wrap under">
<div class="says" id="wall-says" aria-live="polite"><p class="main-point">{n(by["open"]["n"])} of {n(i["lines"])} lines need a question.</p></div>
<div><div class="row"><button type="button" {DO}="thousand">Take 1,000 samples</button><button type="button" class="plain" {DO}="clear">Start again</button></div>
<ul class="key" id="wall-key" hidden style="margin-top:18px"><li class="tag stop">refused or reduced</li><li class="tag known">explained</li><li class="tag blind">cannot be checked</li><li class="tag ask">question to ask</li></ul></div>
</div></section>

<section><div class="wrap split">
<div class="head"><h2>Three decisions for the people in charge</h2><p class="quiet">Everything else on this page explains why these three come first.</p></div>
<ol class="list">
<li><div><h3>Send three letters to one supplier</h3><p>{n(pair["lines"])} repeated lines in {pair["requests"]} requests of one supplier hold {pct(pair["share"])} of the open money.</p></div><b class="num">{usd(pair["money"])}</b></li>
<li><div><h3>Ask about funding year {left["next"]["year"]} before 30 June {left["next"]["aim"][:4]}</h3><p>The regulator aims to finish its inquiries within five years after the service ended. For {n(left["next"]["requests"])} requests that day is near. For {usd(left["passed"]["money"])} it has already passed.</p></div><b class="num">{usd(left["next"]["money"])}</b></li>
<li><div><h3>Run the check every month</h3><p>Half of the open questions have waited longer than {wait:.1f} years. A monthly run would have raised them within 31 days of the payment. <a href="/evidence#monthly">The monthly run is built</a> and waits for a yes.</p></div><b class="num">31 days</b></li>
</ol></div></section>

<section><div class="wrap split late">
<div class="head"><h2>From {i["lines"] / 1e6:.1f} million lines to 50 letters</h2><p>A test with too many false alarms is soon ignored. So most of the work went into the lines that are fine.</p><p class="quiet">The full text of the test is {code("sql/invoices/paid_twice.sql", "one readable SQL file")}.</p></div>
<div>{ledger(r)}
<p class="note" style="margin-top:20px">This is the main test. Four more are in use. Three of them leave their own questions: {others(r)}. The fourth looks for bills from the future, and the reviewer stopped all {n(next(t["found"] for t in r["tests"] if t["id"] == "future_date"))} of them. A line can stand in more than one test, so these amounts must not be added up. <a href="/tests">All tests with their results</a></p></div>
</div>
<div class="wrap split" style="margin-top:var(--space)">
<div><h3>Switch the rules off and see what happens</h3><p style="margin:10px 0 20px">Five rules clear a repeated line without asking anybody. Each one was itself tested first.</p>{switches(r)}</div>
<div><p class="big" id="rules-lines">{n(by["open"]["n"])}</p><p id="rules-money">lines to ask about, worth {usd(by["open"]["money"])}</p>
<div style="margin:26px 0"><label for="minutes">Time to look into one line: <span id="minutes-now">20 minutes</span></label><input type="range" id="minutes" min="5" max="60" step="5" value="20"></div>
<div class="says" id="rules-says" aria-live="polite"></div></div>
</div></section>

<section><div class="wrap split late">
<div class="head"><h2>Would you ask?</h2><p>Five real cases from the file. They look alike at first. Decide, and then see what the records say.</p><div class="steps" id="case-steps"></div></div>
<div><div class="case" id="case"></div><div class="says" id="case-end" hidden style="margin-top:26px"></div></div>
</div></section>

<section><div class="wrap split late">
<div class="head"><h2>How much could be lost? It depends on one assumption.</h2><p>A repeated line is not always a loss. So the amount is counted three times, each time with a different assumption, and all three are written down.</p></div>
<div><div class="choices" role="radiogroup" aria-label="Assumption" id="levels">{levels(r)}</div>
<div class="says" id="levels-says" aria-live="polite" style="margin-top:22px"></div>
<div class="scroll" style="margin-top:30px"><table class="bars folds" id="patterns"><caption>What kind of question is it?</caption><thead><tr><th scope="col">What the records show</th><th scope="col" class="r">Requests</th><th scope="col" class="r">Amount</th></tr></thead><tbody></tbody></table></div></div>
</div></section>

<section><div class="wrap split">
<div><div class="head"><h2>Is the review getting worse? Look twice.</h2></div>
<div class="row" style="margin:26px 0 22px"><button type="button" data-trend="all">Count all repeats</button><button type="button" data-trend="fair">Only the unexplained ones</button></div>
<div class="says" id="trend-says" aria-live="polite"></div></div>
<figure><div class="chart" id="trend"></div><figcaption>Share of repeated invoice lines that the reviewer stopped, by the year in which the line arrived.</figcaption></figure>
</div></section>

<section><div class="wrap">
<div class="head wide"><h2>The same method on the purchases of a large company</h2><p class="lead">{n(p["lines"])} purchase lines and {p["steps"] / 1e6:.1f} million recorded steps, straight from a real company system. {n(p["any_question"]["lines"])} lines have at least one open question.</p></div>
<div class="wide-map"><a href="/report#purchases" aria-label="Open the process map in the dashboard">{pic("purchases.webp", "Process map: orders, deliveries, invoices and payments, with two paths in pink that need a question")}</a></div>
<ol class="list beside">
<li><div><h3>One account orders and receives</h3><p>The account {p["one_account"]["account"]} did both on {n(p["one_account"]["lines"])} lines. It also works at night and at weekends, so people or programs may share it.</p></div><b class="num">{eur(p["one_account"]["value"])}</b></li>
<li><div><h3>One person records and releases</h3><p>{n(p["one_person"]["lines"])} invoices were recorded and released by the same person, half of them within {p["one_person"]["minutes"]:.0f} minutes.</p></div><b class="num">{eur(p["one_person"]["value"])}</b></li>
<li><div><h3>The order comes after the invoice</h3><p>On {n(buy["order_after_invoice"]["found"])} lines nobody had approved the purchase when the bill was written.</p></div><b class="num">{eur(buy["order_after_invoice"]["value"])}</b></li>
</ol>
<p class="note" style="margin-top:20px">The publisher of this file hid all names and multiplied all amounts by one secret number. The proportions are real, the euros are not.</p>
</div></section>

<section><div class="wrap">
<div class="head wide"><h2>Three uses of AI. Each had to pass limits written before its test.</h2></div>
{pilots()}
<p style="margin-top:26px"><a href="/ai">See the limits, the results and where the models went wrong</a></p>
</div></section>

<section><div class="wrap split">
<div class="head"><h2>The dashboard runs on a tool that I built myself</h2><p>NusaBI is my own version of Power BI. It has tables and relationships, formulas close to DAX, charts that filter each other, and an editor. It runs in the browser and sends no data anywhere.</p><p>For this project I built three new visuals: dots that never hide a small group, a map of a process, and a text that rewrites itself with every click.</p><div class="row" style="margin-top:8px"><a class="button main" href="/report">Open the dashboard</a><a class="button" href="/nusabi">About NusaBI</a></div></div>
<a href="/report">{pic("dashboard.webp", "The dashboard in NusaBI: key figures, one dot for every 2,000 lines, and a map of the states")}</a>
</div></section>

<section><div class="wrap split">
<div class="head"><h2>Take it with you</h2><p>The same numbers for three kinds of readers. A test compares all of them with the results before anything is published.</p></div>
<ul class="list">
<li><div><h3><a href="/files/audit-report.pdf">Report for an audit committee</a></h3><p>PDF, four pages. The questions, the money, the limits and the twelve actions.</p></div></li>
<li><div><h3><a href="/files/working-papers.xlsx">Working papers</a></h3><p>Excel, with formulas that add up the evidence again.</p></div></li>
<li><div><h3><a href="/files/briefing.pptx">Briefing for the board</a></h3><p>PowerPoint, six slides with notes for the speaker.</p></div></li>
<li><div><h3><a href="/downloads">Everything else</a></h3><p>The Power BI project, the SQL files, the coded evidence and the letters.</p></div></li>
</ul></div></section>
"""
    page(
        "index",
        "Every Line Checked: audit analytics on 3.3 million real invoice lines",
        f"{n(i['lines'])} real invoice lines, every one checked. {n(by['open']['n'])} need a question. With a live dashboard, tests that you can run yourself, and three AI pilots with limits.",
        body,
        "/",
        ["home"],
    )


if __name__ == "__main__":
    main()
