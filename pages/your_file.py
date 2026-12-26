"""The page where anybody can run twelve general tests on an own payment list, inside the browser."""

import json

from audit.paths import SITE

from .shell import code, n, page


def main():
    planted = sum(len(v) for v in json.loads((SITE / "sample" / "planted.json").read_text()).values())
    with open(SITE / "sample" / "invented-payments.csv") as f:
        lines = sum(1 for _ in f) - 1
    body = f"""
<section class="pagehead"><div class="wrap"><h1>Check your own payment list</h1>
<p class="lead">Twelve tests for any list of invoices or payments, from any system. The file is read by this page, on this computer. It is not uploaded, and nobody else can see it.</p></div></section>

<section class="tight"><div class="wrap">
<div class="intake">
<div class="drop" id="drop"><h3>Drop a file here</h3><p>CSV or Excel (.xlsx), up to 60 MB. The first line holds the names of the columns.</p><div class="row"><label class="button main" for="file">Choose a file</label><input type="file" id="file" accept=".csv,.tsv,.txt,.xlsx,.xlsm" class="unseen"></div></div>
<div class="paste"><label for="cells">Or paste cells from a spreadsheet</label><textarea id="cells" rows="4" placeholder="Copy the cells together with the names of the columns"></textarea><button type="button" id="use-cells">Check these cells</button></div>
<div class="try"><h3>No file at hand?</h3><p>Take an invented list of a telecom group in six countries. {planted} problems were planted in its {n(lines)} lines, so you can see what the tests find and what they miss.</p><button type="button" id="sample">Use the invented list</button></div>
</div>
<div id="state" aria-live="polite" style="margin-top:22px"></div></div></section>

<div id="work" hidden>
<section class="tight"><div class="wrap">
<div class="head wide"><h2 id="file-name"></h2><p>Which column holds what? The page guessed it from the names. Change what is wrong, and all results change at once.</p></div>
<div class="choose" id="fields"></div><div class="choose" id="settings"></div>
<div class="split even" style="margin-top:40px"><div class="says" id="total" aria-live="polite"></div><div id="where"></div></div>
</div></section>

<section class="tight"><div class="wrap library">
<div class="side"><ul id="list" class="counts"></ul></div>
<div class="pickone"><label for="pick-test">Test</label><select id="pick-test"></select></div>
<article class="detail" id="one"></article>
</div></section>

<section id="planted" class="tight" hidden><div class="wrap split">
<div class="head"><h2>How good are the tests?</h2></div>
<div><div class="says" id="planted-says"></div><div class="scroll" style="margin-top:22px"><table class="bars"><thead><tr><th scope="col">Planted problem</th><th scope="col" class="r">Planted</th><th scope="col" class="r">Found</th><th scope="col" class="r">Other lines</th></tr></thead><tbody></tbody></table></div></div>
</div></section>

<section class="tight"><div class="wrap split">
<div class="head"><h2>Take it with you</h2></div>
<ul class="list"><li><div><h3>The lines to look at</h3><p>Your own columns, and next to each line the tests that point at it. Hints are left out.</p></div><button type="button" id="get-lines">Download CSV</button></li>
<li><div><h3>The SQL for this file</h3><p>All twelve tests with the names of your columns, for your own database.</p></div><button type="button" id="get-sql">Download SQL</button></li></ul>
</div></section>
</div>

<section><div class="wrap split">
<div class="head"><h2>How can you be sure that nothing is sent?</h2></div>
<div><p>This page may only talk to its own address. The browser enforces that rule, and you can read it in the header of the page (Content-Security-Policy, connect-src).</p><p>You can also test it: load the page, press the button for the invented list once, switch off the network, and then choose your file. It still works.</p>
<p>The same tests run on a server or in a scheduled job with {code("audit/your_file.py", "one command")}. The files are {code("sql/your-file", "plain SQL")}, so a colleague can read and change them.</p></div>
</div></section>
"""
    page(
        "your-file",
        "Check your own payment list with twelve audit tests",
        "Drop a CSV or Excel file. Twelve tests run inside your browser: repeated invoices, near duplicates, split purchases, one person who enters and approves, and more. Nothing is uploaded.",
        body,
        "/your-file",
        ["your-file"],
    )


if __name__ == "__main__":
    main()
