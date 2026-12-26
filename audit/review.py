"""The short list: the 50 funding requests that hold most of the open money, each with the records a reviewer needs.

Also the five real cases of the exercise on the front page, and the summary per state for the dashboards.
"""

import json

from .invoices import one
from .paths import DATA
from .results import rows, tidy
from .score import PATTERNS

SUPPLIER = "(select code from codes where kind = 'S' and official = {0}) as supplier"
REQUEST = "(select code from codes where kind = 'R' and official = {0}) as request"
CUSTOMER = "(select code from codes where kind = 'C' and official = {0}) as customer"


def money(v):
    return f"US${v:,.2f}"


def sentence(r):
    """What the records say, written by a fixed rule and not by a model. It cannot invent a number."""
    n = r["open_lines"]
    first = f"{n} paid invoice line{'s have' if n > 1 else ' has'} the same request, supplier, date and amount as a line that was paid before. {money(r['open_money'])} was paid on {'them' if n > 1 else 'it'}."
    if r["per_month"]:
        worst = max((m for m in r["months"] if m["again"]), key=lambda m: m["paid"])
        return first + f" The agreement pays {money(r['per_month'])} a month. For {worst['name']} the total paid is {money(worst['paid'])}."
    return first + f" The agreement covers {money(r['agreed'])} in total, and {money(r['paid'])} was paid."


def short_list(con, n=50):
    top = rows(
        con,
        f"""
        select request as official, any_value(supplier) as s, any_value(customer) as c, any_value(state) as state, any_value(year) as year, any_value(sender) as sender, any_value(coalesce(rhythm, 'not given')) as rhythm,
            count(*) as open_lines, sum(paid)::double as open_money, any_value(per_month)::double as per_month, any_value(months) as agreed_months, any_value(one_time)::double as one_time, any_value(agreed)::double as agreed,
            any_value(paid_for_request)::double as paid, min(received)::varchar as first_received, max(received)::varchar as last_received, count(distinct invoice) as invoices, count(distinct supplier) as suppliers
        from t_paid_twice where status = 'open' group by request order by open_money desc, official limit {n}""",
    )
    for i, r in enumerate(top, 1):
        q = r.pop("official")
        r["rank"] = i
        r["request"], r["supplier"], r["customer"] = one(
            con,
            f"select (select code from codes where kind = 'R' and official = '{q}'), (select code from codes where kind = 'S' and official = '{r.pop('s')}'), (select code from codes where kind = 'C' and official = '{r.pop('c')}')",
        )
        r["service"] = one(con, f"select any_value(service) from agreements where request = '{q}'")[0]
        r["above_month"], r["above_year"], r["months_paid"], r["empty_months"], r["pattern"] = one(
            con, f"select above_month::double, above_year::double, months_paid, empty_months, pattern from open_requests where request = '{q}'"
        )
        r["ask"] = PATTERNS[r["pattern"]]
        r["months"] = rows(
            con,
            f"""
            select strftime(date_trunc('month', coalesce(l.billed, l.delivered)), '%B %Y') as name, date_trunc('month', coalesce(l.billed, l.delivered))::date::varchar as month,
                sum(l.paid)::double as paid, coalesce(sum(t.paid) filter (t.status = 'open'), 0)::double as again, count(*) filter (l.paid > 0) as lines
            from lines l left join t_paid_twice t using (line) where l.request = '{q}' and coalesce(l.billed, l.delivered) is not null group by 1, 2 having sum(l.paid) <> 0 or count(t.line) > 0 order by 2""",
        )
        r["stopped"] = one(con, f"select count(*) from t_paid_twice where request = '{q}' and status = 'stopped'")[0]
        r["waited"] = one(con, f"select max(date_diff('day', e.received, t.received)) from t_paid_twice t join lines e on e.line = t.earlier_line where t.request = '{q}' and t.status = 'open'")[0]
        r["facts"] = sentence(r)
    return top


def exercise(con):
    """Five real situations. The visitor sees two or more payments and decides before the records are shown."""
    pick = {
        "same month": "select line from t_paid_twice where status = 'open' and rhythm = 'monthly' and paid_at_the_end = 2 and asked = per_month and asked between 15000 and 30000 and invoice <> earlier_invoice and received >= date '2026-07-01' order by asked desc, line limit 1",
        "two services": "select line from t_paid_twice where because = 'Within the agreed cost of that period' and rhythm = 'monthly' and paid_at_the_end = 2 and paid_for_period = per_month and asked between 3000 and 9000 and received >= date '2024-07-01' order by asked desc, line limit 1",
        "came back": "select line from t_paid_twice where status = 'returned' and paid_at_the_end = 2 and came_back = asked and asked > 20000 and paid = asked order by received desc, line limit 1",
        "one invoice": "select max(line) from t_paid_twice where because = 'Several equal lines on one invoice' and rhythm = 'monthly' and paid_for_period <= per_month and received >= date '2022-01-01' group by invoice, billed, asked having count(*) >= 4 order by any_value(asked) desc limit 1",
        "network": "select max(line) from t_paid_twice where status = 'open' group by request order by sum(paid) desc limit 1",
    }
    out = []
    for name, query in pick.items():
        line = one(con, query)[0]
        r = rows(
            con,
            f"""
            select t.line, t.earlier_line, t.sender, t.state, t.year, t.rhythm, t.asked::double as asked, t.paid::double as paid, coalesce(t.billed, t.delivered)::varchar as day, t.received::varchar as received, e.received::varchar as earlier_received,
                t.per_month::double as per_month, t.months, t.agreed::double as agreed, t.paid_for_period::double as paid_for_period, t.paid_for_request::double as paid_for_request, t.came_back::double as came_back, t.paid_at_the_end as times, t.status, t.because,
                t.request as q, t.invoice = t.earlier_invoice as one_invoice from t_paid_twice t join lines e on e.line = t.earlier_line where t.line = {line}""",
        )[0]
        q = r.pop("q")
        r["name"], r["request"] = name, one(con, f"select code from codes where kind = 'R' and official = '{q}'")[0]
        r["months"] = rows(
            con,
            f"""
            select strftime(date_trunc('month', coalesce(l.billed, l.delivered)), '%b %Y') as name, sum(l.paid)::double as paid, coalesce(sum(t.paid) filter (t.status = 'open'), 0)::double as again
            from lines l left join t_paid_twice t using (line) where l.request = '{q}' and coalesce(l.billed, l.delivered) is not null group by 1, date_trunc('month', coalesce(l.billed, l.delivered)) having sum(l.paid) <> 0 order by date_trunc('month', coalesce(l.billed, l.delivered))""",
        )
        out.append(r)
    return out


def main():
    from .invoices import connect

    con = connect(read_only=True)
    out = {"list": short_list(con), "exercise": exercise(con)}
    (DATA / "review.json").write_text(json.dumps(tidy(out), indent=1, default=int))
    return out


if __name__ == "__main__":
    r = main()
    for x in r["list"][:6]:
        print(x["rank"], x["request"], x["supplier"], x["state"], x["year"], round(x["open_money"]), x["waited"], x["facts"])
    for x in r["exercise"]:
        print({k: v for k, v in x.items() if k != "months"}, len(x["months"]))
