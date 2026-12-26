"""Load the purchase orders of a real company group and run every test on all lines.

The source is an event log from the group's SAP system: 251,734 purchase lines and 1,595,923 recorded steps.
"""

import re

import pyarrow as pa
import pyarrow.parquet as pq
from lxml import etree

from .paths import CACHE, SQL

TESTS = ["order_after_invoice", "one_account_orders_and_receives", "records_and_releases", "records_and_closes", "paid_without_delivery", "more_invoices_than_deliveries", "impossible_date", "price_change_after_invoice"]
LINE = {"concept:name": "id", "Purchasing Document": "document", "Company": "company", "Document Type": "document_type", "Item Type": "item_type", "Item Category": "flow",
        "Vendor": "supplier", "Spend area text": "area", "Sub spend area text": "sub_area", "GR-Based Inv. Verif.": "invoice_after_delivery", "Goods Receipt": "needs_delivery"}  # fmt: skip


def read():
    """The file is 728 MB of XML. It is read once, line by line, and kept as two compact tables."""
    folder = CACHE / "purchases"
    if (folder / "steps.parquet").exists():
        return
    lines, steps = {v: [] for v in LINE.values()}, {k: [] for k in ("id", "n", "step", "account", "value", "at")}
    for _, trace in etree.iterparse(folder / "BPI_Challenge_2019.xes", events=("end",), huge_tree=True):
        if etree.QName(trace).localname != "trace":
            continue
        facts, n = {}, 0
        for child in trace:
            if etree.QName(child).localname == "event":
                n += 1
                e = {c.get("key"): c.get("value") for c in child}
                steps["n"].append(n)
                steps["step"].append(e["concept:name"])
                steps["account"].append(e["User"])
                steps["value"].append(float(e["Cumulative net worth (EUR)"]))
                steps["at"].append(e["time:timestamp"])
            else:
                facts[child.get("key")] = child.get("value")
        steps["id"].extend([facts["concept:name"]] * n)
        for k, v in LINE.items():
            lines[v].append(facts[k])
        trace.clear()
        while trace.getprevious() is not None:
            del trace.getparent()[0]
    pq.write_table(pa.table(lines), folder / "lines.parquet", compression="zstd")
    pq.write_table(pa.table(steps), folder / "steps.parquet", compression="zstd")


def run(con):
    read()
    con.execute((SQL / "20_purchases.sql").read_text().replace("{cache}", str(CACHE)))
    for name in TESTS:
        con.execute((SQL / "purchases" / f"{name}.sql").read_text())


if __name__ == "__main__":
    from .invoices import connect

    con = connect()
    run(con)
    print(con.sql("select count(*) lines, sum(steps) steps, sum(value) / 1e6 meur, count(distinct supplier) suppliers, count(distinct document) documents from purchases").df().to_string())
    for name in TESTS:
        print(re.sub("_", " ", name))
        print(con.sql(f"select status, because, count(*) n, sum(value) / 1e6 meur, count(distinct supplier) suppliers from p_{name} group by 1, 2 order by 1, 4 desc").df().to_string())
