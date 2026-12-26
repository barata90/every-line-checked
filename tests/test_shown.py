"""What people see, against the results behind it: pages, dashboards, report, workbook, slides, letters and lists."""

import csv
import functools
import hashlib
import json
import re
import shutil
import subprocess
import urllib.request
import zipfile
from html import unescape

import duckdb
import pytest
from openpyxl import load_workbook

from audit.paths import DATA, EVIDENCE, ROOT, SITE, SQL

FILES = SITE / "files"
PAGES = {p.stem: p.read_text() for p in SITE.glob("*.html")}
R, PLAN, REVIEW = (json.loads((DATA / f"{n}.json").read_text()) for n in ("results", "actions", "review"))
OPEN = R["invoices"]["paid_twice"]["by_status"]["open"]
MODEL = ROOT / "powerbi" / "Every Line Checked.SemanticModel" / "definition"
REPORT = ROOT / "powerbi" / "Every Line Checked.Report"


def words(name):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<(script|style|svg|pre).*?</\1>|<[^>]+>", " ", PAGES[name], flags=re.S)))


def node(code):
    if not shutil.which("node"):
        pytest.skip("needs node")
    return json.loads(subprocess.run(["node", "--input-type=module", "-e", code], cwd=ROOT / "site", check=True, capture_output=True, text=True).stdout)


# ---- the pages


def test_the_front_page_tells_what_the_results_say():
    text = words("index")
    twice = R["invoices"]["paid_twice"]
    for claim in (
        f"{R['invoices']['lines']:,} real invoice lines",
        f"{OPEN['n']:,} of {R['invoices']['lines']:,} lines need a question",
        f"{twice['by_status']['stopped']['n']:,}",
        f"{twice['paid_again']['n']:,}",
        f"{OPEN['requests']:,} funding requests",
        f"{twice['top50']['share']:.0%}",
    ):
        assert claim in text, claim


def test_no_link_is_dead():
    ids = {p: set(re.findall(r'id="([^"]+)"', html)) for p, html in PAGES.items()}
    for p, html in PAGES.items():
        for href in re.findall(r'(?:href|src)="([^"]+)"', html):
            if href.startswith("https://github.com/barata90/every-line-checked/blob/main/"):
                assert (ROOT / href.split("/blob/main/")[1]).exists(), f"{p}: {href}"
            elif href.startswith(("/js/", "/duckdb/")):
                continue  # built, not kept in the repository
            elif href.startswith("/"):
                path, _, anchor = href[1:].split("?")[0].partition("#")
                if (path or "index") in PAGES:
                    made_by_script = {t["id"] for t in R["tests"] + R["purchases"]["tests"]} if path == "tests" else set()
                    assert not anchor or anchor in ids[path or "index"] | made_by_script, f"{p}: {href}"
                else:
                    assert (SITE / path.rstrip("/")).exists(), f"{p}: {href}"
            elif href.startswith("#"):
                assert href[1:] in ids[p], f"{p}: {href}"


def test_the_words_stay_plain():
    for p in PAGES:
        text = words(p)
        assert "—" not in text and " – " not in text, p
        found = re.search(
            r"\b(leverag\w*|seamless|robust|cutting.edge|delve|unlock\w*|holistic|state.of.the.art|synerg\w*|paradigm|deep dive|game.changer|stakeholders?|granular\w*|actionable|best.in.class)\b", text, re.I
        )
        assert not found, f"{p}: {found[0]}"


