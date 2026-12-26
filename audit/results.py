"""Every number that appears on the site, in the reports and in the dashboards comes from data/results.json.

python -m audit.results
"""

import json

from . import codes, score
from .invoices import MONTHLY, TRIED, head, one
from .paths import DATA, SQL
from .purchases import TESTS


def tidy(v):
    """Adding up in another order changes the ninth digit behind the point. Six digits are kept, so every run writes the same file."""
    if isinstance(v, dict):
        return {k: tidy(x) for k, x in v.items()}
    if isinstance(v, list | tuple):
        return [tidy(x) for x in v]
    return round(float(v), 6) if type(v).__name__ in ("float", "float32", "float64", "Decimal") else v


def rows(con, query):
    return [{k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in r.items()} for r in con.sql(query).df().astype(object).where(lambda d: d.notna(), None).to_dict("records")]


def invoices(con):
    n, asked, paid, inv, req, sup, cus, sta, first, last = one(
        con,
        "select count(*), sum(asked)::double, sum(paid)::double, count(distinct invoice), count(distinct request), count(distinct supplier), count(distinct customer), count(distinct state), min(received)::varchar, max(received)::varchar from lines",
    )
    cut, refused, cut_money = one(con, "select count(*), count(*) filter (paid = 0), sum(asked - paid)::double from lines where asked > 0 and paid < asked")
    by = {k: {"n": c, "money": m, "requests": r} for k, c, m, r in con.execute("select status, count(*), sum(paid)::double, count(distinct request) from t_paid_twice group by 1").fetchall()}
    why = rows(con, "select because, status, count(*) as n, sum(paid)::double as money, count(distinct request) as requests from t_paid_twice where status <> 'stopped' group by all order by 4 desc")
    ranked = "with q as (select request, sum(paid)::double as m from t_paid_twice where status = 'open' group by 1), r as (select *, row_number() over (order by m desc, request) as k, sum(m) over () as all_of_it from q)"
    top50 = one(con, ranked + "select sum(m), sum(m) / any_value(all_of_it) from r where k <= 50")
    big = one(
        con,
        """
        with q as (select supplier, customer, sum(paid)::double as m, count(distinct request) as requests, count(*) as n, count(distinct year) as years from t_paid_twice where status = 'open' group by 1, 2 order by m desc limit 1)
        select m, requests, n, years, m / (select sum(paid)::double from t_paid_twice where status = 'open') from q""",
    )
    late = one(
        con,
        "select received::varchar, count(*), sum(paid)::double, any_value(received - last_day), count(*)::double / (select count(*) from t_too_late where status = 'open') from t_too_late where status = 'open' group by received, supplier order by 2 desc limit 1",
    )
    gone = one(con, "select count(*), sum(at_stake)::double from t_above_agreement where agreed < 1")
    cluster = one(
        con,
        "select count(*), sum(at_stake)::double, sum(at_stake)::double / (select sum(at_stake)::double from t_above_agreement where agreed < 1) from t_above_agreement where agreed < 1 group by customer, supplier order by 2 desc limit 1",
    )
    return {
        "lines": n, "asked": asked, "paid": paid, "invoices": inv, "requests": req, "suppliers": sup, "customers": cus, "states": sta, "first": first, "last": last,
        "reviewer": {"cut": cut, "refused": refused, "money": cut_money, "share": cut / n},
        "paid_twice": {"found": sum(v["n"] for v in by.values()), "by_status": by, "why": why, "paid_again": {"n": sum(v["n"] for k, v in by.items() if k != "stopped"), "money": sum(v["money"] for v in by.values())},
                       "top50": {"money": top50[0], "share": top50[1]}, "biggest_pair": dict(zip(("money", "requests", "lines", "years", "share"), big, strict=True))},
        "too_late_cluster": dict(zip(("day", "lines", "money", "days_late", "share"), late, strict=True)),
        "nothing_approved": {"requests": gone[0], "money": gone[1], "biggest_pair": dict(zip(("requests", "money", "share"), cluster, strict=True))},
        "no_discount": one(con, "select count(*) from lines where sender = 'S' and discount is null")[0],
        "dates": rows(con, "select min(billed)::varchar as earliest, max(billed)::varchar as latest, count(*) filter (year(billed) < 1998 or year(billed) > 2030)::int as impossible from lines")[0],
    }  # fmt: skip


