"""Names stay out of every page.

An open question is not a finding, and nobody has been asked for their side yet. So suppliers, customers and funding
requests appear as codes. The source is public, so a code is not a secret here: it keeps names out of sight, and this
file can lead a reviewer back to the official number. With internal data the key would live in a vault.

    python -m audit.codes S-7KQ2M        # the official number behind a code
"""

import base64
import hashlib
import hmac
import os
import sys

KEY = os.environ.get("CODE_KEY", "every-line-checked").encode()
LETTERS = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ234567", "0123456789ABCDEFGHJKMNPQRSTVWXYZ")  # no I, L, O or U: they look like 1, 0 or V
LENGTH = {"S": 6, "C": 7, "R": 8}


def code(kind, value):
    """kind: S supplier, C customer, R request."""
    digest = hmac.new(KEY, f"{kind}:{value}".encode(), hashlib.sha256).digest()
    return f"{kind}-{base64.b32encode(digest).decode().translate(LETTERS)[: LENGTH[kind]]}"


def register(con):
    """One table with a running number and a code for each supplier, customer and request."""
    import pandas as pd

    con.execute("create or replace table codes (kind varchar, official varchar, number int, code varchar)")
    for kind, column in (("S", "supplier"), ("C", "customer"), ("R", "request")):
        # Numbered by first appearance, so that a number never changes when new lines arrive.
        # Suppliers and customers that stand only in the agreements come last.
        rows = con.sql(
            f"select {column} as official, row_number() over (order by min(line), {column})::int as number from (select {column}, line from lines union all select {column}, 2000000000 from agreements) where {column} is not null group by 1"
        ).df()
        rows["kind"], rows["code"] = kind, [code(kind, v) for v in rows.official]
        if rows.code.duplicated().any():
            raise SystemExit(f"two {column}s share a code; make the codes longer")
        con.register("rows", pd.DataFrame(rows[["kind", "official", "number", "code"]]))
        con.execute("insert into codes select * from rows")
        con.unregister("rows")


if __name__ == "__main__":
    from .invoices import connect

    for c in sys.argv[1:]:
        print(c, connect(read_only=True).execute("select official from codes where code = ?", [c]).fetchall())
