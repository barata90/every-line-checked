"""The tables of the dashboard: small, coded, and all worked out from the audit warehouse."""

import json

import pandas as pd

from audit import codes
from audit.invoices import MONTHLY, connect, head
from audit.paths import DATA, SQL
from audit.purchases import TESTS
from audit.score import LEVELS, PATTERNS

OUTCOMES = {1: "Refused or reduced by the reviewer", 2: "Explained by a record", 3: "Cannot be checked", 4: "Question to ask", 5: "Nothing to ask"}
STATUS = {"stopped": (1, "Stopped by the reviewer"), "explained": (2, "Explained by a record"), "returned": (5, "The money came back"), "cannot be checked": (3, "Cannot be checked"), "open": (4, "Question to ask")}
NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska",
    "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
    "AS": "American Samoa", "GU": "Guam", "MP": "Northern Mariana Islands", "PR": "Puerto Rico", "VI": "Virgin Islands",
}  # fmt: skip
# One square per state, so that a small state is as easy to read as a large one: column, row.
SQUARES = {
    "AK": (0, 0), "ME": (11, 0), "VT": (10, 1), "NH": (11, 1), "WA": (1, 2), "ID": (2, 2), "MT": (3, 2), "ND": (4, 2), "MN": (5, 2), "IL": (6, 2), "WI": (7, 2), "MI": (8, 2), "NY": (9, 2), "RI": (10, 2), "MA": (11, 2),
    "OR": (1, 3), "NV": (2, 3), "WY": (3, 3), "SD": (4, 3), "IA": (5, 3), "IN": (6, 3), "OH": (7, 3), "PA": (8, 3), "NJ": (9, 3), "CT": (10, 3), "CA": (1, 4), "UT": (2, 4), "CO": (3, 4), "NE": (4, 4), "MO": (5, 4), "KY": (6, 4), "WV": (7, 4), "VA": (8, 4), "MD": (9, 4), "DE": (10, 4),
    "AZ": (2, 5), "NM": (3, 5), "KS": (4, 5), "AR": (5, 5), "TN": (6, 5), "NC": (7, 5), "SC": (8, 5), "DC": (9, 5), "OK": (4, 6), "LA": (5, 6), "MS": (6, 6), "AL": (7, 6), "GA": (8, 6), "HI": (1, 7), "TX": (4, 7), "FL": (9, 7), "PR": (11, 7), "VI": (11, 6), "GU": (0, 6), "MP": (0, 7), "AS": (0, 5),
}  # fmt: skip


def squares():
    gap, features = 0.05, []
    for code, (x, y) in SQUARES.items():
        a, b, c, d = x + gap, x + 1 - gap, -y - 1 + gap, -y - gap
        features.append({"type": "Feature", "properties": {"State": code, "Name": NAMES[code]}, "geometry": {"type": "Polygon", "coordinates": [[[a, c], [b, c], [b, d], [a, d], [a, c]]]}})
    return {"type": "FeatureCollection", "features": features}


