"""Every rule on a case where the right answer is known in advance."""

import pytest

from audit import monthly
from tests.conftest import WORLD


@pytest.mark.parametrize(("request_name", "expected"), [(k, v[2]) for k, v in WORLD.items()])
def test_a_repeated_line_gets_the_right_answer(world, request_name, expected):
    found = world.execute("select status from t_paid_twice where request = ?", [request_name]).fetchall()
    assert found == ([(expected,)] if expected else [])


def test_the_reason_is_written_down_for_every_repeated_line(world):
    why = dict(world.execute("select request, because from t_paid_twice").fetchall())
    assert why["came back"] == "The money came back"
    assert why["one invoice"] == "Several equal lines on one invoice"
    assert why["half and half"] == "Within the agreed cost of that period"
    assert why["three months each"] == "Each line covers several months of the agreed year"
    assert why["once in two parts"] == "Within the agreed one-time cost"
    assert why["no agreement"] == "No agreement on file"


def test_the_possible_loss_under_three_assumptions(world):
    rows = {r: v for r, *v in world.execute("select request, repeated::double, above_month::double, above_year::double, pattern from open_requests").fetchall()}
    assert rows["open, year full"] == [800, 800, 800, "More was paid than agreed for the whole year"]
    assert rows["open, a month missing"] == [800, 800, 0, "Another month was never paid"]


def test_late_early_wrong_and_unapproved(world):
    status = lambda t: dict(world.execute(f"select request, status from t_{t}").fetchall())
    assert status("too_late") == {"late, paid": "open", "late, refused": "stopped", "late, extended": "explained"}
    assert status("future_date") == {"future": "stopped"}
    assert status("cost_times_discount") == {"wrong sum, paid": "open", "wrong sum, corrected": "stopped"}
    assert world.execute("select at_stake from t_cost_times_discount where status = 'open'").fetchall() == [(200.0,)]
    assert status("above_agreement") == {"open, year full": "open", "nothing approved": "open"}


# ---- the monthly comparison


def test_a_new_question_and_a_vanished_one_are_both_seen(world):
    now = monthly.questions(world)
    before = {t: dict(q) for t, q in now.items()}
    gone, new = sorted(before["paid_twice"])
    before["paid_twice"] = {gone: [3, 2400.0]}  # three lines before, one now; the other key is new
    d = monthly.compare(now, before)["paid_twice"]
    assert (d["open"], d["new"], d["new_money"], d["gone"], d["gone_money"], d["keys"]) == (2, 1, 800.0, 2, 1600.0, [(new, 1)])
    assert all(v["new"] == v["gone"] == 0 for v in monthly.compare(now, now).values())


QUIET = {"month": "2026-11", "lines": 20_000, "usual": 22_000, "repeats": 90, "stopped": 88, "share": 88 / 90, "new": 0, "money": 0.0, "wrong": 0, "wrong_money": 0.0, "late": 0, "missing": 0.001, "usual_missing": 0.001}


@pytest.mark.parametrize(
    ("change", "words"),
    [
        ({"new": 3, "money": 1200.0}, "3 repeated lines without an explanation, US$1,200"),
        ({"stopped": 70, "share": 70 / 90}, "stopped 78%"),
        ({"wrong_money": 101.0}, "above cost times discount"),
        ({"late": 41}, "41 lines were paid after the last day"),
        ({"missing": 0.03}, "lack a field"),
        ({"lines": 9_000}, "9,000 lines arrived"),
        ({"lines": 50_000}, "50,000 lines arrived"),
    ],
)
def test_a_person_is_called_for_each_reason_alone(change, words):
    calls = monthly.reasons(QUIET | change)
    assert len(calls) == 1 and words in calls[0]


@pytest.mark.parametrize("change", [{}, {"wrong_money": 5.0}, {"late": 10}, {"repeats": 10, "stopped": 5, "share": 0.5}, {"missing": 0.02}])
def test_nobody_is_called_for_nothing(change):
    assert monthly.reasons(QUIET | change) == []
