"""The monthly run: the newest file, the approved tests, and a comparison with the last result that a person accepted.

    python -m audit.fetch invoices agreements     # stops if a single line or cent is missing
    python -m audit.invoices                      # runs the tests on every line
    python -m audit.monthly                       # compares, and writes report.md, new-questions.csv and monthly.json
    python -m audit.monthly --accept              # only a person does this: today's result becomes the one to compare with

It sends nothing and changes nothing on the site. It says why a person has to look, or that nobody has to.
"""

import argparse
import csv
import json
import os
from collections import Counter
from datetime import date
from pathlib import Path
from statistics import median

from .codes import code
from .invoices import MONTHLY, connect, head
from .paths import CACHE, DATA, SQL

ACCEPTED = DATA / "accepted.json"
# Written down before the first run. A change needs a reason and a commit.
LIMITS = {"share_stopped": 0.85, "enough_to_judge": 20, "wrong_sum": 100, "late_lines": 10, "missing_points": 0.02, "volume": (0.5, 2.0)}
NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def usd(v):
    return f"US${v / 1e6:,.1f} million" if v >= 1e6 else f"US${v:,.0f}"


def many(n, word):
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def named(month):
    return f"{NAMES[int(month[5:7]) - 1]} {month[:4]}"


def questions(con):
    """The open questions of each approved test, by a key that stays the same when the publisher adds or moves lines."""
    out = {}
    for test in MONTHLY:
        if test == "above_agreement":
            rows = [(f"{code('R', r)}", float(m)) for r, m in con.execute("select request, at_stake from t_above_agreement where status = 'open'").fetchall()]
        else:
            rows = [
                (f"{code('R', r)} {m} {a}", float(p))
                for r, m, a, p in con.execute(f"select request, coalesce(strftime(coalesce(billed, delivered), '%Y-%m'), 'no month'), asked, at_stake from t_{test} where status = 'open'").fetchall()
            ]
        items = {}
        for key, money in rows:
            k = items.setdefault(key, [0, 0.0])
            k[0], k[1] = k[0] + 1, round(k[1] + money, 2)
        out[test] = items
    return out


def compare(now, before):
    """New ones and vanished ones, for each test. A key can stand for several equal lines, so they are counted."""
    out = {}
    for test in MONTHLY:
        a, b = Counter({k: v[0] for k, v in now[test].items()}), Counter({k: v[0] for k, v in before[test].items()})
        worth = lambda side, diff: sum(side[k][1] / side[k][0] * n for k, n in diff.items())
        new, gone = a - b, b - a
        out[test] = {"open": sum(a.values()), "new": sum(new.values()), "new_money": worth(now[test], new), "gone": sum(gone.values()), "gone_money": worth(before[test], gone), "keys": sorted(new.items())}
    return out


def months(con, count=12):
    """The last full months, each with the numbers that a person would have seen. The records are those of today."""
    q = lambda s: {m: r for m, *r in con.execute(s).fetchall()}
    by = "strftime(received, '%Y-%m')"
    last = con.execute("select max(received) from lines").fetchall()[0][0]
    lines = q(f"select {by}, count(*), count(*) filter ((sender = 'S' and discount is null) or coalesce(billed, delivered) is null or request is null or cost is null) from lines group by 1")
    twice = q(
        f"select {by}, count(*) filter (explained_by is null and agreed is not null), count(*) filter (explained_by is null and agreed is not null and status = 'stopped'), count(*) filter (status = 'open'), coalesce(sum(at_stake) filter (status = 'open'), 0)::double from t_paid_twice group by 1"
    )
    sums = q(f"select {by}, count(*) filter (status = 'open'), coalesce(sum(at_stake) filter (status = 'open'), 0)::double from t_cost_times_discount group by 1")
    late = q(f"select {by}, count(*) filter (status = 'open') from t_too_late group by 1")
    names = sorted(m for m in lines if m and m < f"{last:%Y-%m}")
    out = []
    for i in range(len(names) - count, len(names)):
        m, year = names[i], names[i - 12 : i]
        n, missing = lines[m]
        usual, usual_missing = median(lines[x][0] for x in year), sum(lines[x][1] for x in year) / sum(lines[x][0] for x in year)
        repeats, stopped, new, money = twice.get(m, (0, 0, 0, 0.0))
        wrong, wrong_money = sums.get(m, (0, 0.0))
        row = {
            "month": m,
            "lines": n,
            "usual": usual,
            "repeats": repeats,
            "stopped": stopped,
            "share": stopped / repeats if repeats else None,
            "new": new,
            "money": money,
            "wrong": wrong,
            "wrong_money": wrong_money,
            "late": late.get(m, (0,))[0],
            "missing": missing / n,
            "usual_missing": usual_missing,
        }
        out.append(row | {"calls": reasons(row)})
    return out