def test_two_names_stand_nowhere():
    """The site is general, so no employer is named in it, and no tool of a third party is advertised. The words are written in pieces here."""
    bad = [("cla" + "ude").encode(), ("anthro" + "pic").encode(), ("oore" + "doo").encode()]
    listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT, capture_output=True, check=True).stdout.split(b"\0")
    for name in filter(None, listed):
        path = ROOT / name.decode()
        if path.is_file():
            parts = {name.decode(): path.read_bytes()}
            if zipfile.is_zipfile(path):
                z = zipfile.ZipFile(path)
                parts |= {f"{path.name}!{i}": z.read(i) for i in z.namelist()}
            for part, data in parts.items():
                assert not any(b in data.lower() or b in part.lower().encode() for b in bad), part
    history = subprocess.run(["git", "log", "--format=%an %ae %cn %ce %B"], cwd=ROOT, capture_output=True, check=True).stdout.lower()
    assert not any(b in history for b in bad)
    for b in bad:  # and in no line that was ever added or removed
        assert not subprocess.run(["git", "log", "--all", "-i", f"-G{b.decode()}", "--format=%h"], cwd=ROOT, capture_output=True, text=True, check=True).stdout, "an old version holds the word"


def test_the_fingerprints_are_those_of_the_files():
    listed = json.loads((SITE / "data" / "hashes.json").read_text())
    assert len(listed) > 40
    for name, h in listed.items():
        path = DATA / name[5:] if name.startswith("data/") else SITE / name
        assert (path.stat().st_size, hashlib.sha256(path.read_bytes()).hexdigest()) == (h["bytes"], h["sha256"]), name


# ---- the evidence


def test_the_coded_lines_add_up_to_the_file_of_the_publisher():
    control = json.loads((DATA / "control.json").read_text())["invoices"]
    n, cents = duckdb.sql(f"select count(*), sum(coalesce(paid, asked)) from read_parquet('{EVIDENCE}/lines-*.parquet', union_by_name = true) where other_year is null").fetchall()[0]
    assert control["equal"] and n == control["publisher"]["rows"] == R["invoices"]["lines"]
    assert f"{int(cents) // 100}.{int(cents) % 100:02d}" == control["publisher"]["sum"]  # equal to the cent


def test_only_codes_are_published():
    for name, column, pattern in (("open-requests.csv", "request", r"R-[0-9A-Z]{8}"), ("open-requests.csv", "supplier", r"S-[0-9A-Z]{6}"), ("open-lines.csv", "customer", r"C-[0-9A-Z]{7}")):
        with open(FILES / name, newline="") as f:
            assert all(re.fullmatch(pattern, r[column]) for r in csv.DictReader(f)), name
    columns = {c for f in EVIDENCE.glob("*.parquet") for c, *_ in duckdb.sql(f"describe select * from '{f}'").fetchall()}
    assert not {c for c in columns if "name" in c or "official" in c}


# ---- the documents


def cells(sheet):
    return {a.value: b.value for a, b, *_ in load_workbook(FILES / "working-papers.xlsx", data_only=True)[sheet].iter_rows(min_row=4) if a.value}


def test_the_workbook_adds_up_the_evidence_again():
    s = cells("Summary")
    assert s["Invoice lines checked"] == R["invoices"]["lines"] and s["Money paid on them"] == pytest.approx(R["invoices"]["paid"], abs=0.005)
    assert s["Repeated lines paid, not explained"] == OPEN["n"] and s["Requests to ask about"] == OPEN["requests"]
    assert s["Money paid on these lines"] == s["The same money, added up by request"] == pytest.approx(OPEN["money"], abs=0.005)
    assert (s["Are the files complete?"], s["Do both sums agree?"], s["Tests whose parts add up"], s["Actions not finished"]) == ("yes", "yes", 15, len(PLAN["actions"]))
    x = cells("Exposure")
    for level in R["exposure"]["levels"]:
        assert x[level["assumption"]] == pytest.approx(level["money"], abs=0.005)
    formulas = [c.value for ws in load_workbook(FILES / "working-papers.xlsx") for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("=")]
    assert len(formulas) > 140


def test_the_lists_add_up_too():
    for name, column, count in (("open-requests.csv", "paid on repeated lines", OPEN["requests"]), ("open-lines.csv", "paid", OPEN["n"])):
        with open(FILES / name, newline="") as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == count and sum(float(r[column]) for r in rows) == pytest.approx(OPEN["money"], abs=0.005), name


