"""How good are the tests? The official reviewer decided on every line, so the answer is on file.

For each test: how many of its lines did the reviewer refuse or reduce, and how many of the reviewer's refusals for
the same reason did it find? The same labels also judge the explanations that clear a line.
"""

from .invoices import MONTHLY, TRIED, head, one
from .paths import SQL

LIMIT = 0.25  # an explanation may clear at most this share of the known duplicates


def tests(con):
    out = []
    for name in MONTHLY + TRIED:
        h = head(SQL / "invoices" / f"{name}.sql")
        by_line = name != "above_agreement"
        n, stopped, explained, unknown, still_open, stake, stake_open = one(
            con,
            f"""
            select count(*), count(*) filter (status = 'stopped'), count(*) filter (status in ('explained', 'returned')), count(*) filter (status = 'cannot be checked'), count(*) filter (status = 'open'),
                   coalesce(sum(at_stake), 0)::double, coalesce(sum(at_stake) filter (status = 'open'), 0)::double from t_{name}""",
        )
        r = {"id": name, "name": h["name"], "found": n, "stopped": stopped, "explained": explained, "unknown": unknown, "open": still_open, "paid": stake, "open_amount": stake_open, "monthly": name in MONTHLY}
        r["open_requests"] = one(con, f"select count(distinct request) from t_{name} where status = 'open'")[0]
        if by_line:
            codes = ", ".join(f"'{c}'" for c in h["codes"])
            official, both = one(
                con,
                f"""
                select count(*), count(*) filter (line in (select line from t_{name})) from lines where len(list_intersect(reasons, [{codes}])) > 0 and asked > 0""",
            )
            r |= {"official": official, "official_found": both, "recall": both / official if official else None, "refused_or_cut": one(con, f"select count(*) from t_{name} where paid < asked")[0]}
            r["agreement"] = r["refused_or_cut"] / n if n else None
        out.append(r)
    return out


def explanations(con):
    """An explanation is only good if it would rarely clear a line that the reviewer refused as a duplicate.

    The limit: an explanation that would clear more than a quarter of the known duplicates is not used."""
    rules = {
        "Several equal lines on one invoice": ("true", "invoice = earlier_invoice"),
        "Within the agreed cost of that period": ("per_month > 0 and months_per_bill is not null", "with_it <= per_month * months_per_bill * 1.02"),
        "Each line covers several months of the agreed year": ("per_month > 0 and asked > per_month * coalesce(months_per_bill, 1) * 1.02", "request_with_it <= (per_month * months + one_time) * 1.001"),
        "Within the agreed one-time cost": ("per_month = 0 and one_time > 0", "request_with_it <= one_time * 1.001"),
        "No more payments than months": ("per_month > 0 and months_per_bill = 1", "equal_paid + 1 <= months"),
    }
    con.execute("""create or replace temp table refused_twice as
        select t.*, e.equal_paid from t_paid_twice t left join (select request, supplier, abs(asked) as amount, sum(sign(paid)) as equal_paid from lines group by all) e using (request, supplier, amount)
        where list_contains(reasons, '234') and paid = 0""")
    out = []
    for name, (applies, clears) in rules.items():
        n, cleared = one(con, f"select count(*) filter ({applies}), count(*) filter ({applies} and {clears}) from refused_twice")
        out.append({"rule": name, "tried_on": n, "would_clear": cleared, "share": cleared / n, "used": cleared / n <= LIMIT})
    return out


def control_trend(con):
    """Is the control getting better or worse? For each year: how many of the repeats were stopped, and how many wrong sums got through."""
    repeats = con.sql("""
        select year(received) y, count(*) n, count(*) filter (status = 'stopped') stopped, count(*) filter (status = 'open') open, coalesce(sum(at_stake) filter (status = 'open'), 0)::double open_amount, sum(paid)::double paid,
               count(*) filter (explained_by is null and agreed is not null) unexplained, count(*) filter (explained_by is null and agreed is not null and status = 'stopped') unexplained_stopped
        from t_paid_twice where year(received) >= 2017 group by 1 order by 1""").df()
    sums = con.sql(
        "select year(received) y, count(*) n, count(*) filter (status = 'stopped') stopped, coalesce(sum(at_stake), 0)::double paid from t_cost_times_discount where year(received) >= 2017 group by 1 order by 1"
    ).df()
    return {"paid_twice": repeats.to_dict("records"), "cost_times_discount": sums.to_dict("records")}


def reconcile(con):
    """Two systems hold the same money: the invoice lines and the funding requests."""
    rows = (
        con.sql("""
        select case when abs(t.paid - a.paid) < 0.01 then 'equal' else 'different' end as state, count(*) n, sum(t.paid)::double invoices, sum(a.paid)::double requests, sum(abs(t.paid - a.paid))::double apart
        from request_totals t join agreements a using (request) group by 1""")
        .df()
        .set_index("state")
        .to_dict("index")
    )
    higher = one(con, "select count(*) from request_totals t join agreements a using (request) where t.paid - a.paid >= 0.01")[0]
    outside = one(con, "select count(*), sum(paid)::double from request_totals t anti join agreements a using (request)")
    return {"equal": rows["equal"], "different": rows["different"], "invoices_higher": higher, "without_agreement": {"n": outside[0], "paid": outside[1]}}


LEVELS = [
    ("repeated", "Every repeated line is a mistake", "The highest answer. It counts each repeated line in full."),
    ("above_month", "Only the part above the agreed cost of that month", "If a bill is not for a month, the whole line counts."),
    ("above_year", "Only the part above the agreed cost of the whole year", "The lowest answer. A month that was billed twice stays hidden if another month was never billed."),
]
PATTERNS = {
    "More was paid than agreed for the whole year": "Ask for the money above the agreement. This is the clearest case.",
    "Another month was never paid": "Ask which month the second line is for. It may carry a wrong date.",
    "The month is above the agreement, the year is not": "Ask for both bills, and for the list of places behind the equal lines.",
    "The bill is not for a month": "Ask for both invoices and for the proof of delivery.",
}


def exposure(con):
    """What could the open questions be worth? The same lines, counted under three written assumptions."""
    seen = one(con, "select sum(paid) filter (status = 'returned')::double, sum(paid) filter (status in ('returned', 'open'))::double from t_paid_twice")
    total = dict(zip([k for k, _, _ in LEVELS], one(con, f"select {', '.join(f'sum({k})::double' for k, _, _ in LEVELS)} from open_requests"), strict=True))
    top = dict(
        zip(
            [k for k, _, _ in LEVELS],
            one(
                con,
                f"select {', '.join(f'sum({k})::double' for k, _, _ in LEVELS)} from open_requests where (supplier, customer) in (select supplier, customer from open_requests group by 1, 2 order by sum(repeated) desc limit 1)",
            ),
            strict=True,
        )
    )
    kinds = {p: r for p, *r in con.execute("select pattern, count(*), sum(lines)::int, sum(repeated)::double, sum(above_month)::double, sum(above_year)::double from open_requests group by 1").fetchall()}
    return {
        "came_back": seen[0], "unexplained_with_returned": seen[1], "share_that_came_back": seen[0] / seen[1],
        "levels": [{"id": k, "assumption": a, "note": n, "money": total[k], "biggest_pair": top[k]} for k, a, n in LEVELS],
        "patterns": [{"pattern": p, "ask": ask} | dict(zip(("requests", "lines", "repeated", "above_month", "above_year"), kinds[p], strict=True)) for p, ask in PATTERNS.items()],
    }  # fmt: skip
