"""What work in audit analytics and AI asks for, and where each part can be seen. No company is named: the list fits many of them."""

import json

from audit.paths import DATA

from .shell import code, load, n, page, usd

A = lambda href, text: f'<a href="{href}">{text}</a>'


def groups(r, ai):
    i, p = r["invoices"], r["purchases"]
    twice = i["paid_twice"]
    pair = twice["biggest_pair"]
    low, mid, high = (next(x["money"] for x in r["exposure"]["levels"] if x["id"] == k) for k in ("above_year", "above_month", "repeated"))
    return [
        ("Plan and deliver audit analytics", [
            ("Develop analytics together with audit teams", "Each test starts with one sentence that an auditor would sign: what should be true. Rule, limits and false alarms follow, in plain words.", [A("/tests", "Fifteen tests")]),
            ("Choose what comes first by risk, ready data and value", "Eighteen ideas for a telecom group. Move three sliders and the plan for the next weeks is written again.", [A("/plan", "Plan")]),
            ("Turn an audit goal into data, criteria and steps", "For each test: goal, fields it needs, rule, what it cannot see, and what to ask for.", [A("/tests#paid_twice", "Example"), code("sql", "all SQL files")]),
            ("Extract, transform and reconcile data before testing", f"{n(i['lines'])} invoice lines, equal to the count and the sum of the publisher, to the cent. A second system was compared with the first.", [A("/evidence", "Evidence"), code("audit/control.py", "the check")]),
            ("Reproducible work in SQL and Python", "Seven commands repeat everything. The same SQL files run on a server and in your browser, with the same result.", [A("/tests", "Run a test"), code("audit", "Python")]),
            ("Test everything instead of a sample", f"All {n(i['lines'])} lines, drawn on one sheet. A sample of 25 almost always misses the {n(twice['by_status']['open']['n'])} open ones.", [A("/", "Start page")]),
            ("Trends, unusual patterns and weak controls", "Two pictures of the same control: the first one blames the wrong years, the second one is fair. Twelve more tests look for unusual amounts, days and numbers in any list.", [A("/#trend", "The trend"), A("/report#control", "dashboard"), A("/your-file", "any list")]),
            ("Check exceptions and false alarms, never call them findings", f"Five rules cleared {n(next(t['explained'] for t in r['tests'] if t['id'] == 'paid_twice'))} lines that a record explains, so nobody has to ask about them. A sixth rule was tried and thrown out.", [A("/#rules", "Switch the rules off"), A("/review", "Review desk")]),
            ("Dashboards for the people in charge", "Risk patterns, audit coverage, exceptions and action status, each with a text that rewrites itself.", [A("/report", "Dashboard"), A("/files/briefing.pptx", "slides for the board")]),
            ("Continuous auditing with approved tests, limits and a schedule", "A monthly job with five approved tests and written alarm limits. It stops if a file is not complete, and it reports to a person.", [A("/evidence#monthly", "Monthly run")]),
            ("Lineage, versions and evidence for an independent review", "Every number leads back to one file, every file has a fingerprint, and you can check it in the browser.", [A("/evidence", "Check a file"), A("/files/working-papers.xlsx", "working papers")]),
            ("Put a value on the exposure, with written assumptions", f"The same lines under three assumptions: {usd(low)}, {usd(mid)} or {usd(high)}.", [A("/#levels", "Three assumptions"), code("sql/30_exposure.sql", "SQL")]),
            ("Escalate limits of the data and large exceptions", f"One supplier with {usd(pair['money'])} goes to the head of audit on the same day. Six limits of the data have a named owner.", [A("/evidence", "Who hears about it")]),
            ("Keep evidence under access control", "Names are replaced by codes. Rules say what is kept, where, how long and for whom. The page for your own file may only talk to its own address, so nothing can leave it.", [code("audit/codes.py", "Codes"), A("/evidence#kept", "what is kept"), A("/your-file", "the proof")]),
        ]),
        ("Develop AI and keep it under control", [
            ("Try AI for planning, documents and reports", f"Three pilots: choose what to check first, read {ai['read']['summary']['reports']} audit reports, and draft {ai['draft']['drafts']} letters.", [A("/ai", "AI pilots")]),
            ("Test accuracy, fairness and reliability before use", "Limits were written first. Two of three pilots were refused, one of them for less than one point.", [A("/ai", "Limits and results"), code("ai/limits.json", "the limits")]),
            ("Approved environments and safe data", "A small open model runs on an ordinary computer, without an outside service. No document is sent out.", [code("ai/read.py", "The model"), A("/ai", "controls")]),
            ("Write down limits and watch the model after approval", "Reading every letter showed two kinds that no check had stopped. They stay switched off, and four rules say when the rest is.", [A("/ai", "When it is switched off")]),
        ]),
        ("Support every audit", [
            ("Data and dashboards for all parts of the business", "Invoices of a public fund, purchases of a large company, and any payment list that you bring.", [A("/report#purchases", "Purchases"), A("/your-file", "Your own file")]),
            ("Analysis and reports for audit teams", "The report, the slides, the working papers and fifty letters are written from one file of results, so they always agree.", [A("/downloads", "All documents")]),
            ("Investigations and reviews across companies", "The invented list of a group in six countries shows where the odd lines sit. Evidence keeps its line number and its source.", [A("/your-file", "Six countries")]),
            ("Audits of data and AI controls", "Rights that do not fit together, accounts that act day and night, and AI tools without an owner.", [A("/tests#one_account_orders_and_receives", "Shared account"), A("/plan", "ideas")]),
            ("Help teams in other companies of the group", "Twelve tests that read CSV or Excel in any language, with day or month first, and with a Friday and Saturday weekend.", [A("/your-file", "Try it")]),
        ]),
        ("Work with people", [
            ("Train and coach auditors", "Six lessons with decisions and a first SQL test, and a plan for one session.", [A("/training", "Training")]),
            ("Keep tests, guidance and examples ready for reuse", "One file for each test, a list of eight questions to print, and an example with 99 planted problems.", [code("sql/your-file", "Tests"), A("/training#eight", "eight questions")]),
            ("Explain it to people who do not work with data", "Every page begins with one sentence. The technical part opens on a click.", [A("/files/audit-report.pdf", "Report"), A("/files/briefing.pptx", "slides")]),
            ("Documentation that others can follow", "Each test begins with its question, its rule and its limits in plain words. A fresh computer repeats all results, digit by digit.", [code("README.md", "Guide"), code("sql/invoices/too_late.sql", "a test")]),
            ("Follow new tools and judge them for audit work", "Two new language models were compared on the same 40 reports before one was chosen. Three visuals were built where no good one existed.", [A("/ai", "The comparison"), A("/nusabi", "the visuals")]),
            ("Work with IT, owners of data and security", "Each action has an owner and a first step, and each limit of the data has somebody who must hear about it.", [A("/report#actions", "Twelve actions")]),
        ]),
        ("Tools", [
            ("SQL", "Window functions, groups of equal lines, as-of joins, medians, and tests that a colleague can read.", [code("sql/invoices/paid_twice.sql", "The main test")]),
            ("Python", "Fetching, reconciling, testing, scoring, writing reports and building this site.", [code("audit", "audit"), code("ai", "ai"), code("tests", "tests")]),
            ("Power BI", "A project with the same tables, DAX formulas and pages as the live dashboard.", [code("powerbi", "The project")]),
            ("My own version of Power BI", "NusaBI, built by me. Three new visuals were made for this project.", [A("/nusabi", "NusaBI")]),
            ("Machine learning and generative AI", "Gradient boosting on 2.5 million decisions, and two small language models compared on the same reports.", [code("ai/rank.py", "Ranking"), code("ai/draft.py", "drafting")]),
            ("Large files and company systems", f"{p['steps'] / 1e6:.1f} million steps from the purchasing system of a large company and {i['lines'] / 1e6:.1f} million telecom invoice lines, in minutes on one computer.", [code("audit/purchases.py", "Purchases")]),
            ("Excel and PowerPoint", "Working papers with formulas that add up again, and six slides with notes.", [A("/files/working-papers.xlsx", "Workbook"), A("/files/briefing.pptx", "slides")]),
        ]),
    ]  # fmt: skip


