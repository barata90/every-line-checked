"""The small files that the pages read. Everything comes from the warehouse or from data/, nothing is typed in by hand.

    python -m pages.data
"""

import json

from audit.invoices import MONTHLY, TRIED, connect, head, one
from audit.paths import DATA, EVIDENCE, SITE, SQL
from audit.purchases import TESTS
from audit.results import rows

OUT = SITE / "data"
# One bit for each reason why a repeated payment can be fine. A line can have several of them.
RULES = [
    ("back", "The money already came back", "paid_at_the_end <= 1 or running <= came_back + 0.01"),
    ("invoice", "Several equal lines stand on one invoice", "invoice = earlier_invoice"),
    ("period", "The total for the month stays within the agreement", "per_month > 0 and with_it <= per_month * months_per_bill * 1.02"),
    ("months", "Each line pays for several months of the agreed year", "per_month > 0 and asked > per_month * coalesce(months_per_bill, 1) * 1.02 and request_with_it <= (per_month * months + one_time) * 1.001"),
    ("once", "The total stays within the agreed one-time cost", "per_month = 0 and one_time > 0 and request_with_it <= one_time * 1.001"),
]
TESTED = {"invoice": "Several equal lines on one invoice", "period": "Within the agreed cost of that period", "months": "Each line covers several months of the agreed year", "once": "Within the agreed one-time cost"}


def save(name, content):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(content, ensure_ascii=False, separators=(",", ":"), default=float))


def masks(con):
    bits = " + ".join(f"case when {rule} then {1 << i} else 0 end" for i, (_, _, rule) in enumerate(RULES))
    return [[m, bool(k), n, round(v, 2)] for m, k, n, v in con.execute(f"select {bits} as m, agreed is null as k, count(*), sum(paid)::double from t_paid_twice where paid > 0 group by 1, 2 order by 1, 2").fetchall()]


def home(con, results, review, plan):
    checked = {e["rule"]: e for e in results["explanations"]}
    rules = [{"id": i, "text": t} | ({"tried_on": checked[TESTED[i]]["tried_on"], "would_clear": checked[TESTED[i]]["share"]} if i in TESTED else {}) for i, t, _ in RULES]
    wait = one(con, "select median(date_diff('day', received, (select max(received) from lines))), min(date_diff('day', received, (select max(received) from lines))), quantile_cont(date_diff('day', received, (select max(received) from lines)), 0.25) from t_paid_twice where status = 'open'")
    inv = results["invoices"]
    save("home", {
        "lines": inv["lines"], "paid": inv["paid"], "open": inv["paid_twice"]["by_status"]["open"], "refused": inv["reviewer"],
        "rules": rules, "masks": masks(con), "trend": results["trend"]["paid_twice"], "sums": results["trend"]["cost_times_discount"],
        "cases": review["exercise"], "largest": review["list"][0]["open_money"], "largest_above": review["list"][0]["above_month"], "top50": inv["paid_twice"]["top50"]["share"], "time_left": plan["time_left"], "exposure": {k: results["exposure"][k] for k in ("levels", "patterns")} | {"back": results["exposure"]["came_back"]}, "waiting": {"median": wait[0], "newest": wait[1], "quarter": wait[2]},
    })  # fmt: skip


def tests(con, results):
    numbers, out = {t["id"]: t for t in results["tests"]}, []
    for name in MONTHLY + TRIED:
        path = SQL / "invoices" / f"{name}.sql"
        amounts = [] if name in TRIED else [round(v * 100) for (v,) in con.execute(f"select at_stake from t_{name} where status = 'open' order by 1 desc").fetchall()]
        years = {str(y): dict(zip(("found", "stopped", "explained", "returned", "unknown", "open", "money"), r, strict=True)) for y, *r in con.execute(f"""
            select year, count(*), count(*) filter (status = 'stopped'), count(*) filter (status = 'explained'), count(*) filter (status = 'returned'), count(*) filter (status = 'cannot be checked'), count(*) filter (status = 'open'),
                coalesce(sum(at_stake) filter (status = 'open'), 0)::double from t_{name} where year >= 2017 group by 1 order by 1""").fetchall()}  # fmt: skip
        out.append(head(path) | {"area": "Invoices", "numbers": numbers[name], "approved": name in MONTHLY, "sql": path.read_text(), "amounts": amounts, "years": years})
    buy = {t["id"]: t for t in results["purchases"]["tests"]}
    for name in TESTS:
        path = SQL / "purchases" / f"{name}.sql"
        amounts = [round(v * 100) for (v,) in con.execute(f"select value from p_{name} where status = 'open' order by 1 desc").fetchall()]
        out.append(head(path) | {"area": "Purchases", "numbers": buy[name], "approved": True, "sql": path.read_text(), "amounts": amounts})
    save("tests", out)
    save("setup", {n: (SQL / f"{n}.sql").read_text() for n in ("12_totals",)})


def codes(con):
    """The evidence files carry running numbers. This list turns the numbers of the open lines into the codes that the pages show."""
    out = {}
    for kind, column in (("S", "supplier"), ("R", "request")):
        used = " union ".join(f"select {column} as official from t_{t} where status = 'open'" for t in MONTHLY)
        out[kind] = dict(con.execute(f"select number, code from codes join ({used}) using (official) where kind = '{kind}' order by 1").fetchall())
    save("codes", out)


def review_desk(review):
    drafts = {}
    f = DATA / "ai" / "draft.json"
    if f.exists():
        drafts = {c["id"]: c for c in json.loads(f.read_text())["cases"] if c["kind"] == "paid_twice"}
    out = []
    for r in review["list"]:
        d = drafts.get(r["request"])
        out.append(r | {"months": [[m["month"][:7], round(m["paid"], 2), round(m["again"], 2)] for m in r["months"]], "draft": d and {"text": d["draft"], "passed": d["passed"], "failed": d["failed"]}})
    save("review", out)


def main():
    con = connect(read_only=True)
    results, review, plan = (json.loads((DATA / f"{n}.json").read_text()) for n in ("results", "review", "actions"))
    home(con, results, review, plan)
    tests(con, results)
    codes(con)
    review_desk(review)
    save("evidence", json.loads((EVIDENCE / "files.json").read_text()))
    for f in sorted(OUT.glob("*.json")):
        print(f.name, f.stat().st_size)


if __name__ == "__main__":
    main()
