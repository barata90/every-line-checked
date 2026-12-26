"""The site as visitors use it: every page on a desk and on a phone, every button that promises something, and no page that stops answering."""

import csv
import json
import re

import pytest

from audit.paths import DATA, SITE

R = json.loads((DATA / "results.json").read_text())
OPEN = R["invoices"]["paid_twice"]["by_status"]["open"]
PAGES = ["/", "/tests", "/review", "/ai", "/your-file", "/skills", "/plan", "/training", "/evidence", "/nusabi", "/downloads"]
CALM = 400  # no single pause may be longer than this, in thousandths of a second


@pytest.mark.parametrize("width", [1440, 768, 390])
@pytest.mark.parametrize("path", PAGES)
def test_every_page_fits_and_can_be_read(visit, path, width):
    page = visit(path, width, 1000 if width > 600 else 844)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(400)
    assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0, "the page is wider than the screen"
    assert page.locator("h1").count() == 1
    assert page.evaluate("[...document.images].filter((i) => !i.alt).length") == 0
    nameless = "[...document.querySelectorAll('input, select, textarea, button')].filter((e) => !e.hidden && !(e.labels?.length || e.getAttribute('aria-label') || e.getAttribute('aria-labelledby') || e.textContent.trim() || e.title)).map((e) => e.outerHTML.slice(0, 120))"
    assert page.evaluate(nameless) == []
    small = "[...document.querySelectorAll('main p, main td, main li, main label, main button, main a, main figcaption, main text')].filter((e) => e.offsetParent !== null || e.tagName === 'text').filter((e) => e.textContent.trim() && parseFloat(getComputedStyle(e).fontSize) < 13).map((e) => e.outerHTML.slice(0, 120))"
    assert page.evaluate(small) == [], "text too small to read"


@pytest.mark.parametrize("width", [1440, 390])
@pytest.mark.parametrize("path", [*PAGES, "/report"])
def test_nothing_shuts_a_reader_out(visit, path, width):
    """axe-core looks for the barriers of WCAG 2.1, levels A and AA: contrast, names of fields, order of headings, use without a mouse."""
    axe = SITE.parent / "node_modules" / "axe-core" / "axe.min.js"
    if not axe.exists():
        pytest.skip("needs npm ci in the folder site")
    page = visit(path, width, 1000 if width > 600 else 844, bypass_csp=True)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(6000 if path == "/report" else 700)
    page.evaluate(axe.read_text())
    found = page.evaluate("axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] }).then((r) => r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).slice(0, 4).join(', ')}`))")
    assert found == []


def test_a_wrong_address_leads_to_all_pages(visit):
    page = visit("/404")
    assert "does not exist" in page.inner_text("h1") and page.locator("main .list a").count() == 12


# ---- the front page


def test_the_sheet_checks_every_line_and_the_page_keeps_answering(visit, longest):
    page = visit("/")
    page.wait_for_selector(".years span")
    page.click("[data-do=check]")
    page.wait_for_function(f"() => document.querySelector('#wall-says').textContent.includes('{OPEN['n']:,} lines need a question: US$19.8 million')", timeout=30_000)
    assert longest(page) < CALM
    assert [s for s in page.locator(".years span").all_inner_texts()][0] == "2017"


def test_a_sample_and_a_thousand_samples(visit, longest):
    page = visit("/")
    page.wait_for_selector(".years span")
    page.click("[data-do=sample]")
    page.wait_for_function("() => /sample met|show no open question/.test(document.querySelector('#wall-says').textContent)")
    page.click("[data-do=thousand]")
    page.wait_for_function("() => /of 1,000 samples met no open question/.test(document.querySelector('#wall-says').textContent)")
    assert int(re.search(r"(\d+) of 1,000", page.inner_text("#wall-says"))[1]) > 950
    assert longest(page) < CALM


def test_switching_the_rules_changes_lines_money_and_text(visit):
    page = visit("/")
    page.wait_for_function("() => document.querySelectorAll('#rules output')[0].textContent !== ''")
    before, words = page.inner_text("#rules-lines"), page.inner_text("#rules-says")
    assert before == f"{OPEN['n']:,}"
    for box in page.locator("#rules input").all():
        box.uncheck()
    page.wait_for_timeout(300)
    assert int(page.inner_text("#rules-lines").replace(",", "")) > OPEN["n"] * 4 and page.inner_text("#rules-says") != words


