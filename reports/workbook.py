"""Working papers in Excel. The evidence is in the file, and the summary adds it up again with formulas.

python -m reports.workbook
"""

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from html import escape
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation

from audit.invoices import connect
from audit.paths import DATA, SITE
from audit.score import LEVELS

from . import steady

OUT = SITE / "files" / "working-papers.xlsx"
INK, BAR, SOFT, INPUT = "0D3324", "E6F3EA", "4D665A", "FFF9D6"
FACE = "Arial"
USD, INT, PCT = '"US$"#,##0.00;("US$"#,##0.00);"-"', "#,##0;(#,##0);0", "0.0%"
line = Side(style="thin", color="BCD6C5")


def font(**k):
    return Font(name=FACE, **({"size": 10.5, "color": INK} | k))


def sheet(wb, name, title, intro, widths):
    s = wb.create_sheet(name)
    s.sheet_view.showGridLines = False
    s["A1"], s["A2"] = title, intro
    s["A1"].font, s["A2"].font = font(size=17, bold=True), font(color=SOFT)
    s["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    s.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max(2, len(widths)))
    s.row_dimensions[1].height, s.row_dimensions[2].height = 26, 34
    for i, w in enumerate(widths, 1):
        s.column_dimensions[L(i)].width = w
    s.page_setup.orientation, s.page_setup.fitToWidth, s.page_setup.fitToHeight = "landscape", 1, 0
    s.sheet_properties.pageSetUpPr.fitToPage = True
    return s


def table(s, row, head, rows, formats=None, wrap=(), inputs=()):
    """Writes a table and returns the number of its first and last line."""
    for i, h in enumerate(head, 1):
        c = s.cell(row, i, h)
        c.font, c.fill = font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=INK)
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="right" if (formats or {}).get(i) else "left", indent=1)
    s.row_dimensions[row].height = 32
    for r, values in enumerate(rows, row + 1):
        for i, v in enumerate(values, 1):
            c = s.cell(r, i, v)
            c.font, c.border = font(), Border(bottom=line)
            number = bool((formats or {}).get(i))
            c.alignment = Alignment(wrap_text=i in wrap, vertical="top", horizontal="right" if number else "left", indent=1)
            if number:
                c.number_format = formats[i]
            c.fill = PatternFill("solid", fgColor=INPUT if i in inputs else BAR if (r - row) % 2 else "FFFFFF")
    return row + 1, row + len(rows)


def day(v):
    return dt.date.fromisoformat(v[:10]) if v else None


