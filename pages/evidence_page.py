"""Where every number comes from: complete files, two systems that agree, tests with a known quality, limits, and a file check for visitors."""

import json

from audit.paths import EVIDENCE

from .shell import code, load, n, page, pct, table, usd


def main():
    r, c = load("results"), load("control")
    i, sys_, tests = r["invoices"], r["systems"], {t["id"]: t for t in r["tests"]}
    files = json.loads((EVIDENCE / "files.json").read_text())
    names = {"invoices": ("Invoice lines", "https://opendata.usac.org/d/jpiu-tj8h"), "agreements": ("Agreements", "https://opendata.usac.org/d/qdmp-ygft")}
    complete = [
        (
            f'<a href="{url}">{t}</a>',
            n(c[k]["publisher"]["rows"]),
            n(c[k]["here"]["rows"]),
            f"US${float(c[k]['publisher']['sum']):,.2f}",
            '<span class="tag stop">equal</span>' if c[k]["equal"] else '<span class="tag ask">different</span>',
        )
        for k, (t, url) in names.items()
    ]
    complete.append(
        (
            '<a href="https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1">Purchase records</a>',
            "one file",
            "one file",
            "fingerprint of the publisher",
            '<span class="tag stop">equal</span>' if c["purchases"]["equal"] else '<span class="tag ask">different</span>',
        )
    )
    path = [
        ("The publisher is asked first", "How many lines do you have, and what is the sum? Only then does the download start.", code("audit/fetch.py")),
        ("The files are compared", "Count and sum are worked out again from the files on disk. If one cent is missing, nothing is tested.", code("audit/control.py")),
        ("The tests run", "Seven tests on invoices and eight on purchases, each in one SQL file with its question, rule and limits.", code("sql")),
        ("The results are written once", "Every page, dashboard, letter and file takes its numbers from the same small file.", code("data/results.json")),
        ("Everything is compared again", "Automatic checks open the finished pages, the workbook, the slides and both dashboards, and compare them with that file.", code("tests")),
    ]
    quality = []
    for k, words in (
        ("paid_twice", "Paid twice"),
        ("too_late", "Too late"),
        ("cost_times_discount", "Wrong sum"),
        ("future_date", "Date in the future"),
        ("outside_year", "Outside the funding year"),
        ("other_supplier", "Another supplier"),
    ):
        t = tests[k]
        quality.append((f'<a href="/tests#{k}">{words}</a>', n(t["found"]), pct(t["agreement"]), pct(t["recall"]), '<span class="tag stop">in use</span>' if t["monthly"] else '<span class="tag ask">not approved</span>'))
    unknown = i["paid_twice"]["by_status"]["cannot be checked"]
    limits = [
        (
            "One customer with one supplier holds more than half of the open money",
            f"{usd(i['paid_twice']['biggest_pair']['money'])} on {n(i['paid_twice']['biggest_pair']['lines'])} lines",
            "Head of audit, on the same day",
        ),
        ("The approval file shows only the state of today", f"{n(i['nothing_approved']['requests'])} requests were paid and have no approval any more. The file does not say when or why.", "Programme office"),
        ("Agreements before 2016 are not on file", f"{n(unknown['n'])} repeated lines with {usd(unknown['money'])} cannot be checked", "Owner of the approval system"),
        ("Many lines have no discount rate", f"{n(i['no_discount'])} lines cannot be tested for wrong sums", "Owner of the invoice system"),
        ("Some dates are impossible", f"{n(i['dates']['impossible'])} invoice lines name a month in a year such as {int(i['dates']['earliest'][:4])} or {int(i['dates']['latest'][:4])}", "Owner of the invoice system"),
        ("Only public records were used", "No invoice, contract or letter was read, and nobody was asked. So nothing here is a finding.", "Every reader of this site"),
        ("The purchase amounts are not real euros", "The publisher multiplied all of them by one secret number. Only the proportions are right.", "Every reader of this site"),
    ]
    keep = [
        ("Raw files", "On the computer that runs the tests, never on this site", "Until the next run has been compared", "The analyst"),
        ("Coded lines", "This site, with running numbers instead of names", "As long as the site exists", "Everybody"),
        ("The list that turns a code back into a name", "Not published. It is made again when it is needed", "Never stored", "The analyst, for a named reason"),
        ("Tests, results and their history", code("commits/main", "GitHub").replace("/blob/main/commits/main", "/commits/main"), "For good, with every change", "Everybody who may see the repository"),
        ("Decisions on the review desk", "The device of the person who decides", "Until that person deletes them", "That person"),
    ]
    from audit.monthly import LIMITS, named

    last = load("monthly")["months"]
    each, weak = sum(x["new"] for x in last) / len(last), [x for x in last if x["repeats"] >= LIMITS["enough_to_judge"] and x["share"] < LIMITS["share_stopped"]]
    listed = [named(x["month"]) for x in weak]
    weak_text = (
        f"In {' and '.join([', '.join(listed[:-1]), listed[-1]] if len(listed) > 1 else listed)} the reviewer stopped less than {pct(LIMITS['share_stopped'])} of the unexplained repeats."
        if listed
        else "In no month did the reviewer fall below the limit."
    )
    replay = [(f'<b class="nb">{named(x["month"])}</b>', n(x["lines"]), f'<b class="asktext">{pct(x["share"])}</b>' if x in weak else pct(x["share"]), n(x["new"]), usd(x["money"]), n(len(x["calls"]))) for x in last]
    low, high = LIMITS["volume"]
    watched = [
        ("Lines that repeat a paid line", "there is any new one without an explanation"),
        ("Repeats that the reviewer stops", f"the share falls below {pct(LIMITS['share_stopped'])} in a month with at least {LIMITS['enough_to_judge']} unexplained repeats"),
        ("Payments above cost × discount", f"they are more than US${LIMITS['wrong_sum']} together in a month"),
        ("Payments after the last day for invoices", f"there are more than {LIMITS['late_lines']} in a month"),
        ("Lines without the fields that a test needs", f"their share grows by more than {LIMITS['missing_points'] * 100:.0f} points"),
        ("Number of lines of the month", "it is less than half or more than twice the usual number" if (low, high) == (0.5, 2.0) else f"it is below {low} or above {high} times the usual number"),
    ]
    years = "".join(f'<option value="{f["year"]}"{" selected" if f["year"] == "2025" else ""}>{"before 2017" if f["year"].startswith("before") else f["year"]}, {f["bytes"] / 1e6:.1f} MB</option>' for f in files)
    body = f"""
<section class="pagehead"><div class="wrap"><h1>Every number can be counted again</h1>
<p class="lead">An audit result is only as good as the way back to its source. This page shows that way: complete files, tests with a known quality, and everything that the data cannot say.</p></div></section>

<section class="tight"><div class="wrap split">
<div class="head"><h2>Is the file complete?</h2><p>The publisher counts the lines and adds up the money. The same is done with the files on disk, and both are compared before anything is tested.</p></div>
<div>{table(("File", "Lines at the publisher", "Lines here", "Sum at the publisher", "Sum here"), complete, right=(1, 2, 3))}
<p class="note" style="margin-top:16px">Compared on {int(c["checked"][8:10])} December 2026. It is not a formality: another file of the same publisher ended after 561,406 of 1,056,433 lines, without any error message.</p></div></div></section>

<section><div class="wrap split">
<div class="head"><h2>From the source to this page</h2></div>
<ol class="list six">{"".join(f"<li><div><h3>{k}. {a}</h3><p>{b} {link}</p></div></li>" for k, (a, b, link) in enumerate(path, 1))}</ol></div></section>

<section><div class="wrap split">
<div class="head"><h2>Do two systems agree?</h2></div>
<div><div class="says"><p class="main-point">{pct(sys_["equal"]["n"] / (sys_["equal"]["n"] + sys_["different"]["n"]), 1)} of the requests agree to the cent.</p>
<p>The invoices and the approvals live in two systems. For {n(sys_["equal"]["n"])} requests both hold the same amount paid, {usd(sys_["equal"]["invoices"])} together.</p>
<p>For {n(sys_["different"]["n"])} requests they differ, by {usd(sys_["different"]["apart"])}. In {n(sys_["invoices_higher"])} of these the invoices say more. The approvals already count money that came back, and the invoices do not. That is why a repeated payment is never judged from one system alone.</p></div></div></div></section>

<section><div class="wrap split">
<div class="head"><h2>How good is each test?</h2><p>The official reviewer decided on every line and wrote down a reason. So the tests can be measured.</p></div>
<div>{table(("Test", "Lines found", "Of these, refused or reduced by the reviewer", "Of the reviewer's own cases, found by the test", "Decision"), quality, right=(1, 2, 3), cls="folds named")}
<p class="note" style="margin-top:16px">The two tests at the end point at too many good lines. They were tried, and they are not used.</p></div></div></section>

<section><div class="wrap split">
<div class="head"><h2>Check a file yourself</h2><p>Each file has a fingerprint, a number that changes if a single character changes. Your browser works it out again, counts the lines, adds up the money, and compares all three with the published list.</p></div>
<div><div class="row"><label for="ev-year">Funding year</label><select id="ev-year">{years}</select><button type="button" class="main" id="ev-run">Check this file</button></div>
<div id="ev-out" style="margin-top:22px" aria-live="polite"></div></div></div></section>

<section><div class="wrap split">
<div class="head"><h2>What the data cannot say, and who has to know</h2></div>
<div>{table(("What is wrong", "What it means", "Who hears about it"), [(f"<b>{a}</b>", b, x) for a, b, x in limits], cls="folds named")}</div></div></section>

<section id="monthly"><div class="wrap split">
<div class="head"><h2>The monthly run</h2><span class="stamp wait-for">Built, waits for a yes</span></div>
<div><p>One job fetches the newest file, compares it with the publisher, runs the {("no", "one", "two", "three", "four", "five", "six", "seven")[len(r["monthly"])]} approved tests on every line, and compares the result with the last one that a person accepted. Then it writes a short report: new questions, questions that disappeared, and the weak points of the month.</p>
<p>It changes nothing by itself. It sends no letter, and it does not touch this site. If one line or one cent is missing, it stops and says so.</p>
{table(("What is watched", "A person is called if"), watched)}
<p style="margin-top:20px">{code(".github/workflows/monthly.yml", "The job")} and {code("audit/monthly.py", "the comparison")} are in the repository. The schedule is switched off until a person has agreed to these rules and limits.</p></div></div>
<div class="wrap split" style="margin-top:var(--space)">
<div class="head"><h3>What it would have said in the last twelve months</h3><p class="quiet">With the records of today. In the month itself some of the money had not come back yet, so the list would have been a little longer.</p></div>
<div><div class="says"><p class="main-point">About {each:.0f} lines a month would have reached a person.</p><p>{weak_text} So the run is small enough for one person, and it finds a weak month while it can still be repaired.</p></div>
<div style="margin-top:22px">{table(("Month", "Lines received", "Unexplained repeats stopped by the reviewer", "New questions", "Amount", "Reasons to call"), replay, right=(1, 2, 3, 4, 5))}</div></div></div></section>

<section id="kept"><div class="wrap split">
<div class="head"><h2>What is kept, where, and who can see it</h2></div>
<div>{table(("What", "Where", "How long", "Who"), [(f"<b>{a}</b>", b, x, d) for a, b, x, d in keep], cls="folds named")}
<p class="note" style="margin-top:16px">These are the rules for public data. Internal data needs more: a protected server, access by name, a log of every access, and a date on which it is deleted.</p></div></div></section>

<section><div class="wrap split">
<div class="head"><h2>Do it all again</h2><p>Seven commands, about forty minutes, 5 GB of free space.</p></div>
<div><pre tabindex="0"><code>git clone https://github.com/barata90/every-line-checked
cd every-line-checked &amp;&amp; pip install -e .
python -m audit.fetch        # the public files
python -m audit.control      # complete to the cent?
python -m audit.invoices     # seven tests on every invoice line
python -m audit.purchases    # eight tests on every purchase line
python -m audit.results      # all published numbers</code></pre></div></div></section>
"""
    page(
        "evidence",
        "Evidence: every number can be counted again",
        "Complete files, two systems compared, the measured quality of each test, a file check in your browser, data limits, the monthly run, and seven commands to repeat everything.",
        body,
        "/evidence",
        ["evidence"],
    )


if __name__ == "__main__":
    main()
