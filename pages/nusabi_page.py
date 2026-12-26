"""NusaBI: my own version of Power BI, and what it does in this project."""

import json

from audit.paths import SITE

from .shell import code, page, pic, table


def main():
    report = json.loads((SITE / "report" / "data" / "audit.nusabi.json").read_text())
    pages, model = report["report"]["pages"], report["model"]
    visuals = sum(len(p["visuals"]) for p in pages)
    compare = [
        ("Where you build", "A Windows program, partly also the browser", "Any browser. Nothing to install"),
        ("Where the data goes", "To the Power BI service, when you publish", "Nowhere. Everything is worked out on the device of the reader"),
        ("Tables and relationships", "Yes", "Yes"),
        ("Formulas", "DAX", "The same formulas, from a part of DAX with more than 50 functions"),
        ("A click on one chart filters the others", "Yes", "Yes"),
        ("Text that explains the numbers", "Smart narrative", "Fixed rules that anybody can read, so the text cannot invent anything"),
        ("Kinds of visuals", "Dozens, and a store with more", "27, and three of them were made for this project"),
        ("To share a report", "A paid licence for most teams", "A folder on any web server"),
        ("Rights for each row, planned refresh, support", "Yes", "No. For that, use Power BI"),
    ]
    body = f"""
<section class="pagehead"><div class="wrap"><h1>I built my own version of Power BI</h1>
<p class="lead">It is called NusaBI. Tables, relationships, formulas, filters, 27 kinds of visuals and the editor around them: I designed and built it myself. The dashboard of this project runs on it.</p>
<div class="row" style="margin-top:28px"><a class="button main" href="/report">Open the dashboard</a><a class="button" href="/report/?edit">Open it in the editor</a></div>
<figure style="margin-top:44px"><a href="/report/?edit">{pic("nusabi-editor.webp", "The editor of NusaBI with the dots visual selected: its fields and settings in the middle, the tables and formulas on the right", lazy=False)}</a><figcaption>The editor. Tables and formulas on the right, the kinds of visuals next to them, pages at the bottom. You may change everything here. Your changes stay on your device.</figcaption></figure></div></section>

<section><div class="wrap">
<div class="head wide"><h2>Three visuals that I needed and could not find</h2></div>
<div class="threes">
<figure>{pic("nusabi-dots.webp", "Rows of dots in five colours. One pink dot stands for the lines to ask about")}<figcaption><h3>Dots that never hide a small group</h3><p>In a bar chart, 2,796 of 3.3 million lines cannot be seen. Here every group gets at least one dot, and the numbers stand next to the names.</p></figcaption></figure>
<figure>{pic("purchases.webp", "Five steps from order to payment, with the number of lines on every path. Two paths are pink")}<figcaption><h3>A map of a process</h3><p>It shows the steps of a purchase and how many lines took each path. The paths that need a question are pink. One click filters the whole page.</p></figcaption></figure>
<figure>{pic("nusabi-reading.webp", "A text block that names the state with the largest share and the next two")}<figcaption><h3>A text that rewrites itself</h3><p>Choose a state, a year or a test, and the sentences change with the numbers. Fixed rules write them, so they are always the same for the same numbers.</p></figcaption></figure>
</div>
<p class="note" style="margin-top:26px">All three are in {code("nusabi/new-visuals.patch", "one readable file")}, with their tests.</p></div></section>

<section><div class="wrap split">
<div class="head"><h2>The same report as a Power BI project</h2></div>
<div><p>One Python file describes the report: {len(model["tables"])} tables, {len(model["measures"])} formulas, {len(pages)} pages and {visuals} visuals. From it come the NusaBI report and a {code("powerbi", "Power BI project")}. The formulas are the same in both, letter by letter, and a test fails if they drift apart.</p>
<pre tabindex="0" style="margin-top:20px">Share stopped, repeats that no record explains =
DIVIDE(
    CALCULATE([Lines stopped], Found[A record explains it] = "No"),
    CALCULATE([Lines found], Found[A record explains it] = "No")
)</pre>
<p style="margin-top:20px">So a team can keep Power BI as its own tool, while everybody else reads the same report in a browser, without an account.</p>
<p class="note" style="margin-top:14px">Two automatic checks run on every change: the files follow the rules that Microsoft publishes, and Microsoft's own library reads the model without an error. It has not been opened in Power BI Desktop yet, because that needs Windows.</p></div></div></section>

<section><div class="wrap split">
<div class="head"><h2>When would I use which?</h2><p>Power BI for a company that already works with Microsoft 365. NusaBI when a report has to open anywhere, when no data may leave the device, or when the right chart does not exist yet.</p></div>
<div>{table(("", "Power BI", "NusaBI"), [(f"<b>{a}</b>", b, c) for a, b, c in compare], cls="folds named")}
<p class="note" style="margin-top:16px">NusaBI is an independent project. Power BI is a trademark of Microsoft, which has nothing to do with it.</p></div></div></section>
"""
    page("nusabi", "NusaBI: my own version of Power BI", "A business intelligence tool that I built myself, with three new visuals for audit work, and the same report as a Power BI project.", body, "/nusabi")


if __name__ == "__main__":
    main()
