"""The cases for pilot 3: what the records say about 100 open questions, in short sentences.

    python -m ai.cases            # needs the warehouse, writes ai/cases.json

50 funding requests and 50 purchase lines for the test, 10 of each kind for trying out the instructions.
"""

import json
from pathlib import Path

from audit.invoices import connect, head
from audit.paths import SQL
from audit.results import rows
from audit.review import money, short_list

HERE = Path(__file__).parent
day = lambda v: f"{int(v[8:10])} {('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December')[int(v[5:7]) - 1]} {v[:4]}"
clock = lambda v: f"{day(v)}, {v[11:16]}"


def requests(con):
    h, out = head(SQL / "invoices" / "paid_twice.sql"), []
    for r in short_list(con, 60):
        worst = max((m for m in r["months"] if m["again"]), key=lambda m: m["paid"])
        facts = [
            f"Funding request {r['request']}, funding year {r['year']}, supplier {r['supplier']}.",
            f"{r['open_lines']} invoice {'lines were' if r['open_lines'] > 1 else 'line was'} paid although an equal line had been paid before: same request, same supplier, same date and same amount.",
            f"Total of the repeated {'lines' if r['open_lines'] > 1 else 'line'}: {money(r['open_money'])}.",
            f"The agreement pays {money(r['per_month'])} for each month." if r["per_month"] else f"The agreement covers {money(r['agreed'])} in total.",
            f"Paid for {worst['name']}: {money(worst['paid'])}.",
            f"The last of these invoices arrived on {day(r['last_received'])}.",
            "No record on file explains the second payment.",
        ]
        out.append(
            {
                "id": r["request"],
                "kind": "paid_twice",
                "use": "test" if r["rank"] <= 50 else "tune",
                "to": "the supplier" if r["sender"] == "S" else "the customer",
                "facts": facts,
                "goal": h["goal"],
                "ask_for": h["ask_for"],
            }
        )
    return out


def purchases(con):
    say = {
        "order_after_invoice": lambda r: [f"The supplier's invoice is dated {day(r['billed'])}.", f"The order was written on {day(r['ordered'])}, {r['days']} days later, by account {r['ordered_by']}."],
        "one_account_orders_and_receives": lambda r: [f"Account {r['ordered_by']} wrote the order on {clock(r['ordered'])}.", f"The same account recorded the delivery on {clock(r['received'])}."],
        "records_and_releases": lambda r: [f"Account {r['person']} recorded the invoice on {clock(r['recorded'])}.", "The payment was blocked. The same account removed the block."],
        "paid_without_delivery": lambda r: ["This line needs a recorded delivery before it is paid.", "No delivery is recorded.", f"The invoice was paid on {day(r['closed'])}."],
        "more_invoices_than_deliveries": lambda r: [f"Deliveries recorded: {r['deliveries']}.", f"Invoices recorded: {r['invoices']}.", f"Credit notes recorded: {r['credits']}."],
    }
    out = []
    for name, facts in say.items():
        h = head(SQL / "purchases" / f"{name}.sql")
        for n, r in enumerate(rows(con, f"select * from p_{name} where status = 'open' order by value desc, id limit 12"), 1):
            first = [f"Purchase line {r['id'].replace('_', ', item ')}, supplier {r['supplier']}, kind of purchase: {r['area'] or 'not given'}.", f"Value of the line: EUR {r['value']:,.0f}."]
            out.append(
                {
                    "id": r["id"],
                    "kind": name,
                    "use": "test" if n <= 10 else "tune",
                    "to": "the head of purchasing" if "order" in name else "the head of accounts payable",
                    "facts": first + facts(r),
                    "goal": h["goal"],
                    "ask_for": h["ask_for"],
                }
            )
    return out


if __name__ == "__main__":
    con = connect(read_only=True)
    cases = requests(con) + purchases(con)
    (HERE / "cases.json").write_text(json.dumps(cases, indent=1, ensure_ascii=False))
    print(len(cases), {u: sum(c["use"] == u for c in cases) for u in ("tune", "test")})
    for c in cases[:1] + cases[60::12]:
        print(json.dumps(c, indent=1, ensure_ascii=False))
