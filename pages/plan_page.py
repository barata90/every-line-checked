"""Eighteen ideas for audit tests in a telecom group. The visitor weighs them and sees which ones fit into the time."""

import json

from audit.paths import SITE

from .shell import load, n, page, pct

# Every score is a starting value from 1 to 5, set by judgement. In a real plan the audit team sets them.
IDEAS = [
    {"id": "paid-twice", "area": "Money going out", "name": "Paid twice", "goal": "Every service is paid once.", "data": "Invoice lines, payments, agreements", "rule": "Same supplier, same date and same amount as a line that was already paid.", "false": "Equal services for several places.", "asks": "Accounts payable", "risk": 4, "ready": 5, "value": 5, "weeks": 3, "done": "/tests#paid_twice"},
    {"id": "late-order", "area": "Money going out", "name": "Order after the invoice", "goal": "Every purchase is approved before the supplier starts.", "data": "Orders with their time, invoices", "rule": "The order was written after the date of the invoice.", "false": "Urgent repairs with a written approval.", "asks": "Purchasing", "risk": 4, "ready": 5, "value": 4, "weeks": 2, "done": "/tests#order_after_invoice"},
    {"id": "one-person", "area": "Money going out", "name": "One person records and releases", "goal": "A blocked invoice is released by somebody else.", "data": "Steps in the accounting system with the account and the time", "rule": "One account recorded the invoice and lifted its payment block.", "false": "A program that uses one account for many people.", "asks": "Head of accounts payable", "risk": 5, "ready": 4, "value": 4, "weeks": 2, "done": "/tests#records_and_releases"},
    {"id": "bank-account", "area": "Money going out", "name": "New bank account just before a payment", "goal": "Money goes only to an account that somebody has checked.", "data": "Changes in the supplier records, payments", "rule": "A payment within 14 days after the bank account changed, with no call back on file.", "false": "A supplier that really changed its bank.", "asks": "The team that keeps the supplier records", "risk": 5, "ready": 3, "value": 5, "weeks": 3},
    {"id": "shared-account", "area": "Money going out", "name": "Supplier and employee share a bank account", "goal": "Nobody approves payments to themselves.", "data": "Supplier records and payroll records. This is very confidential, so few people may see it.", "rule": "Equal bank account, address or telephone number.", "false": "Travel costs that are paid back.", "asks": "Human resources, together with the head of audit", "risk": 5, "ready": 2, "value": 4, "weeks": 4},
    {"id": "tower-rent", "area": "Money going out", "name": "Tower rent against the contract", "goal": "Each site is paid once a month, at the price of the contract.", "data": "Rent contracts, the list of sites, invoices", "rule": "Paid above the contract price, or rent for a site that is closed.", "false": "A price increase that stands in the contract.", "asks": "The team for sites and property", "risk": 3, "ready": 3, "value": 5, "weeks": 6},
    {"id": "never-billed", "area": "Money coming in", "name": "Calls and data that were never billed", "goal": "All use of the network ends up on a bill.", "data": "Usage records of the network, records of the billing system", "rule": "Use without a line on the bill, for each customer and day.", "false": "Free packages and test numbers.", "asks": "The billing team", "risk": 5, "ready": 2, "value": 5, "weeks": 10},
    {"id": "price-list", "area": "Money coming in", "name": "Price on the bill against the price list", "goal": "Customers pay the price that was valid on that day.", "data": "The price list with its dates, bills", "rule": "The charged price is not the valid one.", "false": "Own contracts of large customers.", "asks": "The pricing team", "risk": 4, "ready": 3, "value": 4, "weeks": 6},
    {"id": "credits", "area": "Money coming in", "name": "Credits given by staff", "goal": "Every credit has a reason and an approval.", "data": "Changes on bills, with the account, the reason and the amount", "rule": "Many credits by one person or to one number, or many just below the own limit.", "false": "Credits after a known failure of the network.", "asks": "Head of customer service", "risk": 4, "ready": 4, "value": 4, "weeks": 3},
    {"id": "partners", "area": "Money coming in", "name": "Charges between operators", "goal": "What a partner bills agrees with the own records.", "data": "Own call records, invoices of partners, agreed rates", "rule": "More than 1% difference for one partner and month.", "false": "Time zones at the end of a month.", "asks": "The team for partner contracts", "risk": 4, "ready": 3, "value": 5, "weeks": 8},
    {"id": "commission", "area": "Money coming in", "name": "Commission for customers who leave at once", "goal": "Commission is paid for customers who stay.", "data": "New customers by dealer, use, payments, commissions", "rule": "Commission paid, but no use or no payment within 90 days.", "false": "Customers who pay once a year.", "asks": "The sales office", "risk": 4, "ready": 4, "value": 4, "weeks": 4},
    {"id": "sim-identity", "area": "Money coming in", "name": "SIM cards without a checked identity", "goal": "Every active number belongs to a person or company that was checked.", "data": "Activated numbers, the register of identities", "rule": "An active number with no identity, an expired one, or one that is used too often.", "false": "SIM cards in machines.", "asks": "The team for legal rules", "risk": 5, "ready": 3, "value": 3, "weeks": 4},
    {"id": "stock", "area": "Things and projects", "name": "Phones missing between warehouse and shop", "goal": "Every device can be followed until it is sold.", "data": "Movements of stock, counts, sales", "rule": "Sent but never received, or sold but never in stock.", "false": "Goods that are still on the way.", "asks": "Logistics", "risk": 3, "ready": 4, "value": 3, "weeks": 4},
    {"id": "equipment", "area": "Things and projects", "name": "Equipment paid but not installed", "goal": "What was paid is working in the network.", "data": "Project costs, deliveries, the list of equipment in the network", "rule": "Paid more than 90 days ago and not on the list.", "false": "Spare parts.", "asks": "Network planning", "risk": 4, "ready": 3, "value": 5, "weeks": 8},
    {"id": "leavers", "area": "People and systems", "name": "Accounts of people who left", "goal": "Access ends on the last working day.", "data": "The list of employees, accounts in each system with their last use", "rule": "An account that is open, or was used, after the last day.", "false": "People who moved to another company of the group.", "asks": "IT security", "risk": 5, "ready": 4, "value": 3, "weeks": 2},
    {"id": "rights", "area": "People and systems", "name": "Rights that do not fit together", "goal": "Nobody can order, receive and pay alone.", "data": "Rights of each account in the purchasing and payment systems", "rule": "One account holds two rights from the list of forbidden pairs.", "false": "A small country with few people and a written second check.", "asks": "The owners of the systems", "risk": 5, "ready": 3, "value": 4, "weeks": 5},
    {"id": "changes", "area": "People and systems", "name": "System changes without approval", "goal": "Every change of an important system was approved before it went live.", "data": "Requests for changes, the log of installed changes", "rule": "A change that was installed without an approved request.", "false": "Urgent repairs that were approved the next day.", "asks": "IT operations", "risk": 4, "ready": 3, "value": 3, "weeks": 4},
    {"id": "ai-tools", "area": "People and systems", "name": "AI tools without an owner", "goal": "Every AI tool has an owner, a purpose and a test.", "data": "The list of approved AI tools, network logs, the software list", "rule": "In use but not on the list, or no test within twelve months.", "false": "Trials without company data.", "asks": "The person responsible for data protection", "risk": 4, "ready": 2, "value": 3, "weeks": 4},
]  # fmt: skip