def purchases(con):
    n, steps, value, sup, doc, acc = one(con, "select count(*), sum(steps), sum(value), count(distinct supplier), count(distinct document), (select count(distinct account) from steps where is_user) from purchases")
    out = {"lines": n, "steps": int(steps), "value": value, "suppliers": sup, "documents": doc, "accounts": acc, "tests": []}
    for name in TESTS:
        h = head(SQL / "purchases" / f"{name}.sql")
        by = {k: {"n": c, "value": v} for k, c, v in con.execute(f"select status, count(*), sum(value) from p_{name} group by 1").fetchall()}
        out["tests"].append(
            {
                "id": name,
                "name": h["name"],
                "found": sum(b["n"] for b in by.values()),
                "value": sum(b["value"] for b in by.values()),
                "by_status": by,
                "why": rows(con, f"select because, status, count(*) as n, sum(value) as value from p_{name} group by all order by 3 desc"),
            }
        )
    who = one(
        con,
        "select ordered_by, count(*), sum(value), sum(value) / (select sum(value) from p_one_account_orders_and_receives where status = 'open') from p_one_account_orders_and_receives where status = 'open' group by 1 order by 3 desc limit 1",
    )
    out["one_account"] = dict(zip(("account", "lines", "value", "share"), who, strict=True))
    out["one_account"]["night"] = one(con, f"select count(*) filter (hour(moment) >= 22 or hour(moment) < 6 or dayofweek(moment) in (0, 6))::double / count(*) from steps where account = '{who[0]}'")[0]
    rel = one(con, "select person, count(*), sum(value) from p_records_and_releases group by 1 order by 2 desc limit 1")
    wait = one(
        con,
        f"""select median(date_diff('minute', r.moment, b.moment)) from (select id, moment from steps where step = 'Record Invoice Receipt' and account = '{rel[0]}') r
        join (select id, moment from steps where step = 'Remove Payment Block' and account = '{rel[0]}') b using (id) where b.moment >= r.moment""",
    )[0]
    blocks = one(con, f"select count(*) filter (account = '{rel[0]}'), count(*), count(distinct account) from steps where step = 'Remove Payment Block' and is_user")
    out["one_person"] = {"account": rel[0], "lines": rel[1], "value": rel[2], "minutes": wait, "blocks": blocks[0], "all_blocks": blocks[1], "people": blocks[2]}
    out["impossible_dates"] = dict(zip(("lines", "oldest", "newest"), one(con, "select count(*), min(year(billed)), max(year(billed)) from p_impossible_date"), strict=True))
    any_test = " union ".join(f"select id from p_{t} where status = 'open'" for t in TESTS)
    out["any_question"] = dict(zip(("lines", "value"), one(con, f"select count(*), sum(value) from purchases where id in ({any_test})"), strict=True))
    out["late_orders"] = rows(
        con,
        "select case when days <= 7 then '2 to 7 days' when days <= 30 then '8 to 30 days' when days <= 90 then '31 to 90 days' else 'more than 90 days' end as late, count(*) as n, sum(value) as value, min(days) as k from p_order_after_invoice group by 1 order by 4",
    )
    return out


def main():
    from .invoices import connect

    con = connect()
    codes.register(con)
    tests = score.tests(con)
    for t in tests:
        t |= {k: v for k, v in head(SQL / "invoices" / f"{t['id']}.sql").items() if k not in t}
    out = {
        "as_of": one(con, "select max(received)::varchar from lines")[0],
        "invoices": invoices(con), "tests": tests, "explanations": score.explanations(con), "trend": score.control_trend(con), "systems": score.reconcile(con), "exposure": score.exposure(con), "purchases": purchases(con),
        "monthly": MONTHLY, "tried": TRIED,
    }  # fmt: skip
    DATA.mkdir(exist_ok=True)
    (DATA / "results.json").write_text(json.dumps(tidy(out), indent=1, default=int))
    return out


if __name__ == "__main__":
    r = main()
    print(json.dumps({"invoices": r["invoices"], "purchases": {k: v for k, v in r["purchases"].items() if k != "tests"}, "exposure": r["exposure"]}, indent=1, default=float)[:6000])
