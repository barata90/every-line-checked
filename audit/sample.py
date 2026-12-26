"""An invented payment list of a telecom group in six countries, with planted problems. It is for the page "Your own file".

Everything in it is made up by this program: no supplier, person or amount exists. Because the problems are planted,
the page can show how many of them the tests find, and how many good lines they point at.

    python -m audit.sample
"""

import csv
import json
import random
from datetime import date, timedelta

from .paths import SITE

OUT = SITE / "sample"
LIMIT = 10_000
KINDS = {  # kind of cost: suppliers, usual size, spread, how often per month and country
    "Tower rent": (6, 2_400, 0.25, 6), "Fibre": (5, 3_300, 0.7, 5), "Energy": (7, 1_250, 0.9, 7), "Equipment": (5, 6_100, 1.0, 3),
    "SIM cards": (3, 4_200, 0.6, 1), "Marketing": (6, 2_900, 0.9, 3), "Call centre": (3, 7_800, 0.35, 1), "Travel": (4, 610, 0.8, 4), "Consulting": (5, 5_400, 0.7, 2),
}  # fmt: skip


def build(seed=7):
    r = random.Random(seed)
    people = [f"user{n:02d}" for n in range(1, 25)]
    bosses = [f"lead{n:02d}" for n in range(1, 9)]
    rows, count = [], {}

    def workday(y, m):
        while True:
            d = date(y, m, r.randint(1, 28))
            if d.weekday() < 5 or r.random() < 0.02:
                return d

    for step in range(12):
        y, m = 2025 + (step + 11) // 12, (step + 11) % 12 + 1  # December 2025 to November 2026
        for country in "ABCDEF":
            for kind, (suppliers, size, spread, often) in KINDS.items():
                for _ in range(max(0, round(r.gauss(often, 0.8)))):
                    s = r.randint(1, suppliers)
                    name = f"{kind} {country}{s:02d}"
                    count[name] = count.get(name, r.randint(100, 4000)) + r.randint(1, 9)
                    amount = round(size * r.lognormvariate(0, spread), 2)
                    if kind == "Tower rent":
                        amount = round(size * (0.8 + 0.1 * s), 2)  # the same rent for every mast of one owner
                    if kind == "Consulting" and r.random() < 0.3:
                        amount = float(round(amount / 1000) * 1000 or 1000)
                    rows.append(
                        {
                            "Country": f"Country {country}",
                            "Supplier": name,
                            "Invoice number": f"{'INV' if s % 2 else kind[:2].upper()}-{count[name]:05d}",
                            "Invoice date": workday(y, m),
                            "Amount": amount,
                            "Entered by": r.choice(people),
                            "Approved by": r.choice(bosses),
                            "Kind of cost": kind,
                        }
                    )
    rows.sort(key=lambda x: (x["Invoice date"], x["Supplier"], x["Invoice number"]))
    key = {}

    def plant(name, new):
        key.setdefault(name, []).append(new)
        rows.append(new)

    good = [x for x in rows if x["Kind of cost"] not in ("Tower rent", "Travel") and 1500 < x["Amount"] < 9000]
    for x in r.sample(good, 14):  # the same invoice arrives again some weeks later
        plant("repeated_invoice", x | {"Invoice date": x["Invoice date"] + timedelta(days=r.randint(9, 60)), "Entered by": r.choice(people)})
    for x in r.sample(good, 9):  # the number is typed in another way
        old = x["Invoice number"]
        new = r.choice([old.replace("-", ""), old.replace("0", "O", 1), old.replace("-0", "-"), old.replace("-", " / ")])
        plant("similar_number", x | {"Invoice number": new, "Invoice date": x["Invoice date"] + timedelta(days=r.randint(5, 40)), "Entered by": r.choice(people)})
    for x in r.sample([g for g in good if g["Country"] == "Country D"], 3):  # one purchase in several parts
        for part in range(r.choice([3, 4])):
            plant("split", x | {"Invoice number": f"{x['Invoice number']}-P{part + 1}", "Amount": round(r.uniform(3800, 7400), 2), "Invoice date": x["Invoice date"]})
    for _ in range(22):  # one person likes amounts just below the limit
        x = r.choice(good)
        plant(
            "below_limit",
            x
            | {
                "Country": "Country D",
                "Supplier": f"Consulting D{r.randint(1, 5):02d}",
                "Invoice number": f"INV-{r.randint(5000, 9999):05d}",
                "Amount": round(LIMIT * r.uniform(0.955, 0.999), 2),
                "Entered by": "user17",
                "Approved by": r.choice(bosses),
            },
        )
    for x in r.sample([g for g in rows if g["Country"] in ("Country B", "Country D")], 12):
        x["Approved by"] = x["Entered by"]
        key.setdefault("same_person", []).append(x)
    clean = [g for g in rows if not any(g is k for v in key.values() for k in v)]
    for x in r.sample(clean, 4):
        x["Amount"] = round(x["Amount"] * r.choice([20, 100]), 2)  # a decimal point in the wrong place
        key.setdefault("unusual_amount", []).append(x)
    clean = [g for g in clean if not any(g is k for k in key["unusual_amount"])]
    for x in r.sample(clean, 5):
        x["Invoice date"] = x["Invoice date"].replace(year=r.choice([2062, 2006, 1926]))
        key.setdefault("impossible_day", []).append(x)
    clean = [g for g in clean if not any(g is k for k in key["impossible_day"])]
    for x in r.sample(clean, 8):
        x[r.choice(["Invoice number", "Supplier", "Amount"])] = ""
        key.setdefault("empty_field", []).append(x)
    # Three kinds that the tests are known to miss. They show the visitor where the tests end.
    left = [g for g in good if not any(g is k for v in key.values() for k in v)]
    for x in r.sample(left, 5):
        plant("another_amount", x | {"Amount": round(x["Amount"] + r.choice([12.5, 25, 40]), 2), "Invoice date": x["Invoice date"] + timedelta(days=r.randint(9, 60))})
    for x in r.sample(left, 4):
        n = x["Invoice number"]
        plant("swapped_digits", x | {"Invoice number": n[:-2] + n[-1] + n[-2] if n[-1] != n[-2] else n[:-3] + n[-2] + n[-3] + n[-1], "Invoice date": x["Invoice date"] + timedelta(days=r.randint(9, 60))})
    for x in r.sample(left, 2):
        for part in range(3):
            plant(
                "parts_on_different_days",
                x
                | {
                    "Supplier": "Consulting D04",
                    "Country": "Country D",
                    "Invoice number": f"{x['Invoice number']}-{part + 1}",
                    "Amount": round(r.uniform(4200, 7900), 2),
                    "Invoice date": x["Invoice date"] + timedelta(days=3 * part),
                },
            )
    rows.sort(key=lambda x: (x["Country"], x["Kind of cost"], str(x["Invoice date"]), x["Supplier"], str(x["Invoice number"])))
    at = {id(x): n for n, x in enumerate(rows, 1)}
    return rows, {k: sorted(at[id(x)] for x in v) for k, v in key.items()}


def main():
    rows, key = build()
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "invented-payments.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows({k: (v.strftime("%d/%m/%Y") if isinstance(v, date) else f"{v:.2f}" if isinstance(v, float) else v) for k, v in x.items()} for x in rows)
    (OUT / "planted.json").write_text(json.dumps(key))
    print(len(rows), {k: len(v) for k, v in key.items()})


if __name__ == "__main__":
    main()
