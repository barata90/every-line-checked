"""Everything to take away, sorted by who needs it, with size and fingerprint."""

import json

from audit.paths import SITE

from .shell import code, load, n, page, pic, table, usd


def main():
    r = load("results")
    files = json.loads((SITE / "data" / "hashes.json").read_text())
    by = r["invoices"]["paid_twice"]["by_status"]["open"]

    def size(name):
        b = files[name]["bytes"]
        return f"{b / 1e6:.1f} MB" if b >= 1e6 else f"{b / 1e3:,.0f} KB"

    link = lambda name, text: f'<a href="/{name}" download>{text}</a>'
    papers = [
        (
            "files/audit-report.pdf",
            "doc-report.webp",
            "The first page of the report: 2,796 of 3,258,830 invoice lines need a question",
            "Report for an audit committee",
            "PDF, four pages",
            "The questions, the money under three assumptions, the limits, and twelve actions with an owner. Made to be read in ten minutes.",
        ),
        (
            "files/briefing.pptx",
            "doc-slides.webp",
            "Third slide: fifty requests hold 84% of the open money, with two bar charts",
            "Briefing for the board",
            "PowerPoint, six slides",
            "One message on each slide, charts that you can edit, and notes with what to say and how to answer the obvious question.",
        ),
        (
            "files/working-papers.xlsx",
            "doc-workbook.webp",
            "The sheet about the possible loss: three assumptions, one yellow cell to choose, and a chart",
            "Working papers",
            "Excel, ten sheets",
            f"All {n(by['n'])} open lines, and formulas that add them up again in two ways. Choose another assumption in the yellow cell, and the summary follows.",
        ),
    ]
    papers = "".join(
        f'<figure><a href="/{f}" download>{pic(img, alt)}</a><figcaption><h3>{link(f, title)}</h3><p class="small">{kind}, {size(f)}</p><p>{text}</p></figcaption></figure>' for f, img, alt, title, kind, text in papers
    )
    rest = [
        ("files/draft-letters.docx", "Fifty draft letters", "Word. One letter for each request on the short list, with a guide on the first page. A person reads, changes and signs each one."),
        ("files/open-requests.csv", "All requests to ask about", f"{n(by['requests'])} requests with {usd(by['money'])}, the kind of question and the amounts under each assumption."),
        ("files/open-lines.csv", "All open lines", f"{n(by['n'])} invoice lines with the line that each one repeats."),
        ("files/audit-tests.zip", "All tests", "SQL. Seven tests for invoices, eight for purchases, twelve for any list of payments. Free to use."),
        ("files/power-bi-project.zip", "The report for Power BI", "A Power BI project in plain text files. The formulas are the same as in NusaBI."),
        ("report/data/audit.nusabi.json", "The report for NusaBI", "One file with tables, relationships, formulas and all pages. Open it in the editor of NusaBI."),
        ("sample/invented-payments.csv", "An invented list of payments", "2,336 lines with 99 planted problems. Try your own tests on it, and see how many they find."),
    ]
    rows = [(f"<b>{link(f, title)}</b>", text, size(f), f'<code title="{files[f]["sha256"]}">{files[f]["sha256"][:12]}</code>') for f, title, text in rest]
    body = f"""
<section class="pagehead"><div class="wrap"><h1>Take it with you</h1>
<p class="lead">The same results for people who read, people who decide, and people who check. All documents are written by programs from {code("data/results.json", "one file")}, so they cannot contradict each other.</p></div></section>

<section class="tight"><div class="wrap"><div class="papers">{papers}</div></div></section>

<section><div class="wrap">
<div class="head wide"><h2>For the people who continue the work</h2></div>
{table(("File", "What is in it", "Size", "Fingerprint"), rows, right=(2,), cls="folds")}
<p class="note" style="margin-top:16px">Suppliers, customers and requests carry codes in every file. The coded invoice lines of each year are on the <a href="/evidence">evidence page</a>, where your browser can also check them.</p></div></section>

<section><div class="wrap split">
<div class="head"><h2>Is it still the same file?</h2></div>
<div><p>A fingerprint is a number that is worked out from every character of a file. If one character changes, the number changes too. The complete numbers are in <a href="/data/hashes.json">this list</a>. On a Mac or on Linux, one command works it out again:</p>
<pre tabindex="0" style="margin-top:18px"><code>shasum -a 256 audit-report.pdf</code></pre>
<p style="margin-top:18px">The code, the tests and the documents may be used by anybody, also at work (MIT licence). The invoice data is in the public domain. The purchase data needs the name of its author, B. van Dongen (CC BY 4.0).</p></div></div></section>
"""
    page(
        "downloads",
        "Downloads: report, slides, workbook, letters, tests and data",
        "The audit report as PDF, the board briefing as PowerPoint, working papers in Excel, fifty draft letters, all tests in SQL, the full lists and the Power BI project.",
        body,
        "/downloads",
    )


if __name__ == "__main__":
    main()
