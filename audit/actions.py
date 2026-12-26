"""What should happen next: one list, used by the site, the working papers, the report and both dashboards.

The numbers come from data/results.json, so the list cannot say something that the tests did not find. Every action
is a proposal. Nobody outside this project has been asked anything, so no action is marked as done.

    python -m audit.actions
"""

import json

from .invoices import one
from .paths import DATA


def usd(v, digits=1):
    return f"US${v / 1e6:,.{digits}f} million" if v >= 1e6 else f"US${v:,.0f}"


def eur(v):
    return f"€{v / 1e6:,.1f} million" if v >= 1e6 else f"€{v:,.0f}"


def time_left(con):
    """The regulator aims to finish its inquiries within five years after the service of a funding year ended (30 June of the next year)."""
    today = one(con, "select max(received) from lines")[0]
    rows = con.execute("""
        select year, make_date(year + 6, 6, 30) as aim, count(*) as n, count(distinct request) as requests, sum(paid)::double as money
        from t_paid_twice where status = 'open' group by 1, 2 order by 1""").fetchall()
    years = [{"year": y, "aim": a.isoformat(), "lines": n, "requests": r, "money": m, "days": (a - today).days} for y, a, n, r, m in rows]
    late = [y for y in years if y["days"] < 0]
    return {"today": today.isoformat(), "years": years, "passed": {"money": sum(y["money"] for y in late), "requests": sum(y["requests"] for y in late)}, "next": next(y for y in years if y["days"] >= 0)}


