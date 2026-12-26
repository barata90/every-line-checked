"""The lines that anyone can test again in the browser.

One pair of files per funding year: the invoice lines and the agreements. Suppliers, customers, requests and invoices are
running numbers. A few requests have lines in two years. Their lines go into both files, with the other year written down, so
the SQL that runs in the browser is the same file that runs here and gives the same result for every year.
"""

import gzip
import json

import numpy as np

from .paths import EVIDENCE

LINES = """
    select l.line, case when l.year is distinct from {year} then coalesce(l.year, 0) end::smallint as other_year,             -- 0: no year on file
        dense_rank() over (order by l.invoice)::int as invoice, l.sender, s.number as supplier, c.number as customer, r.number as request, l.state, l.rhythm,
        l.received, l.billed, l.delivered, l.last_day, (l.cost * 100)::bigint as cost, l.discount::float as discount, (l.asked * 100)::bigint as asked,
        case when l.paid is distinct from l.asked then (coalesce(l.paid, 0) * 100)::bigint end as paid,      -- empty: paid as asked. Four lines have no decision on file: nothing paid
        nullif(array_to_string(l.reasons, ' '), '') as reasons
    from lines l
    left join codes r on r.kind = 'R' and r.official = l.request
    left join codes s on s.kind = 'S' and s.official = l.supplier
    left join codes c on c.kind = 'C' and c.official = l.customer
    where {where} order by request, billed, delivered, asked, line"""
AGREEMENTS = """
    select r.number as request, s.number as supplier, c.number as customer, a.state, nullif(a.year, {year})::smallint as other_year, (a.agreed * 100)::bigint as agreed, (a.per_month * 100)::bigint as per_month, a.months::float as months, (a.one_time * 100)::bigint as one_time, (a.paid * 100)::bigint as paid
    from agreements a join codes r on r.kind = 'R' and r.official = a.request
    left join codes s on s.kind = 'S' and s.official = a.supplier
    left join codes c on c.kind = 'C' and c.official = a.customer
    where (a.year = {year} and a.paid > 0) or a.request in (select request from lines where year = {year}) order by 1"""


def years(con):
    return [y for (y,) in con.execute("select distinct year from lines where year >= 2017 order by 1").fetchall()]


def write(con):
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    how = "(format parquet, compression zstd, compression_level 19, row_group_size 60000)"
    parts = [("before-2017", "(l.year < 2017 or l.year is null)", None)] + [(str(y), f"l.year = {y} or l.request in (select request from lines where year = {y})", y) for y in years(con)]
    listing = []
    for name, where, year in parts:
        file = EVIDENCE / f"lines-{name}.parquet"
        con.execute(f"copy ({LINES.format(where=where, year=year or 'l.year')}) to '{file}' {how}")
        n, asked, paid = con.execute(f"select count(*), sum(asked)::double / 100, sum(coalesce(paid, asked))::double / 100 from read_parquet('{file}') where other_year is null").fetchall()[0]
        row = {"year": name, "lines": n, "asked": asked, "paid": paid, "bytes": file.stat().st_size}
        if year:
            other = EVIDENCE / f"agreements-{name}.parquet"
            con.execute(f"copy ({AGREEMENTS.format(year=year)}) to '{other}' {how}")
            row |= {"agreements": con.execute(f"select count(*) from read_parquet('{other}')").fetchall()[0][0], "bytes": row["bytes"] + other.stat().st_size}
        listing.append(row)
    (EVIDENCE / "files.json").write_text(json.dumps(listing, indent=1))
    return listing


def dots(con):
    """Four bits per line for the picture on the front page. Three bits hold the result: 0 paid as asked, 1 refused or reduced,
    2 explained, 3 cannot be checked, 4 open. The fourth bit says that a new invoice starts here."""
    d = con.sql("""
        select case when t.status = 'open' then 4 when t.status = 'cannot be checked' then 3 when t.status in ('explained', 'returned') then 2 when l.asked > 0 and l.paid < l.asked then 1 else 0 end::utinyint as k,
            (l.invoice is distinct from lag(l.invoice) over (order by l.line))::utinyint as starts
        from lines l left join t_paid_twice t using (line) order by l.line""").fetchnumpy()
    result, k = d["k"], d["k"] | (d["starts"] << 3)
    pairs = np.append(k, 0) if len(k) % 2 else k
    (EVIDENCE / "dots.bin").write_bytes(gzip.compress((pairs[0::2] | (pairs[1::2] << 4)).astype(np.uint8).tobytes(), 9, mtime=0))
    asked = con.execute("select line, round(paid * 100)::bigint from t_paid_twice where status = 'open' order by line").fetchall()
    (EVIDENCE / "open.json").write_text(json.dumps({"lines": [n for n, _ in asked], "cents": [c for _, c in asked]}, separators=(",", ":")))
    first = con.execute("select received::varchar, min(line) from lines group by 1 order by 1").fetchall()
    (EVIDENCE / "days.json").write_text(json.dumps({"lines": len(k), "count": np.bincount(result, minlength=5).tolist(), "days": [d for d, _ in first], "first": [n for _, n in first]}, separators=(",", ":")))
    return np.bincount(result, minlength=5).tolist()


if __name__ == "__main__":
    from . import codes
    from .invoices import connect

    con = connect()
    codes.register(con)
    for r in write(con):
        print(r)
    print(dots(con))