class Tables:
    def __init__(self):
        self.con = connect()
        codes.register(self.con)
        self.results = json.loads((DATA / "results.json").read_text())
        self.review = json.loads((DATA / "review.json").read_text())
        self.plan = json.loads((DATA / "actions.json").read_text())
        self.day = self.results["as_of"]

    def q(self, text):
        return self.con.sql(text).df()

    # ------------------------------------------------ what the facts are measured against

    def years(self):
        rows = []
        for y in [r[0] for r in self.con.execute("select distinct year from lines where year is not null order by 1").fetchall()]:
            aim = pd.Timestamp(y + 6, 6, 30)  # the service of a funding year ends on 30 June of the next year
            days = (aim - pd.Timestamp(self.day)).days
            band = 1 if days < 0 else 2 if days < 365 else 3 if days < 3 * 365 else 4
            shown = str(y) if y >= 2015 else "Before 2015"
            rows.append((str(y), shown, max(y, 2014), aim.date(), {1: "Time has passed", 2: "Less than 1 year", 3: "1 to 3 years", 4: "More than 3 years"}[band], band))
        rows.append(("Not given", "Not given", 9999, None, "Not given", 9))
        return pd.DataFrame(rows, columns=["Funding year", "Year", "Year order", "Five-year aim ends", "Time left", "Time order"])

    def states(self):
        return pd.DataFrame([(k, NAMES[k]) for k in sorted(NAMES)] + [("--", "Not given")], columns=["State", "State name"])

    def tests(self):
        names = [head(SQL / "invoices" / f"{t}.sql") | {"area": "Invoices"} for t in MONTHLY] + [head(SQL / "purchases" / f"{t}.sql") | {"area": "Purchases"} for t in TESTS]
        return pd.DataFrame([(h["name"], i, h["area"], h["question"], h["goal"]) for i, h in enumerate(names, 1)], columns=["Test", "Test order", "Area", "Question", "What should be true"])

    # ------------------------------------------------ facts

    def lines(self):
        d = self.q("""
            with twice as (select line, any_value(status) as status from t_paid_twice group by 1)
            select coalesce(l.year::varchar, 'Not given') as 'Funding year', coalesce(l.state, '--') as State,
                case when t.status in ('explained', 'returned') then 2 when t.status = 'cannot be checked' then 3 when t.status = 'open' then 4 when l.paid < l.asked then 1 else 5 end as k,
                count(*)::bigint as 'Line count', sum(l.asked)::double as 'Asked amount', sum(l.paid)::double as 'Paid amount'
            from lines l left join twice t using (line) group by all order by 1, 2, 3""")
        d.insert(2, "Outcome", d["k"].map(OUTCOMES))
        return d.rename(columns={"k": "Outcome order"})

    def found(self):
        parts = []
        for t in MONTHLY:
            name = head(SQL / "invoices" / f"{t}.sql")["name"].replace("'", "''")
            known = "case when explained_by is not null then 'Yes' when agreed is null then 'Not on file' else 'No' end" if t == "paid_twice" else "case when status = 'explained' then 'Yes' else 'No' end"
            asked = "asked" if t != "above_agreement" else "null"
            parts.append(f"""select '{name}' as test, status, because, {known} as known, year::varchar as year, coalesce(state, '--') as state, supplier, date_trunc('month', received)::date as month, count(*) as n,
                sum(at_stake)::double as stake, sum({asked})::double as asked from t_{t} group by all""")
        d = self.q(f"""with f as ({" union all ".join(parts)})
            select f.test as Test, status, because as Reason, known as 'A record explains it', year as 'Funding year', state as State, c.code as Supplier, month as 'Month received', year(month)::varchar as 'Year received', n::bigint as 'Found count', round(stake, 2) as 'Amount paid', round(asked, 2) as 'Amount asked'
            from f left join codes c on c.kind = 'S' and c.official = f.supplier order by all""")
        d.insert(2, "Status order", d["status"].map(lambda s: STATUS[s][0]))
        d["status"] = d["status"].map(lambda s: STATUS[s][1])
        return d.rename(columns={"status": "Status"})

    def requests(self):
        rows = []
        for r in self.review["list"]:
            rows.append(
                (
                    r["rank"],
                    r["request"],
                    r["supplier"],
                    r["state"] or "--",
                    str(r["year"]),
                    r["service"] or "Not given",
                    "The supplier" if r["sender"] == "S" else "The customer",
                    r["open_lines"],
                    round(r["open_money"], 2),
                    pd.Timestamp(r["last_received"]).date(),
                    "Letter ready, not sent",
                )
            )
        return pd.DataFrame(rows, columns=["Rank", "Request", "Supplier code", "State", "Funding year", "Service", "Who sent the invoice", "Repeated lines", "Question amount", "Last invoice", "Step reached"])

    def exposure(self):
        """The same open lines, counted under three assumptions. The three amounts must never be added up."""
        parts = [
            f"select year::varchar as y, coalesce(state, '--') as state, pattern, {i} as k, '{a}' as assumption, count(*)::bigint as n, round(sum({c}), 2)::double as v from open_requests group by all"
            for i, (c, a, _) in enumerate(LEVELS, 1)
        ]
        d = self.q(" union all ".join(parts) + " order by all")
        d.insert(3, "Kind order", d["pattern"].map({p: i for i, p in enumerate(PATTERNS, 1)}))
        return d.rename(columns={"y": "Funding year", "state": "State", "pattern": "Kind of question", "k": "Assumption order", "assumption": "Assumption", "n": "Request count", "v": "Loss amount"})

    def months(self):
        rows = [(r["request"], pd.Timestamp(m["month"]).date(), round(m["paid"] - m["again"], 2), round(m["again"], 2), round(r["per_month"] or 0, 2)) for r in self.review["list"] for m in r["months"]]
        return pd.DataFrame(rows, columns=["Request", "Month", "Once amount", "Again amount", "Agreed amount"])

    def days(self):
        return self.q("""
            select received as Day, count(*)::bigint as 'Lines that day', count(*) filter (paid < asked)::bigint as 'Refused that day', coalesce(sum(t.n), 0)::bigint as 'Repeats that day', round(coalesce(sum(t.m), 0), 2)::double as 'Repeat money that day'
            from lines l left join (select line, 1 as n, paid::double as m from t_paid_twice where status = 'open') t using (line) where received >= date '2017-01-01' group by 1 order by 1""")

    def coverage(self):
        d = self.q("""
            select l.year::varchar as y, count(*) as n, count(a.request) as agreed, count(l.last_day) as due, count(l.discount) as rate, count(coalesce(l.billed, l.delivered)) as dated
            from lines l left join agreements a using (request) where l.year >= 2013 group by 1 order by 1""")
        need = {"paid_twice": "agreed", "too_late": "due", "future_date": "dated", "above_agreement": "agreed", "cost_times_discount": "rate"}
        rows = [(head(SQL / "invoices" / f"{t}.sql")["name"], r.y, int(r.n), int(getattr(r, c))) for t, c in need.items() for r in d.itertuples()]
        return pd.DataFrame(rows, columns=["Test", "Funding year", "Lines of the year", "Lines with all fields"])

    def audits(self):
        a = pd.read_csv(DATA / "audits.csv")
        a["Result"] = ["No finding" if f == 0 else "One finding" if f == 1 else "Two or three findings" if f <= 3 else "Four findings or more" for f in a["findings"]]
        a["Result order"] = a["Result"].map({"No finding": 1, "One finding": 2, "Two or three findings": 3, "Four findings or more": 4})
        a["year"] = a["year"].astype(str)
        a["Answer order"] = a["answer"].map({"Agrees": 1, "Partly": 2, "Disagrees": 3, "Not asked": 4})
        a["answer"] = a["answer"].map({"Agrees": "Agrees", "Partly": "Agrees in part", "Disagrees": "Disagrees", "Not asked": "No answer needed"})
        names = {
            "report": "Report",
            "programme": "Programme",
            "year": "Audit year",
            "findings": "Finding count",
            "reviewed": "Reviewed amount",
            "effect": "Effect amount",
            "recovery": "Recovery amount",
            "answer": "Answer",
        }
        return a.rename(columns=names)[[*names.values(), "Answer order", "Result", "Result order"]]

    def purchases(self):
        parts = [
            f"select '{head(SQL / 'purchases' / f'{t}.sql')['name'].replace(chr(39), chr(39) * 2)}' as Test, status, because as Reason, count(*)::bigint as 'Purchase count', sum(value)::double as 'Purchase value' from p_{t} group by all"
            for t in TESTS
        ]
        d = self.q(" union all ".join(parts) + " order by all")
        # A test without an open line shows 0, not an empty cell.
        quiet = [t for t in d["Test"].unique() if not ((d["Test"] == t) & (d["status"] == "open")).any()]
        d = pd.concat([d, pd.DataFrame([(t, "open", "No open line", 0, 0.0) for t in quiet], columns=d.columns)], ignore_index=True)
        d.insert(2, "Status order", d["status"].map(lambda s: STATUS[s][0]))
        d["status"] = d["status"].map(lambda s: STATUS[s][1])
        return d.rename(columns={"status": "Status"})

    def areas(self):
        """Purchase lines with at least one open question, by kind of purchase. A line that fails three tests counts once here."""
        any_test = " union ".join(f"select id from p_{t} where status = 'open'" for t in TESTS)
        return self.q(
            f"select coalesce(nullif(area, ''), 'Not given') as 'Kind of purchase', count(*)::bigint as 'Area count', sum(value)::double as 'Area value' from purchases where id in ({any_test}) group by 1 order by 3 desc"
        )

    def paths(self):
        d = self.q("""
            with named as (
                select s.id, case step when 'Create Purchase Order Item' then 1 when 'Record Goods Receipt' then 2 when 'Record Service Entry Sheet' then 2 when 'Record Invoice Receipt' then 3 when 'Remove Payment Block' then 4 when 'Clear Invoice' then 5 end as k, min(moment) as moment
                from steps s where step in ('Create Purchase Order Item', 'Record Goods Receipt', 'Record Service Entry Sheet', 'Record Invoice Receipt', 'Remove Payment Block', 'Clear Invoice') group by 1, 2),
            pairs as (select id, k as a, lead(k) over (partition by id order by moment, k) as b from named),
            tidy as (
                select id, a, b, 1 as kind from pairs where b is not null and (a, b) <> (1, 5)
                union all select id, 3, 1, 2 from p_order_after_invoice
                union all select id, 1, 5, 2 from p_paid_without_delivery where status = 'open')
            select a as 'From order', b as 'To order', kind as 'Path order', count(*)::bigint as 'Path count', sum(p.value)::double as 'Path value' from tidy join purchases p using (id) group by all having count(*) >= 500 order by 1, 2, 3""")
        names = {1: "Order written", 2: "Goods delivered", 3: "Invoice recorded", 4: "Payment released", 5: "Invoice paid"}
        d.insert(0, "From", d["From order"].map(names))
        d.insert(2, "To", d["To order"].map(names))
        d.insert(4, "Path", d["Path order"].map({1: "Usual order", 2: "Needs a question"}))
        return d

    def ranking(self):
        """Pilot 1: what a team finds when it checks 5% of the lines of each month, for five ways to choose them."""
        r = json.loads((DATA / "ai" / "rank.json").read_text())["ways"]
        ways = {"largest": "Largest amounts first", "rule": "Repeated lines first", "model": "The model", "model_times_amount": "Model and amount together", "chance": "By chance"}
        return pd.DataFrame(
            [(name, i, r[k]["money_found"], r[k]["lines_found"], r[k]["hits"]) for i, (k, name) in enumerate(ways.items(), 1)], columns=["Way to choose", "Way order", "Money share", "Lines share", "Hit share"]
        )

    def actions(self):
        order = {"First": 1, "Next": 2, "Watch": 3}
        rows = [(a["id"], a["action"], a["area"], a["owner"], a["priority"], order[a["priority"]], a["why"], a["first_step"], a["status"]) for a in self.plan["actions"]]
        return pd.DataFrame(rows, columns=["Number", "Action", "Area", "Owner", "Priority", "Priority order", "Why", "First step", "Status"])


if __name__ == "__main__":
    t = Tables()
    for name in ("years", "states", "tests", "lines", "found", "requests", "exposure", "months", "days", "coverage", "audits", "purchases", "areas", "paths", "ranking", "actions"):
        d = getattr(t, name)()
        print("\n", name, d.shape)
        print(d.head(12 if name in ("paths", "years") else 4).to_string()[:2600])
