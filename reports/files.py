"""The other files for download: the full lists, the letters, the Power BI project and the tests, each with a short guide.

    python -m reports.files
"""

import csv
import io
import subprocess
import zipfile

from audit.invoices import connect
from audit.paths import ROOT, SITE, SQL

OUT = SITE / "files"
POWER_BI = """Every Line Checked, as a Power BI project
==========================================

1. Unpack this folder.
2. Open "Every Line Checked.pbip" with Power BI Desktop (Windows).
3. Press "Refresh". The data comes from https://every-line-checked.vercel.app/bi/ and needs no account.

The tables, the formulas and the pages are plain text files. They are made by powerbi/build.py from the same
description as the NusaBI report, so both show the same numbers.

The project follows the file rules that Microsoft publishes, and a program checks it against them.
It has not been opened in Power BI Desktop yet. If something does not open, please write to me on GitHub.

Amrin Barata, https://github.com/barata90/every-line-checked
"""
TESTS = """All tests of Every Line Checked
===============================

invoices/     seven tests for the invoices of a public fund
purchases/    eight tests for a purchase system with orders, deliveries, invoices and payments
your-file/    twelve general tests for any list of payments. They also run on https://every-line-checked.vercel.app/your-file

The files with a number in front prepare the tables. 30_exposure.sql counts the possible loss in three ways.

Every file begins with the question, the rule and the limits of the test in plain words.
The language is SQL for DuckDB (https://duckdb.org), which is free and runs on any computer:

    pip install duckdb
    git clone https://github.com/barata90/every-line-checked
    cd every-line-checked && pip install -e .
    python -m audit.your_file my-payments.xlsx

Amrin Barata. MIT licence.
"""


def table(name, con, sql):
    q = con.execute(sql)
    head = [d[0] for d in q.description]
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(head)
    rows = q.fetchall()
    w.writerows([["" if v is None else f"{v:.2f}" if isinstance(v, float) else v for v in r] for r in rows])
    (OUT / name).write_text(out.getvalue())
    return len(rows)


def pack(name, guide, files):
    """A ZIP file that is the same, byte for byte, as long as its content is the same."""
    with zipfile.ZipFile(OUT / name, "w", zipfile.ZIP_DEFLATED) as z:
        for path, data in [("Read me first.txt", guide.encode())] + sorted(files):
            info = zipfile.ZipInfo(path, (2026, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, data)
    return len(files)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    con = connect(read_only=True)
    coded = "left join codes r on r.kind = 'R' and r.official = x.request left join codes s on s.kind = 'S' and s.official = x.supplier left join codes c on c.kind = 'C' and c.official = x.customer"
    requests = table("open-requests.csv", con, f"""
        select row_number() over (order by x.repeated desc, r.code)::int as "rank", r.code as "request", s.code as "supplier", c.code as "customer", x.state as "state", x.year as "funding year", x.rhythm as "billed", x.lines::int as "repeated lines",
               x.repeated::double as "paid on repeated lines", x.above_month::double as "above the agreed month", x.above_year::double as "above the agreed year", x.agreed::double as "agreed for the year", x.paid::double as "paid for the year", x.pattern as "kind of question"
        from open_requests x {coded} order by 1""")
    lines = table("open-lines.csv", con, f"""
        select x.line as "line", x.earlier_line as "earlier line", r.code as "request", s.code as "supplier", c.code as "customer", x.state as "state", x.year as "funding year", x.received as "received", strftime(coalesce(x.billed, x.delivered), '%Y-%m') as "month billed", x.asked::double as "asked", x.paid::double as "paid"
        from t_paid_twice x {coded} where x.status = 'open' order by 1""")
    here = ROOT / "powerbi"
    project = [(str(f.relative_to(here)), f.read_bytes()) for f in here.rglob("*") if f.is_file() and "Every Line Checked" in str(f.relative_to(here)) and "__pycache__" not in f.parts]
    tests = [(str(f.relative_to(SQL)), f.read_bytes()) for f in SQL.rglob("*.sql")]
    print(requests, "requests,", lines, "lines,", pack("power-bi-project.zip", POWER_BI, project), "files for Power BI,", pack("audit-tests.zip", TESTS, tests), "SQL files")
    letters = OUT / "draft-letters.docx"
    subprocess.run(["node", str(ROOT / "reports" / "letters.mjs"), str(SITE / "data" / "review.json"), str(letters)], check=True, timeout=120)
    old = zipfile.ZipFile(letters)
    parts = [(i.filename, old.read(i)) for i in old.infolist() if not i.is_dir()]  # Word does not like entries for folders
    old.close()
    with zipfile.ZipFile(letters, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts:
            z.writestr(name, data)


if __name__ == "__main__":
    main()
