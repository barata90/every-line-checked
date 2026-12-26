"""Is the file on this computer still complete? Compares it with the publisher's own count and sum, today.

python -m audit.control        # writes data/control.json, stops with an error if anything differs
"""

import csv
import hashlib
import json
import urllib.parse
from datetime import UTC, datetime
from decimal import Decimal

from .fetch import PURCHASES_MD5, SOCRATA, TABLES, get, sha
from .paths import CACHE, DATA


def compare(name):
    t, q = TABLES[name], urllib.parse.quote
    where = f"&$where={q(t['where'])}" if t["where"] else ""
    theirs = json.loads(get(f"{SOCRATA}/{t['id']}.json?$select={q(f'count(*) as n, sum({t["sum"]}) as s')}{where}"))[0]
    rows, total, files = 0, Decimal(0), []
    for f in sorted((CACHE / name).glob("part_*.csv")):
        got = 0
        with open(f, newline="", encoding="utf8") as h:
            for r in csv.DictReader(h):
                got += 1
                total += Decimal(r[t["sum"]] or 0)
        rows += got
        files.append({"file": f.name, "rows": got, "sha256": sha(f)})
    return {
        "table": t["id"],
        "column": t["sum"],
        "publisher": {"rows": int(theirs["n"]), "sum": theirs["s"]},
        "here": {"rows": rows, "sum": str(total)},
        "equal": rows == int(theirs["n"]) and total == Decimal(theirs["s"]),
        "files": files,
    }


def main():
    out = {"checked": datetime.now(UTC).isoformat(timespec="minutes"), **{n: compare(n) for n in TABLES}}
    with open(CACHE / "purchases" / "BPI_Challenge_2019.xes", "rb") as f:
        found = hashlib.file_digest(f, "md5").hexdigest()
    out["purchases"] = {"publisher": {"md5": PURCHASES_MD5}, "here": {"md5": found}, "equal": found == PURCHASES_MD5}
    (DATA / "control.json").write_text(json.dumps(out, indent=1))
    for n in ("invoices", "agreements", "purchases"):
        print(n, out[n]["publisher"], out[n]["here"], "equal" if out[n]["equal"] else "DIFFERENT")
    if not all(out[n]["equal"] for n in ("invoices", "agreements", "purchases")):
        raise SystemExit("The file is not complete. Nothing is tested on it.")


if __name__ == "__main__":
    main()