def test_each_assumption_has_its_own_amount_and_sentence(visit):
    page = visit("/")
    page.wait_for_function("() => document.querySelector('#levels-says').textContent !== ''")
    seen = set()
    for x in R["exposure"]["levels"]:
        page.check(f"#levels input[value={x['id']}]")
        page.wait_for_timeout(150)
        seen.add(page.inner_text("#levels-says .main-point"))
    assert len(seen) == 3 and any("US$19.8 million" in s for s in seen) and any("US$308,008" in s for s in seen)


# ---- the tests run again


@pytest.mark.parametrize("test", [t["id"] for t in R["tests"]])
def test_a_visitor_gets_the_published_result(visit, longest, test):
    page = visit(f"/tests#{test}")
    page.wait_for_selector("#run")
    page.select_option("#year", "2021")
    page.click("#run")
    page.wait_for_selector("#run-out .says", timeout=90_000)
    assert "equal to the published one" in page.inner_text("#run-out .says")
    assert longest(page) < CALM


def test_the_browser_checks_a_file_of_evidence(visit):
    page = visit("/evidence")
    page.select_option("#ev-year", "2026")
    page.click("#ev-run")
    page.wait_for_selector("#ev-out .says", timeout=90_000)
    assert "equal" in page.inner_text("#ev-out").lower() and "different" not in page.inner_text("#ev-out .main-point").lower()


# ---- the review desk


def test_decisions_need_a_reason_stay_after_a_reload_and_can_be_taken_away(visit):
    page = visit("/review")
    page.wait_for_selector("#letter")
    first = page.inner_text(".req-head h2")
    page.click("[data-what=ask]")
    page.wait_for_function("t => document.querySelector('.req-head h2').textContent !== t", arg=first)
    second = page.inner_text(".req-head h2")
    page.click("[data-what=leave]")
    page.wait_for_timeout(200)
    assert page.inner_text(".req-head h2") == second, "a request was left without a reason"
    page.fill("#note", "The contract shows two sites")
    page.click("[data-what=leave]")
    page.wait_for_function("t => document.querySelector('.req-head h2').textContent !== t", arg=second)
    page.reload()
    page.wait_for_selector("#letter")
    with page.expect_download() as d:
        page.click("#save")
    rows = list(csv.DictReader(open(d.value.path(), encoding="utf-8-sig")))
    assert [r["note"] for r in rows if r["note"]] == ["The contract shows two sites"] and sum(bool(r["letter"]) for r in rows) == 1


# ---- AI


def test_a_changed_number_or_an_accusation_stops_a_letter(visit):
    page = visit("/ai")
    page.wait_for_selector("#letter-kind option", state="attached")
    text = page.input_value("#letter-text")
    assert "passes the checks" in page.inner_text("#letter-says")
    page.fill("#letter-text", text + " In total US$1,234,567 was a mistake.")
    assert "Stopped" in page.inner_text("#letter-says") and "1234567" in page.inner_text("#letter-says")


# ---- the visitor's own file


def test_twelve_tests_on_an_uploaded_file(visit, longest):
    page = visit("/your-file")
    page.wait_for_selector("#sample")
    page.click("#sample")
    page.wait_for_selector("#work:not([hidden]) #total .main-point", timeout=90_000)
    assert "2,336" in page.inner_text("#work")
    before = page.evaluate("[...document.querySelectorAll('#list [data-open]')].map((b) => b.innerText)")
    page.set_input_files("#file", str(SITE / "sample" / "invented-payments.csv"))
    page.wait_for_function("() => document.querySelector('#file-name').textContent === 'invented-payments.csv'")
    page.wait_for_timeout(1500)
    assert page.evaluate("[...document.querySelectorAll('#list [data-open]')].map((b) => b.innerText)") == before and len(before) == 12
    assert longest(page) < CALM


# ---- the plan and the lessons


def test_the_plan_moves_when_a_weight_moves(visit):
    page = visit("/plan")
    page.wait_for_selector(".ideas > li")
    order = lambda: page.evaluate("[...document.querySelectorAll('.ideas .what b')].map((b) => b.textContent)")
    before, words = order(), page.inner_text(".says .main-point")
    for i, slider in enumerate(page.locator(".weights input[type=range]").all()):
        slider.evaluate("(e, v) => { e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })); }", str(0 if i else 100))
    page.wait_for_timeout(300)
    assert sorted(order()) == sorted(before) and (order() != before or page.inner_text(".says .main-point") != words)


def test_a_lesson_runs_real_queries(visit):
    page = visit("/training")
    page.click("#sql-run")
    page.wait_for_function("() => document.querySelector('#sql-says').textContent !== '' && !document.querySelector('#sql-run').disabled", timeout=90_000)
    page.fill("#sql", "selct * from payments")
    page.click("#sql-run")
    page.wait_for_timeout(700)
    assert page.inner_text("#sql-says")


# ---- the dashboard