def main():
    twice = next(t for t in load("results")["tests"] if t["id"] == "paid_twice")
    (SITE / "data" / "plan.json").write_text(json.dumps(IDEAS, ensure_ascii=False, separators=(",", ":")))
    steps = [
        ("What should be true?", "Payments are made once for each service delivered."),
        ("Which data shows it?", "Invoice lines with supplier, date and amount, and the agreement with the price of a month. The two files come from two systems, so they had to be matched first."),
        ("What is the rule?", "Same request, same supplier, same date and same amount as an earlier paid line."),
        (
            "How often is it wrong?",
            f"Tried on all {n(twice['found'])} repeats. The official reviewer had refused or reduced {pct(twice['agreement'])} of them, so the rule points at the right place. Five rules then cleared {n(twice['explained'])} of the {n(twice['found'] - twice['stopped'])} lines that were paid again.",
        ),
        ("What does a person say?", "The largest 50 requests go to the review desk. A person asks, leaves it, or wants more data."),
        ("May it run every month?", "Yes, after the head of audit agrees with the rule, the limits and the owner. Until then it runs only by hand."),
    ]
    body = f"""
<section class="pagehead"><div class="wrap"><h1>Which test should come first?</h1>
<p class="lead">Eighteen ideas for a telecom group, scored by risk, by how ready the data is, and by what a result is worth. Say what matters to you and how much time there is. The plan changes at once.</p></div></section>

<section class="tight"><div class="wrap split">
<div class="weights">
<div><label for="w-risk">Risk counts <span></span></label><input type="range" id="w-risk" min="0" max="5" value="3"></div>
<div><label for="w-ready">Ready data counts <span></span></label><input type="range" id="w-ready" min="0" max="5" value="2"></div>
<div><label for="w-value">Value counts <span></span></label><input type="range" id="w-value" min="0" max="5" value="2"></div>
<div><label for="weeks">Time of one person: <span></span></label><input type="range" id="weeks" min="4" max="52" step="2" value="12"></div>
<p class="note">All scores are starting values, set by judgement and not by data. In a real plan the audit team sets them, and you can change each one below.</p></div>
<div><div class="says" id="plan-says" aria-live="polite"></div><div id="plan-areas" style="margin-top:26px"></div></div>
</div></section>

<section class="tight"><div class="wrap"><ol class="ideas" id="ideas"></ol>
<div class="row" style="margin-top:24px"><button type="button" id="plan-save">Download this plan</button><button type="button" class="plain" id="plan-reset">Back to the starting values</button></div></div></section>

<section><div class="wrap split">
<div class="head"><h2>How an idea becomes a monthly test</h2><p>Six questions, always in this order. Here with the first idea of the list.</p></div>
<ol class="list six">{"".join(f"<li><div><h3>{i}. {a}</h3><p>{b}</p></div></li>" for i, (a, b) in enumerate(steps, 1))}</ol>
</div></section>
"""
    page(
        "plan",
        "Audit analytics plan: which test should come first?",
        "Eighteen test ideas for a telecom group with data, rule and false alarms. Weigh risk, ready data and value, and see what one person can do in the time you have.",
        body,
        "/plan",
        ["plan"],
    )


if __name__ == "__main__":
    main()
