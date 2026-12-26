"""Load the invoice lines and run every test on all of them."""

import re

import duckdb

from .paths import CACHE, SQL, WAREHOUSE

MONTHLY = ["paid_twice", "too_late", "future_date", "above_agreement", "cost_times_discount"]  # approved for the monthly run
TRIED = ["outside_year", "other_supplier"]  # tried and not approved: too many false alarms


def connect(read_only=False):
    con = duckdb.connect(str(WAREHOUSE), read_only=read_only)
    con.execute("set threads = 2; set preserve_insertion_order = false")
    return con


def one(con, query):
    return con.execute(query).fetchall()[0]


def script(con, path):
    con.execute(path.read_text().replace("{cache}", str(CACHE)))


def head(path):
    """The comment block of a test: question, risk, rule and so on."""
    out = {"id": path.stem}
    for row in path.read_text().splitlines():
        m = re.match(r"-- ([a-z ]+): (.+)", row)
        if m:
            out[m[1].replace(" ", "_")] = m[2]
        elif not row.startswith("--"):
            break
    out["codes"] = re.findall(r"\d+", out.get("reviewer_codes", ""))
    return out


def load(con):
    for name in ("10_invoices", "11_agreements", "12_totals"):
        script(con, SQL / f"{name}.sql")


def test(con):
    for name in MONTHLY + TRIED:
        script(con, SQL / "invoices" / f"{name}.sql")
    script(con, SQL / "30_exposure.sql")


if __name__ == "__main__":
    con = connect()
    load(con)
    test(con)
    for name in MONTHLY + TRIED:
        print(name)
        print(con.sql(f"select status, because, count(*) n, sum(at_stake)::double / 1e6 musd, count(distinct request) requests from t_{name} group by 1, 2 order by 1, 3 desc").df().to_string())
