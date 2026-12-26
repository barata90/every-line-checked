"""The same twelve tests for any payment list. The page "Your own file" runs these SQL files in the browser.

    python -m audit.your_file payments.csv --supplier Vendor --number "Invoice no" --day Date --amount Amount --limit 10000
"""

import argparse
import datetime
import json
from pathlib import Path

import duckdb

from .invoices import head
from .paths import SQL

FOLDER = SQL / "your-file"
ORDER = ["repeated_invoice", "similar_number", "same_person", "split", "below_limit", "same_day_amount", "unusual_amount", "impossible_day", "weekend", "round_amount", "empty_field", "first_digits"]
FIELDS = ["supplier", "number", "day", "amount", "entered_by", "approved_by", "entity"]
DAYS = {"day first": "'%d/%m/%Y', '%d-%m-%Y', '%d.%m.%Y', '%d/%m/%y', '%d.%m.%y'", "month first": "'%m/%d/%Y', '%m-%d-%Y', '%m/%d/%y'"}
AMOUNTS = {"1,234.56": "replace(amount, ',', '')", "1.234,56": "replace(replace(amount, '.', ''), ',', '.')"}
WEEKENDS = {"Saturday and Sunday": (6, 0), "Friday and Saturday": (5, 6), "Sunday only": (0, 0)}


def prepare(columns, limit, today, days="day first", amounts="1,234.56", weekend="Saturday and Sunday"):
    text = (FOLDER / "00_lines.sql").read_text()
    for f in FIELDS:
        text = text.replace("{" + f + "}", '"' + columns[f].replace('"', '""') + '"' if columns.get(f) else "null::varchar")
    a, b = WEEKENDS[weekend]
    for k, v in {"day_formats": DAYS[days], "amount_text": AMOUNTS[amounts], "limit": str(limit), "today": str(today), "weekend_1": str(a), "weekend_2": str(b)}.items():
        text = text.replace("{" + k + "}", v)
    return text


def run(file, columns, limit=10_000, today=None, **how):
    con = duckdb.connect()
    con.execute(f"create table raw as select * from read_csv('{file}', all_varchar = true, header = true)")
    con.execute(prepare(columns, limit, today or datetime.date.today(), **how))
    out = {}
    for name in ORDER:
        h = head(FOLDER / f"{name}.sql")
        need = [n.strip() for n in h["needs"].split(",")]
        ready = [n for n in need if n != "limit" and not columns.get(n)]
        out[name] = {"name": h["name"], "strength": h["strength"], "missing": ready, "rows": [] if ready else con.execute((FOLDER / f"{name}.sql").read_text()).fetchall()}
    return con, out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("file", type=Path)
    for f in FIELDS:
        p.add_argument("--" + f.replace("_", "-"), default=None)
    p.add_argument("--limit", type=float, default=10_000)
    p.add_argument("--today", default=None)
    p.add_argument("--planted", type=Path, default=None, help="a file with the lines of the planted problems")
    a = p.parse_args()
    con, found = run(a.file, {f: getattr(a, f) for f in FIELDS}, a.limit, a.today)
    print(con.sql("select count(*) as lines, count(day) as days, min(day), max(day), sum(amount)::double as total, median(amount)::double as middle from lines").fetchall())
    key = json.loads(a.planted.read_text()) if a.planted else {}
    for name, r in found.items():
        lines = {x[0] for x in r["rows"]}
        if name == "first_digits":
            total = sum(n for _, n in r["rows"])
            print(f"{r['name']:36}", " ".join(f"{d}:{n / total:.1%}" for d, n in r["rows"]))
            continue
        known = f"planted {len(key[name])}, found {len(lines & set(key[name]))}, others {len(lines - set(key[name]))}" if name in key else ""
        print(f"{r['name']:36} {len(lines):5} lines  {sum(float(x[2] or 0) for x in r['rows']):14,.2f}  {known}  {r['rows'][0] if r['rows'] else ''} {'needs ' + ', '.join(r['missing']) if r['missing'] else ''}")


if __name__ == "__main__":
    main()