def test_the_dashboard_shows_the_published_numbers_on_seven_pages(visit, longest):
    page = visit("/report")
    for claim in ("3.3M Lines checked", "$23.2B Money paid", f"{OPEN['n']:,} Lines to ask about", "$19.8M Money to ask about", f"Question to ask {OPEN['n']:,}"):
        page.wait_for_function("t => document.body.innerText.replace(/\\s+/g, ' ').includes(t)", arg=claim, timeout=60_000)
    expected = {"Exceptions": f"{OPEN['requests']:,}", "Purchases": f"{R['purchases']['tests'][0]['found']:,}", "Audit coverage": "488", "Action status": "Proposed"}
    tabs = page.locator(".reader-tabs button")
    assert tabs.count() == 7
    for tab in tabs.all():
        tab.click()
        page.wait_for_timeout(2500)
        text = page.inner_text("body")
        assert expected.get(tab.inner_text(), "") in text and "Something went wrong" not in text, tab.inner_text()
    assert longest(page) < CALM


# The options of an open filter that a person can see and press. A script can scroll inside a box that hides its content, a person cannot.
IN_SIGHT = """() => [...document.querySelectorAll('[role=option]')].filter((o) => {
    const r = o.getBoundingClientRect(), hit = document.elementFromPoint(r.left + 30, r.top + r.height / 2);
    return hit && o.contains(hit);
}).map((o) => o.innerText.trim())"""
REPORT_PAGES = json.loads((SITE / "report" / "data" / "audit.nusabi.json").read_text())["report"]["pages"]
FILTERS = {p["name"]: [v["id"] for v in p["visuals"] if v["type"] == "slicer"] for p in REPORT_PAGES}


@pytest.mark.parametrize("path, width, height", [("/report", 1210, 756), ("/report", 390, 844), ("/report/?edit", 1440, 900)], ids=["reading", "phone", "editor"])
def test_every_filter_can_be_used_with_the_mouse_alone(visit, path, width, height):
    """Every list has to open in full view, on top of what stands below it, and a press on an option has to change the filter."""
    page = visit(path, width, height)
    page.wait_for_selector("[data-visual-id]", timeout=90_000)
    tried = 0
    for name, filters in FILTERS.items():
        if not filters:
            continue
        page.get_by_role("tab", name=name, exact=True).click()
        for f in filters:
            button = page.locator(f"[data-visual-id={f}] button[aria-haspopup=listbox]")
            button.wait_for(timeout=90_000)
            page.wait_for_function("f => document.querySelector(`[data-visual-id=${f}]`).dataset.status === 'ready'", arg=f, timeout=60_000)
            button.evaluate("b => b.scrollIntoView({ block: 'center' })")
            page.wait_for_timeout(400)
            before, box = button.inner_text(), button.bounding_box()
            page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            page.wait_for_timeout(300)
            there, seen = page.locator("[role=option]").count(), page.evaluate(IN_SIGHT)
            assert len(seen) >= min(there, 5), f"{f}: {there} options, and a person can press {len(seen)}"
            choice = page.locator("[role=option]").nth(1)
            spot, text = choice.bounding_box(), choice.inner_text().strip()
            page.mouse.click(spot["x"] + 40, spot["y"] + spot["height"] / 2)
            page.wait_for_function("([f, t]) => document.querySelector(`[data-visual-id=${f}] button[aria-haspopup=listbox]`).innerText.includes(t)", arg=[f, text], timeout=30_000)
            assert text not in before
            page.keyboard.press("Escape")
            tried += 1
    assert tried == sum(len(f) for f in FILTERS.values()) == 5


def test_another_test_changes_the_key_figures_and_the_sentences(visit):
    wrong = next(t for t in R["tests"] if t["id"] == "cost_times_discount")
    page = visit("/report")
    page.wait_for_selector("[data-visual-id=r_pick] button", timeout=90_000)
    page.wait_for_function("() => document.querySelector('[data-visual-id=r_say1]')?.innerText.includes('New Mexico')", timeout=60_000)
    page.click("[data-visual-id=r_pick] button")
    assert page.locator("[role=option]").all_inner_texts() == ["Paid twice", "Paid after the last day", "Paid above the approval", "Wrong sum"]
    page.get_by_text("Wrong sum", exact=True).last.click()
    page.wait_for_function("t => document.querySelector('[data-visual-id=r_open]').innerText.includes(t)", arg=f"{wrong['open']:,}", timeout=30_000)
    page.wait_for_function("() => !document.querySelector('[data-visual-id=r_say1]').innerText.includes('New Mexico')", timeout=30_000)
    assert "Blank" not in page.inner_text("body")