def build():
    r, plan, review, control = (json.loads((DATA / f"{n}.json").read_text()) for n in ("results", "actions", "review", "control"))
    con = connect(read_only=True)
    inv = r["invoices"]
    wb = Workbook()
    wb.remove(wb.active)

    # ------------------------------------------------ read me
    s = sheet(
        wb,
        "Read me",
        "Working papers: Every Line Checked",
        f"Audit tests on every invoice line of a public telecom fund. State of the data: {r['as_of']}. Nobody outside this project has been asked anything, so nothing in this file is a finding.",
        (26, 100),
    )
    table(s, 4, ("Sheet", "What it is for"), [
        ("Summary", "The main numbers. Every one is a formula that adds up the other sheets."),
        ("Control totals", "Lines and money at the publisher and here. If they differ, no test counts."),
        ("Exposure", "How much could be lost, under three written assumptions. Choose one in the yellow cell."),
        ("Short list", "The 50 requests with most of the open money. The yellow columns are for the reviewer."),
        ("Open requests", f"All {inv['paid_twice']['by_status']['open']['requests']:,} requests with a repeated line that no record explains."),
        ("Open lines", f"All {inv['paid_twice']['by_status']['open']['n']:,} lines behind them, with the line number of the public file."),
        ("Tests", "All 15 tests with their question, their result and a check that nothing got lost on the way."),
        ("Actions", "Twelve proposals with owner, first step and a column for the status."),
        ("Sample size", "How large would a sample have to be to find one of the open lines? Change the yellow cells."),
    ], wrap=(2,))  # fmt: skip
    for n, (a, b) in enumerate(
        [
            ("Yellow cells", "Only these are meant to be changed. One example is filled in on the first line of the short list."),
            ("Codes", "Names of suppliers, customers and requests are replaced by codes, because a question is not a judgement."),
            ("Sources", "USAC Open Data, tables jpiu-tj8h and qdmp-ygft (public domain). Purchases: BPI Challenge 2019, B. van Dongen, 4TU.ResearchData, CC BY 4.0."),
            ("Made by", "Amrin Barata. The programs behind every sheet: github.com/barata90/every-line-checked"),
        ],
        15,
    ):
        s.cell(n, 1, a).font, s.cell(n, 2, b).font = font(bold=True), font()
        s.cell(n, 1).alignment, s.cell(n, 2).alignment = Alignment(vertical="top", indent=1), Alignment(wrap_text=True, vertical="top", indent=1)
        s.row_dimensions[n].height = 30
    s["A15"].fill = PatternFill("solid", fgColor=INPUT)

    summary = sheet(wb, "Summary", "Summary", "Each number is a formula. Click a cell to see what it adds up.", (52, 22, 70))

    # ------------------------------------------------ control totals
    s = sheet(wb, "Control totals", "Is the file complete?", f"The publisher was asked for its own count and sum on {control['checked'][:10]}. The difference must be zero.", (24, 20, 20, 16, 24, 24, 16, 14))
    rows = [
        (
            n.capitalize(),
            control[n]["publisher"]["rows"],
            control[n]["here"]["rows"],
            f"=C{i}-B{i}",
            float(control[n]["publisher"]["sum"]),
            float(control[n]["here"]["sum"]),
            f"=ROUND(F{i}-E{i},2)",
            f'=IF(AND(D{i}=0,G{i}=0),"complete","STOP")',
        )
        for i, n in enumerate(("invoices", "agreements"), 5)
    ]
    table(s, 4, ("File", "Lines at the publisher", "Lines here", "Difference", "Money at the publisher", "Money here", "Difference", "Decision"), rows, {2: INT, 3: INT, 4: INT, 5: USD, 6: USD, 7: USD})
    s["A9"], s["A10"] = "Purchases", "The publisher gives a fingerprint of the file (MD5) instead of a count. It is equal: " + control["purchases"]["here"]["md5"]
    s["A9"].font, s["A10"].font = font(bold=True), font()

    # ------------------------------------------------ open requests and lines
    req = con.execute("""
        select r.code, s.code, c.code, coalesce(o.state, ''), o.year, o.rhythm, o.lines::int, o.repeated::double, o.above_month::double, o.above_year::double, o.agreed::double, o.paid::double, o.pattern
        from open_requests o left join codes r on r.kind = 'R' and r.official = o.request left join codes s on s.kind = 'S' and s.official = o.supplier left join codes c on c.kind = 'C' and c.official = o.customer
        order by o.repeated desc, r.code""").fetchall()
    lines = con.execute("""
        select t.line, r.code, s.code, coalesce(t.state, ''), t.year, t.received, coalesce(t.billed, t.delivered), t.earlier_line, t.asked::double, t.paid::double
        from t_paid_twice t left join codes r on r.kind = 'R' and r.official = t.request left join codes s on s.kind = 'S' and s.official = t.supplier where t.status = 'open' order by t.line""").fetchall()

    s = sheet(wb, "Exposure", "How much could be lost?", "The same open lines, counted under three assumptions. The amounts must never be added up.", (52, 24, 78))
    first, last = 5, 4 + len(req)
    table(s, 4, ("Assumption", "Amount", "What it means"), [(a, f"=SUM('Open requests'!{c}{first}:{c}{last})", note) for (k, a, note), c in zip(LEVELS, "HIJ", strict=True)], {2: USD}, wrap=(3,))
    s["A9"], s["B9"] = "Choose an assumption", LEVELS[1][1]
    s["A10"], s["B10"] = "Amount for this choice", "=INDEX(B5:B7,MATCH(B9,A5:A7,0))"
    s["A9"].font = s["A10"].font = s["B10"].font = font(bold=True)
    s["A9"].alignment, s["A10"].alignment, s["B10"].alignment = Alignment(vertical="center", indent=1), Alignment(indent=1), Alignment(horizontal="right", indent=1)
    s["B9"].font, s["B9"].fill, s["B9"].alignment, s["B10"].number_format = font(), PatternFill("solid", fgColor=INPUT), Alignment(wrap_text=True), USD
    s.row_dimensions[9].height = 44
    dv = DataValidation(type="list", formula1="$A$5:$A$7", allow_blank=False)
    s.add_data_validation(dv)
    dv.add("B9")
    kinds = [p["pattern"] for p in r["exposure"]["patterns"]]
    s["A12"] = "What kind of question is it?"
    s["A12"].font = font(bold=True, size=13)
    ask = {p["pattern"]: p["ask"] for p in r["exposure"]["patterns"]}
    a, b = table(s, 13, ("Kind of question", "Requests", "What to ask"), [(k, f"=COUNTIF('Open requests'!M{first}:M{last},A{i})", ask[k]) for i, k in enumerate(kinds, 14)], {2: INT}, wrap=(1, 3))
    s.cell(b + 1, 1, "Together").font = s.cell(b + 1, 2, f"=SUM(B{a}:B{b})").font = font(bold=True)
    s.cell(b + 1, 2).number_format = INT
    s.cell(b + 1, 1).alignment, s.cell(b + 1, 2).alignment = Alignment(indent=1), Alignment(horizontal="right", indent=1)
    chart = BarChart()
    chart.type, chart.style, chart.legend, chart.roundedCorners = "bar", 10, None, False
    chart.title, chart.title.overlay = "Three assumptions, three amounts (US$)", False
    chart.add_data(Reference(s, min_col=2, min_row=5, max_row=7))
    chart.set_categories(Reference(s, min_col=1, min_row=5, max_row=7))
    chart.x_axis.delete = chart.y_axis.delete = False
    chart.x_axis.scaling.orientation, chart.y_axis.number_format, chart.y_axis.majorGridlines = "maxMin", '#,##0,,"M"', None
    chart.series[0].graphicalProperties.solidFill, chart.gapWidth = "DE2A78", 60
    chart.height, chart.width = 7, 22
    s.add_chart(chart, "A21")

    s = sheet(
        wb,
        "Short list",
        "The 50 requests with most of the open money",
        "Yellow columns are for the reviewer: decision, reason, initials and date. The first line shows an example.",
        (7, 15, 14, 14, 8, 9, 10, 19, 11, 12, 19, 19, 54, 19, 46, 11, 14),
    )
    rows = [
        (
            x["rank"],
            x["request"],
            x["supplier"],
            x["customer"],
            x["state"] or "",
            x["year"],
            x["open_lines"],
            x["open_money"],
            f"=H{i}/'Exposure'!$B$5",
            f"=SUM(I$5:I{i})",
            x["above_month"],
            x["above_year"],
            x["pattern"],
            "Ask the question" if i == 5 else None,
            "Example: March 2021 is far above the agreed month" if i == 5 else None,
            "AB" if i == 5 else None,
            dt.date(2026, 12, 26) if i == 5 else None,
        )
        for i, x in enumerate(review["list"], 5)
    ]
    a, b = table(
        s,
        4,
        (
            "Rank",
            "Request",
            "Supplier",
            "Customer",
            "State",
            "Year",
            "Lines",
            "Paid on repeated lines",
            "Share",
            "Share so far",
            "Above the agreed month",
            "Above the agreed year",
            "Kind of question",
            "Decision",
            "Reason",
            "Initials",
            "Date",
        ),
        rows,
        {7: INT, 8: USD, 9: PCT, 10: PCT, 11: USD, 12: USD, 17: "yyyy-mm-dd"},
        wrap=(13, 15),
        inputs=(14, 15, 16, 17),
    )
    dv = DataValidation(type="list", formula1='"Ask the question,Leave it,More data first"', allow_blank=True)
    s.add_data_validation(dv)
    dv.add(f"N{a}:N{b}")
    s.conditional_formatting.add(f"O{a}:O{b}", FormulaRule(formula=[f'AND(N{a}="Leave it",O{a}="")'], fill=PatternFill("solid", bgColor="FDEAF2")))
    s.freeze_panes, s.auto_filter.ref = "C5", f"A4:Q{b}"
    s.cell(b + 1, 7, f"=SUM(G{a}:G{b})").number_format, s.cell(b + 1, 8, f"=SUM(H{a}:H{b})").number_format = INT, USD
    s.cell(b + 1, 7).font = s.cell(b + 1, 8).font = font(bold=True)
    short = (a, b)

    s = sheet(wb, "Open requests", "All requests with a repeated line that no record explains", "One line for each request, the largest amount first.", (15, 14, 14, 8, 9, 15, 9, 20, 20, 20, 20, 20, 54))
    _, last_req = table(
        s,
        4,
        ("Request", "Supplier", "Customer", "State", "Year", "Billed", "Lines", "Every repeated line", "Above the agreed month", "Above the agreed year", "Agreed for the year", "Paid for the year", "Kind of question"),
        req,
        {7: INT, 8: USD, 9: USD, 10: USD, 11: USD, 12: USD},
    )
    s.freeze_panes, s.auto_filter.ref = "B5", f"A4:M{last_req}"

    s = sheet(
        wb,
        "Open lines",
        "All repeated lines that were paid and that no record explains",
        "The line number counts the lines of the public file, sorted as in audit/fetch.py. The earlier line is the one it repeats.",
        (13, 15, 14, 8, 9, 14, 14, 14, 18, 18),
    )
    _, last_line = table(s, 4, ("Line", "Request", "Supplier", "State", "Year", "Received", "Month billed", "Earlier line", "Asked", "Paid"), lines, {1: INT, 6: "yyyy-mm-dd", 7: "yyyy-mm", 8: INT, 9: USD, 10: USD})
    s.freeze_panes, s.auto_filter.ref = "B5", f"A4:J{last_line}"

    # ------------------------------------------------ tests
    s = sheet(
        wb,
        "Tests",
        "Fifteen tests and what became of every line they found",
        "The last column checks that the parts add up to the whole. Purchase values are multiplied by a secret number of the publisher.",
        (11, 34, 50, 12, 14, 13, 15, 12, 20, 10, 12),
    )
    tests, buy = {t["id"]: t for t in r["tests"]}, r["purchases"]["tests"]
    from audit.invoices import head
    from audit.paths import SQL

    rows = []
    for t in tests.values():
        i = 5 + len(rows)
        rows.append(
            (
                "Invoices",
                t["name"],
                head(SQL / "invoices" / f"{t['id']}.sql")["question"],
                t["found"],
                t["stopped"],
                t["explained"],
                t["unknown"],
                t["open"],
                t["open_amount"],
                "in use" if t["monthly"] else "not used",
                f'=IF(D{i}=SUM(E{i}:H{i}),"adds up","CHECK")',
            )
        )
    for t in buy:
        i, k = 5 + len(rows), lambda name, t=t: t["by_status"].get(name, {}).get("n", 0)
        rows.append(
            (
                "Purchases",
                t["name"],
                head(SQL / "purchases" / f"{t['id']}.sql")["question"],
                t["found"],
                k("stopped"),
                k("explained") + k("returned"),
                k("cannot be checked"),
                k("open"),
                t["by_status"].get("open", {}).get("value", 0),
                "in use",
                f'=IF(D{i}=SUM(E{i}:H{i}),"adds up","CHECK")',
            )
        )
    a, b = table(
        s,
        4,
        ("Area", "Test", "Question", "Found", "Stopped before", "Explained", "Cannot be checked", "Open", "Open amount (US$, or €)", "Status", "Check"),
        rows,
        {4: INT, 5: INT, 6: INT, 7: INT, 8: INT, 9: "#,##0"},
        wrap=(2, 3),
    )
    s.freeze_panes = "C5"
    checks = (a, b)

    # ------------------------------------------------ actions
    s = sheet(wb, "Actions", "Twelve proposals", "No action has been started. Choose a status when that changes.", (6, 12, 11, 46, 28, 20, 62, 52, 16))
    a, b = table(
        s,
        4,
        ("No.", "Area", "Priority", "Action", "Owner", "Amount", "Why", "First step", "Status"),
        [(x["id"], x["area"], x["priority"], x["action"], x["owner"], x["money"], x["why"], x["first_step"], x["status"]) for x in plan["actions"]],
        {6: "#,##0"},
        wrap=(4, 5, 7, 8),
        inputs=(9,),
    )
    dv = DataValidation(type="list", formula1='"Proposed,Agreed,Started,Done,Refused"', allow_blank=False)
    s.add_data_validation(dv)
    dv.add(f"I{a}:I{b}")
    s.freeze_panes = "D5"
    acts = (a, b)

    # ------------------------------------------------ sample size
    s = sheet(wb, "Sample size", "Why not take a sample?", "How likely is it that a sample contains at least one of the open lines? Change the yellow cells.", (52, 20, 60))
    table(
        s,
        4,
        ("Assumption", "Value", "Where it comes from"),
        [
            ("Lines in the file", "='Control totals'!C5", "Sheet Control totals"),
            ("Open lines", f"=COUNT('Open lines'!A5:A{last_line})", "Sheet Open lines"),
            ("Size of the sample", 25, "A common choice for a control that runs many times a day"),
            ("Wanted chance to see at least one", 0.95, "Your choice"),
        ],
        {2: INT},
    )
    s["B8"].number_format = "0%"
    for c in ("B7", "B8"):
        s[c].fill = PatternFill("solid", fgColor=INPUT)
    for n, (a_, f, fmt, why) in enumerate(
        [
            ("Chance that this sample shows at least one open line", "=1-(1-B6/B5)^B7", "0.0%", "1 − (share of good lines) to the power of the sample size"),
            ("Lines needed for the wanted chance", "=ROUNDUP(LN(1-B8)/LN(1-B6/B5),0)", INT, "Only one of the open lines would be seen, not all of them"),
        ],
        10,
    ):
        s.cell(n, 1, a_).font, s.cell(n, 2, f).font, s.cell(n, 3, why).font = font(bold=True), font(bold=True, size=13), font(color=SOFT)
        s.cell(n, 2).number_format = fmt
        s.row_dimensions[n].height = 24

    # ------------------------------------------------ summary
    A, B = short
    rows = [
        ("Invoice lines checked", "='Control totals'!C5", INT, "All lines of the public file. No sample."),
        ("Money paid on them", "='Control totals'!F5", USD, "Sum of the amounts that the fund approved."),
        ("Are the files complete?", "=IF(COUNTIF('Control totals'!H5:H6,\"complete\")=2,\"yes\",\"STOP\")", None, "Count and sum equal the numbers of the publisher."),
        ("Repeated lines paid, not explained", f"=COUNT('Open lines'!A5:A{last_line})", INT, "Counted from the sheet Open lines."),
        ("Money paid on these lines", f"=SUM('Open lines'!J5:J{last_line})", USD, "Added up from the sheet Open lines."),
        ("The same money, added up by request", f"=SUM('Open requests'!H5:H{last_req})", USD, "Must be equal to the line above."),
        ("Do both sums agree?", "=IF(ROUND(B9-B10,2)=0,\"yes\",\"CHECK\")", None, "Two ways, one result."),
        ("Requests to ask about", f"=COUNTA('Open requests'!A5:A{last_req})", INT, ""),
        ("Share of the money on the short list", f"=SUM('Short list'!H{A}:H{B})/B9", PCT, "Fifty requests are enough to start."),
        ("Possible loss, for the assumption chosen on the sheet Exposure", "='Exposure'!B10", USD, "Change the assumption there and this number follows."),
        ("Tests whose parts add up", f"=COUNTIF('Tests'!K{checks[0]}:K{checks[1]},\"adds up\")", INT, "Must be 15."),
        ("Requests decided by a reviewer", f"=COUNTA('Short list'!N{A}:N{B})", INT, "The first one is an example."),
        ("Letters to write", f"=COUNTIF('Short list'!N{A}:N{B},\"Ask the question\")", INT, ""),
        ("Actions not finished", f"=COUNTA('Actions'!I{acts[0]}:I{acts[1]})-COUNTIF('Actions'!I{acts[0]}:I{acts[1]},\"Done\")-COUNTIF('Actions'!I{acts[0]}:I{acts[1]},\"Refused\")", INT, "Of twelve proposals."),
    ]  # fmt: skip
    table(summary, 4, ("Question", "Answer", "Where it comes from"), [(a, f, w) for a, f, _, w in rows], wrap=(1, 3))
    for n, (_, _, fmt, _) in enumerate(rows, 5):
        c = summary.cell(n, 2)
        c.font, c.alignment = font(bold=True), Alignment(horizontal="right", vertical="top", indent=1)
        if fmt:
            c.number_format = fmt
    wb.properties.creator, wb.properties.title = "Amrin Barata", "Every Line Checked: working papers"
    wb.properties.created = wb.properties.modified = dt.datetime(2026, 12, 26)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    return len(req), len(lines)