def actions(r, left):
    i, p, tests = r["invoices"], r["purchases"], {t["id"]: t for t in r["tests"]}
    buy = {t["id"]: t for t in p["tests"]}
    pair, late, gone, sums = i["paid_twice"]["biggest_pair"], i["too_late_cluster"], i["nothing_approved"], r["trend"]["cost_times_discount"]
    weak = min(r["trend"]["paid_twice"], key=lambda y: y["unexplained_stopped"] / y["unexplained"] if y["y"] >= 2022 else 1)
    nxt = left["next"]
    return [
        {"area": "Invoices", "priority": "First", "owner": "Payment review team", "action": "Ask for the invoices behind one supplier's repeated lines", "money": pair["money"], "currency": "US$",
         "why": f"{pair['lines']} repeated lines in {pair['requests']} requests of one supplier hold {pair['share']:.0%} of the open money.", "first_step": "Send the three question letters and ask for the contract, the invoices and the proof of delivery."},
        {"area": "Invoices", "priority": "First", "owner": "Payment review team", "action": f"Ask about funding year {nxt['year']} before {int(nxt['aim'][8:])} June {nxt['aim'][:4]}", "money": nxt["money"], "currency": "US$",
         "why": f"The regulator aims to finish its inquiries within five years after the service ended. For {nxt['requests']} requests that date is {nxt['days'] // 30} months away.", "first_step": "Send the questions of this year first, largest amount first."},
        {"area": "Invoices", "priority": "First", "owner": "Programme office", "action": "Explain payments on requests that have no approved money any more", "money": gone["money"], "currency": "US$",
         "why": f"{gone['requests']} requests were paid and later lost their approval. One customer with one supplier holds {gone['biggest_pair']['share']:.0%} of the amount.", "first_step": "Check whether a letter to recover the money was sent, and when."},
        {"area": "Invoices", "priority": "First", "owner": "Owner of the invoice system", "action": "Run the test for repeated lines before the payment", "money": i["paid_twice"]["by_status"]["open"]["money"], "currency": "US$",
         "why": f"{i['paid_twice']['by_status']['open']['n']:,} repeats were paid without a record that explains them.", "first_step": "Hold a line when an equal line is already paid and no record explains it."},
        {"area": "Invoices", "priority": "Next", "owner": "Payment review team", "action": f"Find out why the review let more repeats through in {weak['y']}", "money": weak["open_amount"], "currency": "US$",
         "why": f"In {weak['y']} the review stopped {weak['unexplained_stopped'] / weak['unexplained']:.0%} of the repeats that no record explains. In 2024 it was {next(y['unexplained_stopped'] / y['unexplained'] for y in r['trend']['paid_twice'] if y['y'] == 2024):.0%}.", "first_step": "Read 25 of the lines that got through, and the notes of the reviewers."},
        {"area": "Invoices", "priority": "Next", "owner": "Payment review team", "action": "Ask why one batch of late lines was paid", "money": late["money"], "currency": "US$",
         "why": f"{late['lines']:,} of the {tests['too_late']['open']:,} open late lines came from one supplier on 27 April 2020, {late['days_late']} days after the last day.", "first_step": "Ask for the waiver, if there was one."},
        {"area": "Invoices", "priority": "Watch", "owner": "Owner of the invoice system", "action": "Confirm that wrong sums can no longer be paid", "money": sum(y["paid"] for y in sums if y["y"] >= 2024), "currency": "US$",
         "why": f"Payments above cost × discount fell from {usd(next(y['paid'] for y in sums if y['y'] == 2021))} in 2021 to US${next(y['paid'] for y in sums if y['y'] == 2026):,.0f} in 2026, after the new system of November 2023.", "first_step": "Keep the monthly test on. Close the point after twelve quiet months."},
        {"area": "Invoices", "priority": "Next", "owner": "Data owner", "action": "Fill in the missing discount rates", "money": None, "currency": "US$",
         "why": f"{i['no_discount']:,} invoice lines sent by suppliers carry no discount rate, so the test for wrong sums cannot check them.", "first_step": "Take the rate from the approved request."},
        {"area": "Purchases", "priority": "First", "owner": "IT security", "action": f"Find out who uses the account {p['one_account']['account']}", "money": p["one_account"]["value"], "currency": "€",
         "why": f"This account ordered and received the same goods on {p['one_account']['lines']:,} lines. It also works at night and at weekends, so several people or a program may share it.", "first_step": "Ask for the list of people with access, and give each person an own account."},
        {"area": "Purchases", "priority": "First", "owner": "Head of accounts payable", "action": "Separate recording an invoice from releasing it", "money": buy["records_and_releases"]["value"], "currency": "€",
         "why": f"One person recorded and released {p['one_person']['lines']:,} lines, half of them within {p['one_person']['minutes']:.0f} minutes. The same person lifted {p['one_person']['blocks'] / p['one_person']['all_blocks']:.0%} of all payment blocks.", "first_step": "Remove one of the two rights. Read the largest 25 lines."},
        {"area": "Purchases", "priority": "Next", "owner": "Head of purchasing", "action": "Stop invoices that have no order yet", "money": buy["order_after_invoice"]["value"], "currency": "€",
         "why": f"On {buy['order_after_invoice']['found']:,} lines the order was written two days or more after the supplier's invoice.", "first_step": "Send the ten departments with most cases their own list."},
        {"area": "Purchases", "priority": "Next", "owner": "Data owner", "action": "Refuse impossible dates at entry", "money": None, "currency": "€",
         "why": f"{p['impossible_dates']['lines']} purchase lines carry a date that cannot be right, the oldest from {p['impossible_dates']['oldest']}, and {i['dates']['impossible']} invoice lines name a month in a year such as 16 or 7019.", "first_step": "Add a check on the year in both systems."},
    ]  # fmt: skip


def main():
    from .invoices import connect

    con = connect(read_only=True)
    r = json.loads((DATA / "results.json").read_text())
    left = time_left(con)
    out = {"time_left": left, "actions": [{"id": n, "status": "Proposed"} | a for n, a in enumerate(actions(r, left), 1)]}
    (DATA / "actions.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    return out


if __name__ == "__main__":
    o = main()
    print(json.dumps(o["time_left"], indent=1)[:600])
    for a in o["actions"]:
        print(a["id"], a["priority"], a["owner"], "|", a["action"], "|", a["money"] and round(a["money"]), "|", a["why"])