def main():
    r = load("results")
    ai = {k: json.loads((DATA / "ai" / f"{k}.json").read_text()) for k in ("read", "draft")}
    parts, count = "", 0
    for name, rows in groups(r, ai):
        count += len(rows)
        body = "".join(f"<tr><td><b>{a}</b></td><td>{b}</td><td>{', '.join(c)}</td></tr>" for a, b, c in rows)
        parts += f'<section class="tight"><div class="wrap split late"><div class="head"><h2>{name}</h2></div><div class="scroll"><table class="bars folds proof"><thead><tr><th scope="col">What is asked</th><th scope="col">What I did</th><th scope="col">See for yourself</th></tr></thead><tbody>{body}</tbody></table></div></div></section>'
    body = f"""
<section class="pagehead"><div class="wrap"><h1>What the work asks for, and where to see it</h1>
<p class="lead">On the left stands what audit departments ask for when they look for somebody for data and AI. On the right stands a link, because a claim without one is only a claim. {count} lines, {count} links or more.</p></div></section>
{parts}
<section><div class="wrap split">
<div class="head"><h2>Who built this</h2></div>
<div><p>I am Amrin Barata, a statistician with more than ten years at Statistics Indonesia, where I work with surveys, data quality and economic studies. I am also a full-time master's student in artificial intelligence at Universitas Syiah Kuala.</p>
<p>My daily work has the same core as an audit: is the file complete, does the number hold, and can somebody else repeat it?</p></div></div></section>

<section><div class="wrap split">
<div class="head"><h2>What this does not show</h2></div>
<ul class="list">
<li><div><h3>Work inside an audit department</h3><p>This is a project of my own. It follows the way auditors work: goals, evidence, exceptions, and the difference between a question and a finding.</p></div></li>
<li><div><h3>Certificates</h3><p>This page shows work, not papers. No certificate such as CISA or CIA is claimed here.</p></div></li>
<li><div><h3>Private systems</h3><p>Everything here is public data. In a company there are access requests, confidential files and people to talk to, and none of that can be shown on a public page.</p></div></li>
<li><div><h3>Answers from the other side</h3><p>Nobody at the fund, the suppliers or the company was asked. So every open line is a question, and none is a finding.</p></div></li>
<li><div><h3>How it was made</h3><p>I set the goal and the requirements, and I worked with an AI coding assistant. I am responsible for every number on these pages.</p></div></li>
</ul></div></section>
"""
    page(
        "skills",
        "Skills: what audit analytics and AI work asks for, and the proof",
        f"Planning, full-population tests, dashboards, continuous auditing, AI pilots with limits, training, SQL, Python and Power BI. {count} skills, each with a link to the work.",
        body,
        "/skills",
    )
    print(count, "skills")


if __name__ == "__main__":
    main()