def fill_values():
    """Excel works out every formula when it opens the file. A preview on a phone does not. So LibreOffice works them out once
    on a copy, and the results are written next to the formulas. The formulas and the layout stay as they are."""
    office = os.environ.get("SOFFICE", "soffice").split()
    if not shutil.which(office[0]):
        return print("LibreOffice is missing: the formulas have no stored results")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([*office, "--headless", "--convert-to", "xlsx", "--outdir", tmp, str(OUT)], check=True, capture_output=True, timeout=300)
        values = load_workbook(Path(tmp) / OUT.name, data_only=True)
    count = 0

    def result(sheet):
        def one(m):
            nonlocal count
            v = values[sheet][m["cell"]].value
            assert v is not None and not str(v).startswith("#"), f"{sheet} {m['cell']}: {v}"
            count += 1
            style = re.sub(r' t="\w+"', "", m["rest"])
            kind = "" if isinstance(v, int | float) else ' t="str"'
            return f'<c r="{m["cell"]}"{style}{kind}>{m["formula"]}<v>{escape(str(v))}</v></c>'

        return one

    names = load_workbook(OUT, read_only=True).sheetnames
    old = zipfile.ZipFile(OUT)
    parts = [(i, old.read(i)) for i in old.infolist()]
    old.close()
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as new:
        for info, data in parts:
            if m := re.fullmatch(r"xl/worksheets/sheet(\d+)\.xml", info.filename):
                data = re.sub(r'<c r="(?P<cell>[A-Z]+\d+)"(?P<rest>[^>]*)>(?P<formula><f>.*?</f>)<v\s*/?>(?:</v>)?</c>', result(names[int(m[1]) - 1]), data.decode()).encode()
            new.writestr(info.filename, data)
    return count


if __name__ == "__main__":
    print(build())
    print(fill_values(), "formulas with a stored result")
    steady(OUT)
