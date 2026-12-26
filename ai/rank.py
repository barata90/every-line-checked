"""Pilot 1: which invoice lines should a person check first?

A model learns from the decisions of the official reviewer until June 2024 and is tested on every line of 2025 and 2026.
It sees only what was known on the day a line arrived. In particular it never sees today's agreement, because an
agreement can change after the decision, and it counts earlier refusals only if they had been decided by that day.

    python -m ai.rank          # about ten minutes
"""

import json

import lightgbm as lgb
import numpy as np

from audit.invoices import connect
from audit.paths import CACHE, DATA

TRAIN, TUNE, TEST = ("2017-01-01", "2024-07-01"), ("2024-07-01", "2025-01-01"), ("2025-01-01", "2027-01-01")
CHECK = 0.05  # the share of lines a team can look at
WORDS = {
    "supplier_refused": "Share of the supplier's lines refused in the last year",
    "supplier_lines": "Lines of the supplier in the last year",
    "customer_refused": "Share of the customer's lines refused in the last year",
    "customer_lines": "Lines of the customer in the last year",
    "request_refused": "Earlier refusals on the same request",
    "request_lines": "Earlier lines on the same request",
    "request_paid": "Money already paid on the request",
    "same_before": "Equal lines that arrived before",
    "same_paid": "Equal lines already paid",
    "asked": "Amount asked",
    "cost": "Cost before discount",
    "share": "Amount asked as a share of the cost",
    "days_since_bill": "Days between the bill and the invoice",
    "days_left": "Days left until the last day",
    "bill_month": "Month of the funding year on the bill",
    "invoice_lines": "Lines on the same invoice",
    "invoice_asked": "Total of the invoice",
    "month": "Month of arrival",
    "years_after": "Years since the funding year began",
    "sender": "Who sent it",
    "rhythm": "How often the service is billed",
    "service": "Kind of service",
    "customer_type": "Kind of customer",
    "state": "State",
}
KINDS = ["sender", "rhythm", "service", "customer_type", "state"]


def facts(con):
    """One row per line with what was known when it arrived."""
    for who in ("supplier", "customer"):
        con.execute(f"""create or replace temp table {who}_days as
            select {who} as who, decided as day, sum(count(*)) over (partition by {who} order by decided) as n, sum(count(*) filter (paid < asked)) over (partition by {who} order by decided) as refused
            from lines where asked > 0 and {who} is not null group by {who}, decided""")
    con.execute("""create or replace temp table request_days as
        select request as who, decided as day, sum(count(*) filter (paid < asked)) over (partition by request order by decided) as refused, sum(sum(paid)::double) over (partition by request order by decided) as paid
        from lines where request is not null group by request, decided""")

    def before(table, key, shift, cols, name):
        return f"asof left join (select who, day, {cols} from {table}) {name} on {name}.who = l.{key} and {name}.day < l.received - {shift}"

    return con.sql(f"""
        with l as (
            select line, received, request, supplier, customer, state, sender, coalesce(rhythm, 'not given') as rhythm, coalesce(service, 'not given') as service, coalesce(customer_type, 'not given') as customer_type,
                asked::double as asked, coalesce(cost, 0)::double as cost, paid::double as paid, paid < asked as refused,
                case when cost > 0 then least(asked / cost, 5) end::double as share,
                greatest(-60, least(1500, received - coalesce(billed, delivered)))::double as days_since_bill,
                greatest(-400, least(1500, last_day - received))::double as days_left,
                (month(coalesce(billed, delivered)) + 5) % 12 as bill_month, month(received) as month, year(received) - year as years_after,
                count(*) over (partition by invoice) as invoice_lines, sum(asked) over (partition by invoice)::double as invoice_asked,
                row_number() over (partition by request order by line) - 1 as request_lines,
                row_number() over (partition by request, supplier, billed, delivered, asked order by line) - 1 as same_before
            from lines where asked > 0 and received >= '{TRAIN[0]}'
        )
        select l.*, coalesce(p.paid_before, 0) > 0 as same_paid,
            s1.n - coalesce(s0.n, 0) as supplier_lines, (s1.refused - coalesce(s0.refused, 0)) / nullif(s1.n - coalesce(s0.n, 0), 0) as supplier_refused,
            c1.n - coalesce(c0.n, 0) as customer_lines, (c1.refused - coalesce(c0.refused, 0)) / nullif(c1.n - coalesce(c0.n, 0), 0) as customer_refused,
            coalesce(r.refused, 0) as request_refused, coalesce(r.paid, 0) as request_paid
        from l
        left join (select line, paid_before from t_paid_twice) p using (line)
        {before("supplier_days", "supplier", 0, "n, refused", "s1")}
        {before("supplier_days", "supplier", 365, "n, refused", "s0")}
        {before("customer_days", "customer", 0, "n, refused", "c1")}
        {before("customer_days", "customer", 365, "n, refused", "c0")}
        {before("request_days", "request", 0, "refused, paid", "r")}
        order by line""").df()