def slides(part):
    z = zipfile.ZipFile(FILES / "briefing.pptx")
    return [" ".join(unescape(t) for t in re.findall(r"<a:t>([^<]*)</a:t>", z.read(n).decode())) for n in sorted(z.namelist()) if re.fullmatch(rf"ppt/{part}\d+\.xml", n)]


def test_the_slides_say_the_same():
    text, notes = " ".join(slides("slides/slide")), slides("notesSlides/notesSlide")
    twice = R["invoices"]["paid_twice"]
    for claim in (
        f"{OPEN['n']:,} of 3.3 million invoice lines",
        f"Fifty requests hold {twice['top50']['share']:.0%}",
        f"US${twice['biggest_pair']['money'] / 1e6:.1f} million",
        f"US${PLAN['time_left']['next']['money']:,.0f}",
    ):
        assert claim in text, claim
    assert len(slides("slides/slide")) == len(notes) == 6 and all(len(x.split()) > 50 for x in notes)


@pytest.mark.skipif(not shutil.which("pdftotext"), reason="needs poppler")
def test_the_report_says_the_same():
    text = subprocess.run(["pdftotext", "-layout", str(FILES / "audit-report.pdf"), "-"], check=True, capture_output=True, text=True).stdout
    assert text.count("\f") == 4  # four pages
    flat = re.sub(r"\s+", " ", text)
    for t in R["tests"]:
        assert f"{t['found']:,}" in flat, t["name"]
    for a in PLAN["actions"]:
        assert " ".join(a["action"].split()[:4]) in flat, a["action"]
    for level in R["exposure"]["levels"]:
        assert (f"US${level['money'] / 1e6:.1f} million" if level["money"] >= 1e6 else f"US${level['money']:,.0f}") in flat


def test_there_is_a_letter_for_each_request_on_the_short_list():
    text = re.sub(r"<[^>]+>", " ", zipfile.ZipFile(FILES / "draft-letters.docx").read("word/document.xml").decode())
    assert len(REVIEW["list"]) == 50 and all(f"{r['rank']}. Question about funding request {r['request']}" in text for r in REVIEW["list"])


def test_the_archives_hold_the_files_of_the_repository():
    tests = zipfile.ZipFile(FILES / "audit-tests.zip")
    assert {n: tests.read(n) for n in tests.namelist() if n.endswith(".sql")} == {str(f.relative_to(SQL)): f.read_bytes() for f in SQL.rglob("*.sql")}
    project = zipfile.ZipFile(FILES / "power-bi-project.zip")
    assert "Every Line Checked.pbip" in project.namelist()
    assert all(project.read(n) == (ROOT / "powerbi" / n).read_bytes() for n in project.namelist() if n.startswith("Every"))


# ---- the dashboards


def tmdl():
    return {p.stem: p.read_text() for p in (MODEL / "tables").glob("*.tmdl")}


def names(text, kind):
    return {n.strip("'").replace("''", "'") for n in re.findall(rf"^\t{kind} ('(?:[^']|'')+'|\S+)", text, flags=re.M)}


def plain(formula):
    return re.sub(r"\s+", "", formula)


def test_nusabi_and_power_bi_share_every_formula():
    model = json.loads((SITE / "report" / "data" / "audit.nusabi.json").read_text())["model"]
    text = plain("".join(tmdl().values()))
    assert len(model["measures"]) == 41 and len(model["tables"]) == len(tmdl()) == 17
    for m in model["measures"]:
        assert plain(m["expression"]) in text, m["name"]


def test_power_bi_reads_columns_that_exist():
    for table, text in tmdl().items():
        there = {c for c, *_ in duckdb.sql(f"describe select * from '{SITE / 'bi' / (table.lower() + '.parquet')}'").fetchall()}
        assert names(text, "column") == there, table


def test_no_measure_has_the_name_of_a_column():
    columns = {n.lower() for t in tmdl().values() for n in names(t, "column")}
    measures = [n.lower() for t in tmdl().values() for n in names(t, "measure")]
    texts = [m for m in measures if ", in words (" in m]  # Power BI has no visual that writes text by rules, so eight formulas do it
    assert len(measures) == len(set(measures)) == 41 + len(texts) and len(texts) == 8 and not set(measures) & columns