def reasons(r):
    """Why a person has to look at a month. An empty list means that nobody has to."""
    out = []
    if r["new"]:
        out.append(f"{many(r['new'], 'repeated line')} without an explanation, {usd(r['money'])}")
    if r["repeats"] >= LIMITS["enough_to_judge"] and r["share"] < LIMITS["share_stopped"]:
        out.append(f"the reviewer stopped {r['share']:.0%} of the unexplained repeats, less than {LIMITS['share_stopped']:.0%}")
    if r["wrong_money"] > LIMITS["wrong_sum"]:
        out.append(f"{usd(r['wrong_money'])} was paid above cost times discount")
    if r["late"] > LIMITS["late_lines"]:
        out.append(f"{many(r['late'], 'line')} were paid after the last day for invoices")
    if r["missing"] - r["usual_missing"] > LIMITS["missing_points"]:
        out.append(f"{r['missing']:.1%} of the lines lack a field that a test needs, up from {r['usual_missing']:.1%}")
    low, high = LIMITS["volume"]
    if not low <= r["lines"] / r["usual"] <= high:
        out.append(f"{r['lines']:,} lines arrived, and the usual number is {r['usual']:,.0f}")
    return out


def words(out):
    """The report for a person. The first sentence is the answer."""
    last, d, year = out["months"][-1], out["compared"], out["months"]
    new = d["paid_twice"]["new"]
    titles = {t: head(SQL / "invoices" / f"{t}.sql")["name"] for t in MONTHLY}
    first = f"**{many(new, 'new question')} since the last accepted result, {usd(d['paid_twice']['new_money'])}.**" if new else "**No new question since the last accepted result.**"
    text = [f"# Monthly run: the file up to {out['as_of']}", "", first, "", f"Compared with the result of {out['accepted']}. The file is complete: count and sum equal the numbers of the publisher.", ""]
    text += [f"## {named(last['month'])}, the last full month", ""]
    text += ["A person has to look, because:", "", *[f"- {c}" for c in last["calls"]], ""] if last["calls"] else ["Nobody has to look.", ""]
    text += ["## Each test against the last accepted result", "", "| Test | Open now | New | Amount | No longer open |", "|---|--:|--:|--:|--:|"]
    text += [f"| {titles[t]} | {v['open']:,} | {v['new']:,} | {usd(v['new_money'])} | {v['gone']:,} |" for t, v in d.items()]
    if keys := d["paid_twice"]["keys"]:
        text += [
            "",
            "## The new questions",
            "",
            "| Request, month and amount | Lines |",
            "|---|--:|",
            *[f"| {k} | {n} |" for k, n in keys[:25]],
            *([f"| and {len(keys) - 25} more in new-questions.csv | |"] if len(keys) > 25 else []),
        ]
    text += ["", "## The last twelve full months", "", "| Month | Lines | Unexplained repeats | Stopped | New questions | Amount | Reasons to call |", "|---|--:|--:|--:|--:|--:|--:|"]
    text += [f"| {named(r['month'])} | {r['lines']:,} | {r['repeats']:,} | {r['share']:.0%} | {r['new']:,} | {usd(r['money'])} | {len(r['calls'])} |" for r in year]
    text += [
        "",
        f"On average {sum(r['new'] for r in year) / len(year):.0f} new lines a month. These numbers use the records of today. In the month itself some of the money had not come back yet, so the list would have been a little longer.",
        "",
        "## What this run did not do",
        "",
        "It sent nothing, it changed nothing on the site, and it did not accept its own result. A person reads it, writes down the decision and then accepts it.",
        "",
    ]
    return "\n".join(text)


def main():
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--accept", action="store_true", help="a person has read the result: compare with it from now on")
    a.add_argument("--out", type=Path, help="a folder for the report. Without it the numbers also go to data/monthly.json, for the evidence page")
    a = a.parse_args()
    con = connect(read_only=True)
    as_of = str(con.execute("select max(received) from lines").fetchall()[0][0])
    now = questions(con)
    if a.accept:
        ACCEPTED.write_text(json.dumps({"as_of": as_of, "accepted": str(date.today()), "tests": now}, separators=(",", ":")))
        return print(f"The result of {as_of} is accepted:", {t: sum(v[0] for v in q.values()) for t, q in now.items()})
    before = json.loads(ACCEPTED.read_text())
    out = {"as_of": as_of, "accepted": before["as_of"], "limits": LIMITS, "compared": compare(now, before["tests"]), "months": months(con)}
    folder = a.out or CACHE / "monthly"
    folder.mkdir(parents=True, exist_ok=True)
    for to in [folder / "monthly.json"] + ([] if a.out else [DATA / "monthly.json"]):
        to.write_text(json.dumps(out, indent=1))
    report = words(out)
    (folder / "report.md").write_text(report)
    with open(folder / "new-questions.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["test", "request, month and amount", "lines"])
        w.writerows([t, k, n] for t, v in out["compared"].items() for k, n in v["keys"])
    calls = len(out["months"][-1]["calls"]) + (1 if out["compared"]["paid_twice"]["new"] else 0)
    if to := os.environ.get("GITHUB_OUTPUT"):
        Path(to).open("a").write(f"calls={calls}\n")
    print(report)


if __name__ == "__main__":
    main()