def top(score, share=CHECK):
    """The lines that a team with room for this share would check."""
    n = int(np.ceil(len(score) * share))
    keep = np.zeros(len(score), bool)
    keep[np.argsort(-score, kind="stable")[:n]] = True
    return keep


def main():
    con = connect(read_only=False)
    d = facts(con)
    names = list(WORDS)
    for k in KINDS:
        d[k] = d[k].astype("category")
    d["same_paid"] = d["same_paid"].astype(int)
    part = lambda span: d[(d.received >= span[0]) & (d.received < span[1])]  # noqa: E731
    a, b, t = part(TRAIN), part(TUNE), part(TEST).copy()
    print(len(a), len(b), len(t), "refused", a.refused.mean(), b.refused.mean(), t.refused.mean(), flush=True)
    rule = dict(objective="binary", learning_rate=0.06, num_leaves=63, min_data_in_leaf=300, feature_fraction=0.7, bagging_fraction=0.7, bagging_freq=1, lambda_l2=5, seed=1, num_threads=2, verbose=-1, metric="average_precision")
    m = lgb.train(rule, lgb.Dataset(a[names], a.refused), 700, valid_sets=[lgb.Dataset(b[names], b.refused)], callbacks=[lgb.early_stopping(50), lgb.log_evaluation(100)])
    t["score"] = m.predict(t[names])
    t["cut"] = t.asked - t.paid
    ways = {"model": t.score.values, "largest": t.asked.values, "rule": (t.same_before.values > 0) * 1e9 + t.asked.values, "chance": np.random.default_rng(1).random(len(t))}
    # Version 2 was designed after the test results of version 1 were known. It needs months that nobody has seen yet.
    ways["model_times_amount"] = t.score.values * t.asked.values
    t["when"] = t.received.dt.to_period("M").astype(str)
    out = {"lines": {"train": len(a), "tune": len(b), "test": len(t)}, "trees": m.best_iteration, "refused_share": float(t.refused.mean()), "refused_money": float(t.cut.sum()), "check": CHECK, "ways": {}}
    for name, s in ways.items():
        t[name] = False
        months = []
        for when, g in t.groupby("when"):  # a team works month by month, so the lines are ranked within each month
            keep = top(s[t.index.get_indexer(g.index)])
            t.loc[g.index, name] = keep
            months.append({"month": when, "lines": len(g), "money_found": float(g.cut[keep].sum() / g.cut.sum()), "lines_found": float(g.refused[keep].sum() / g.refused.sum())})
        k = t[name]
        out["ways"][name] = {"money_found": float(t.cut[k].sum() / t.cut.sum()), "lines_found": float(t.refused[k].sum() / t.refused.sum()), "hits": float(t.refused[k].mean()), "checked": int(k.sum()), "months": months}
    fine = ~t.refused
    out["fair"] = {}
    for name in ("model", "model_times_amount"):
        k = t[name]
        overall, groups = float(k[fine].mean()), []
        for col in ("customer_type", "sender"):
            for g, idx in t[fine].groupby(col, observed=True).groups.items():
                if len(idx) >= 2000:
                    groups.append({"by": col, "group": str(g), "paid_lines": len(idx), "false_alarms": float(k[idx].mean()), "against_average": float(k[idx].mean() / overall)})
        out["fair"][name] = {"overall": overall, "groups": groups}
    curve = []
    for share in (0.005, 0.01, 0.02, 0.03, 0.05, 0.075, 0.1, 0.15, 0.2, 0.3):
        row = {"share": share}
        for name in ("model", "largest", "model_times_amount"):
            keep = top(ways[name], share)
            row[name] = float(np.nansum(t.cut.values[keep]) / t.cut.sum())  # four lines have no decision yet
            row[name + "_lines"] = float(t.refused.fillna(False).values[keep].sum() / t.refused.sum())
        curve.append(row)
    out["curve"] = curve
    bins = np.minimum((t.score.rank(pct=True, method="first") * 10).astype(int), 9)
    out["calibration"] = [{"group": int(i) + 1, "expected": float(g.score.mean()), "seen": float(g.refused.mean())} for i, g in t.groupby(bins)]
    gain = m.feature_importance("gain")
    out["drivers"] = [{"name": WORDS[n], "weight": float(g / gain.sum())} for g, n in sorted(zip(gain, names, strict=True), reverse=True)[:10]]
    (DATA / "ai").mkdir(parents=True, exist_ok=True)
    (DATA / "ai" / "rank.json").write_text(json.dumps(out, indent=1))
    m.save_model(CACHE / "rank-model.txt")
    t.drop(columns=["when"]).to_parquet(CACHE / "rank-test.parquet")
    for name, f in out["fair"].items():
        for g in f["groups"]:
            print(name, g["by"], g["group"], g["paid_lines"], round(g["false_alarms"], 4), round(g["against_average"], 2))
    for n, w in out["ways"].items():
        print(n, {k: round(v, 3) for k, v in w.items() if k != "months"}, "worst month", round(min(x["money_found"] for x in w["months"]), 3))


if __name__ == "__main__":
    main()