def test_the_tables_of_the_dashboards_hold_the_published_numbers():
    q = lambda s: duckdb.sql(s.replace("@", f"{SITE / 'bi'}/")).fetchall()[0]
    assert q("""select sum("Line count"), sum("Paid amount") from '@lines.parquet'""") == (R["invoices"]["lines"], pytest.approx(R["invoices"]["paid"], abs=0.5))
    assert q("""select sum("Found count"), sum("Amount paid") from '@found.parquet' where "Test" = 'Paid twice' and "Status" = 'Question to ask'""") == (OPEN["n"], pytest.approx(OPEN["money"], abs=0.5))
    for i, level in enumerate(R["exposure"]["levels"], 1):
        assert q(f"""select sum("Loss amount"), sum("Request count") from '@exposure.parquet' where "Assumption order" = {i}""") == (pytest.approx(level["money"], abs=0.5), OPEN["requests"])
    assert q("select count(*) from '@actions.parquet'") == (len(PLAN["actions"]),)


def test_power_bi_visuals_use_known_fields_and_do_not_overlap():
    known = {f"{t}.{n}" for t, text in tmdl().items() for kind in ("column", "measure") for n in names(text, kind)}
    used = {q for p in REPORT.rglob("visual.json") for q in re.findall(r'"queryRef": "([^"]+)"', p.read_text())}
    bare = {re.sub(r"^\w+\((.+)\)$", r"\1", q) for q in used}
    assert len(used) > 30 and bare <= known, bare - known
    for page in (REPORT / "definition" / "pages").iterdir():
        if page.is_dir():
            boxes = [json.loads(p.read_text())["position"] for p in page.rglob("visual.json")]
            size = json.loads((page / "page.json").read_text())
            for i, a in enumerate(boxes):
                assert a["x"] + a["width"] <= size["width"] and a["y"] + a["height"] <= size["height"], page.name
                for b in boxes[i + 1 :]:
                    assert a["x"] + a["width"] <= b["x"] or b["x"] + b["width"] <= a["x"] or a["y"] + a["height"] <= b["y"] or b["y"] + b["height"] <= a["y"], page.name


@pytest.mark.online
def test_power_bi_files_match_the_schemas_of_microsoft():
    from jsonschema import Draft7Validator
    from referencing import Registry, Resource
    from referencing.jsonschema import DRAFT7

    @functools.cache
    def fetch(url):
        with urllib.request.urlopen(url.split("#")[0], timeout=60) as answer:
            return json.loads(answer.read().decode("utf-8-sig"))

    registry = Registry(retrieve=lambda uri: Resource.from_contents(fetch(uri), default_specification=DRAFT7))
    validators, checked = {}, 0
    for path in [p for p in (ROOT / "powerbi").rglob("*") if p.suffix in (".json", ".pbir", ".pbism", ".pbip") or p.name == ".platform"]:
        content = json.loads(path.read_text())
        if "$schema" in content:
            validator = validators.setdefault(content["$schema"], Draft7Validator({"$ref": content["$schema"]}, registry=registry))
            assert not [f"{path}: {e.message[:200]}" for e in validator.iter_errors(content)]
            checked += 1
    assert checked > 60


# ---- the AI


def test_the_decisions_follow_from_the_limits():
    limits, verdicts = json.loads((ROOT / "ai" / "limits.json").read_text()), json.loads((DATA / "ai" / "verdicts.json").read_text())
    for name, v in verdicts.items():
        for x in v["limits"]:
            assert x["passed"] == (x["value"] >= x["at_least"] if "at_least" in x else x["value"] <= x["at_most"]), x["id"]
        assert v["approved"] == all(x["passed"] for x in v["limits"]), name
    assert [k for k, v in verdicts.items() if v["approved"]] == ["draft"] and set(limits) >= set(verdicts)


