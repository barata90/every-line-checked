"""The library of tests: what each one asks, what it found, how good it is, and a button that runs it again."""

import json

from audit.paths import SITE

from .shell import esc, page


def main():
    tests = json.loads((SITE / "data" / "tests.json").read_text())
    groups = [
        ("Invoices of the telecom fund", [t for t in tests if t["area"] == "Invoices" and t["approved"]]),
        ("Purchases of a large company", [t for t in tests if t["area"] == "Purchases"]),
        ("Tried and not approved", [t for t in tests if not t["approved"]]),
    ]
    menu = "".join(f'<optgroup label="{esc(g)}">' + "".join(f'<option value="{t["id"]}">{esc(t["question"])}</option>' for t in ts) + "</optgroup>" for g, ts in groups)
    side = "".join(f"<h4>{esc(g)}</h4><ul>" + "".join(f'<li><button type="button" data-test="{t["id"]}">{esc(t["question"])}</button></li>' for t in ts) + "</ul>" for g, ts in groups)
    body = f"""
<section class="pagehead"><div class="wrap"><h1>Fifteen questions, asked of every line</h1>
<p class="lead">Each test is one question in plain words and one file of SQL. The page tells you what the test found, how good it is, and what it cannot see. The five tests on invoices run again in your browser with one click.</p></div></section>
<section class="tight"><div class="wrap library">
<nav class="side" aria-label="Tests">{side}</nav>
<div class="pickone"><label for="pick">Choose a test</label><select id="pick">{menu}</select></div>
<div class="detail" id="detail" aria-live="off"><p class="quiet">Loading the tests</p></div>
</div></section>
"""
    page("tests", "The tests: Every Line Checked", "Thirteen approved tests and two rejected ones, each with its question, its rule, its quality and a button that runs it again on real data.", body, "/tests", ["tests"])


if __name__ == "__main__":
    main()
