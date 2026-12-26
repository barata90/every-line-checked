"""A small invented world: one funding request for each situation that the tests must tell apart."""

import csv

import duckdb
import pytest

from audit import invoices
from audit.fetch import TABLES


def line(request, billed, asked, paid=None, invoice=None, **more):
    """One invoice line. What is not said stays ordinary: the share of the fund is 80%, and the line is monthly."""
    arrived = {"back": "2021-07-15", "again": "2021-07-20", "new": "2021-07-20"}.get(invoice, "2021-07-10")
    return {
        "invoice_id": invoice or f"{request}-{billed}", "invoice_type": "SPI", "inv_service_provider_id_number_spin": "S1", "inv_received_date": f"{arrived}T00:00:00.000", "inv_line_num": "1", "funding_year": "2020",
        "funding_request_number": request, "invoice_delivery_deadline_dt": "2021-10-28T00:00:00.000", "billed_entity_number": f"C-{request}", "billed_entity_state": "TX", "bill_frequency": "Monthly", "customer_billed_dt": f"{billed}T00:00:00.000",
        "inv_tot_undiscounted_amt": str(abs(asked) / 0.8), "discount_rate": "80", "requested_inv_line_amt": str(asked), "approved_inv_line_amt": str(asked if paid is None else paid), "inv_line_completion_date": "2021-07-22T00:00:00.000",
    } | more  # fmt: skip


def agreement(request, monthly=1000, once=0, paid=None, agreed=None, **more):
    share = 0.8 * (monthly * 12 + once)
    return {
        "funding_request_number": request, "funding_year": "2020", "ben": f"C-{request}", "epc_organization_id": "S1", "state": "TX", "dis_pct": "0.8", "total_monthly_recurring_eligible_costs": str(monthly), "months_of_service": "12",
        "total_pre_discount_eligible_one_time_costs": str(once), "funding_commitment_request": str(share if agreed is None else agreed), "total_authorized_disbursement": str(paid or 0),
    } | more  # fmt: skip


def year(request, paid=800, skip=()):
    """Twelve ordinary months from July to June, each paid once."""
    return [line(request, f"{2020 + (m < 7)}-{m:02d}-01", paid) for m in (7, 8, 9, 10, 11, 12, 1, 2, 3, 4, 5, 6) if m not in skip]


JANUARY = "2021-01-01"
WORLD = {
    # request: (lines, agreement, what the test must say about the second line)
    "clean": (year("clean"), agreement("clean", paid=9600), None),
    "open, year full": (year("open, year full") + [line("open, year full", JANUARY, 800, invoice="again")], agreement("open, year full", paid=10400), "open"),
    "open, a month missing": (year("open, a month missing", skip=(6,)) + [line("open, a month missing", JANUARY, 800, invoice="again")], agreement("open, a month missing", paid=9600), "open"),
    "stopped": (year("stopped") + [line("stopped", JANUARY, 800, paid=0, invoice="again")], agreement("stopped", paid=9600), "stopped"),
    "came back": (year("came back") + [line("came back", JANUARY, 800, invoice="again")], agreement("came back", paid=9600), "returned"),
    "one invoice": ([line("one invoice", JANUARY, 800, invoice="same"), line("one invoice", JANUARY, 800, invoice="same", inv_line_num="2")], agreement("one invoice", paid=1600), "explained"),
    "half and half": ([line("half and half", JANUARY, 400), line("half and half", JANUARY, 400, invoice="again")], agreement("half and half", paid=800), "explained"),
    "three months each": ([line("three months each", JANUARY, 2400), line("three months each", JANUARY, 2400, invoice="again")], agreement("three months each", paid=4800), "explained"),
    "once in two parts": (
        [line("once in two parts", JANUARY, 400, bill_frequency="One-time"), line("once in two parts", JANUARY, 400, invoice="again", bill_frequency="One-time")],
        agreement("once in two parts", monthly=0, once=1000, paid=800),
        "explained",
    ),
    "no agreement": ([line("no agreement", JANUARY, 800), line("no agreement", JANUARY, 800, invoice="again")], None, "cannot be checked"),
    "taken back first": (
        [line("taken back first", JANUARY, 800), line("taken back first", JANUARY, -800, invoice="back"), line("taken back first", JANUARY, 800, invoice="new")],
        agreement("taken back first", paid=800),
        None,
    ),
    "one cent apart": ([line("one cent apart", JANUARY, 800), line("one cent apart", JANUARY, 800.01, invoice="again")], agreement("one cent apart", paid=1600.01), None),
    "late, paid": ([line("late, paid", JANUARY, 800, inv_received_date="2021-10-29T00:00:00.000")], agreement("late, paid", paid=800), None),
    "late, refused": ([line("late, refused", JANUARY, 800, paid=0, inv_received_date="2021-11-03T00:00:00.000")], agreement("late, refused"), None),
    "late, extended": ([line("late, extended", "2020-02-01", 800, inv_received_date="2020-08-01T00:00:00.000", invoice_delivery_deadline_dt="2020-04-28T00:00:00.000")], agreement("late, extended", paid=800), None),
    "future": ([line("future", "2021-08-01", 800, paid=0)], agreement("future"), None),
    "wrong sum, paid": ([line("wrong sum, paid", JANUARY, 1000, inv_tot_undiscounted_amt="1000")], agreement("wrong sum, paid", paid=1000), None),
    "wrong sum, corrected": ([line("wrong sum, corrected", JANUARY, 1000, paid=800, inv_tot_undiscounted_amt="1000")], agreement("wrong sum, corrected", paid=800), None),
    "nothing approved": ([line("nothing approved", JANUARY, 800)], agreement("nothing approved", paid=800, agreed=0), None),
}


def write(folder, name, rows):
    (folder / name).mkdir(parents=True)
    with open(folder / name / "part_000.csv", "w", newline="") as f:
        w = csv.DictWriter(f, TABLES[name]["columns"].split(","), restval="")
        w.writeheader()
        w.writerows(rows)


@pytest.fixture(scope="session")
def world(tmp_path_factory):
    """The invented lines, loaded and tested by exactly the same SQL files as the 3.3 million real ones."""
    folder = tmp_path_factory.mktemp("cache")
    write(folder, "invoices", [x for lines, _, _ in WORLD.values() for x in lines])
    write(folder, "agreements", [a for _, a, _ in WORLD.values() if a])
    con = duckdb.connect()
    with pytest.MonkeyPatch.context() as m:
        m.setattr(invoices, "CACHE", folder)
        invoices.load(con)
        invoices.test(con)
    return con