def test_the_browser_checks_a_letter_exactly_like_the_program():
    from ai.draft import ACCUSING, GUESSING, ask, check

    cases = {(c["kind"], c["id"]): c for c in json.loads((ROOT / "ai" / "cases.json").read_text())}
    drafts = json.loads((DATA / "ai" / "draft.json").read_text())["cases"]
    trial = []
    for i, d in enumerate(drafts):
        text = dict(d["draft"])
        if i % 4 == 1:
            text["seen"] += " In total US$1,234,567.89 was a mistake."
        if i % 4 == 2:
            text["why"] += " This suggests fraud by supplier S-AAAAAA."
        if i % 4 == 3:
            text["ask"] += " The amount is probably 12.50 or 12.500."
        trial.append((" ".join(text[k] for k in ("seen", "why", "ask")), ask(cases[(d["kind"], d["id"])]), check(text, cases[(d["kind"], d["id"])])))
    rules = {"accuse": ACCUSING.pattern, "guess": GUESSING.pattern}
    code = f"import {{ check }} from './src/lib/check.js'; console.log(JSON.stringify({json.dumps([t[:2] for t in trial])}.map(([a, b]) => check(a, b, {json.dumps(rules)}))));"
    for (text, _, mine), theirs in zip(trial, node(code), strict=True):
        assert (sorted(mine["numbers"]), mine["accuse"], mine["guesses"]) == (sorted(theirs["numbers"]), theirs["accuse"], theirs["guesses"]), text
    assert sum(bool(m["numbers"] or m["accuse"] or m["guesses"]) for *_, m in trial) == 75


# ---- your own file


def test_the_twelve_tests_find_what_was_planted():
    from audit.your_file import run

    planted = json.loads((SITE / "sample" / "planted.json").read_text())
    with open(SITE / "sample" / "invented-payments.csv", newline="") as f:
        head = next(csv.reader(f))
    pick = lambda *w: next((h for h in head if any(x in h.lower() for x in w)), None)
    columns = {
        "supplier": pick("supplier", "vendor"),
        "number": pick("number", "invoice no"),
        "day": pick("date", "day"),
        "amount": pick("amount"),
        "entered_by": pick("entered"),
        "approved_by": pick("approved"),
        "entity": pick("country", "entity"),
    }
    _, found = run(SITE / "sample" / "invented-payments.csv", columns, today="2026-12-26")
    hit = {k: len({r[0] for r in found[k]["rows"]} & set(v)) for k, v in planted.items() if k in found}
    assert sum(hit.values()) == 84 and sum(map(len, planted.values())) == 99, hit


# ---- the first page of the repository


def test_the_readme_says_the_same():
    text = (ROOT / "README.md").read_text()
    twice, p = R["invoices"]["paid_twice"], R["purchases"]
    levels = {x["id"]: x["money"] for x in R["exposure"]["levels"]}
    claims = [
        f"{R['invoices']['lines']:,}",
        f"{p['lines']:,}",
        f"{twice['found']:,}",
        f"{twice['by_status']['stopped']['n']:,}",
        f"{OPEN['n']:,} lines in {OPEN['requests']:,} requests",
        f"cover {twice['top50']['share']:.0%}",
    ]
    claims += [
        f"US${levels['above_year']:,.0f}, US${levels['above_month'] / 1e6:.1f} million or US${levels['repeated'] / 1e6:.1f} million",
        f"{p['one_account']['lines']:,} lines",
        f"{p['one_person']['lines']:,} lines",
        f"{twice['by_status']['cannot be checked']['n']:,} repeated lines",
        f"{R['invoices']['no_discount']:,} lines",
    ]
    for claim in claims:
        assert claim in text, claim
    assert f"{len(list(SQL.glob('*/*.sql'))) - 1} tests" in text  # one file only prepares the lines
    for target in re.findall(r"\]\((?!https?://)([^)#]+)", text):
        assert (ROOT / target).exists(), target
