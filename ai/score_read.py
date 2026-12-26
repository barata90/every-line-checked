"""Compares the answers of a language model with the official answers of the audit committee's own tables.

python -m ai.score_read folder-with-answers [--use test]
"""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent


def official(use):
    with open(HERE / "reports.csv") as f:
        return {(r["report"], r["book"].rsplit("/", 1)[1]): r for r in csv.DictReader(f) if r["use"] == use}


def judge(answers, truth):
    rows = []
    for a in answers:
        t = truth[(a["report"], a["book"])]
        x = a["answer"]
        usable = "findings" in x
        n = usable and x["findings"] == int(t["findings"])
        near = lambda k, v: usable and abs(x[k] - float(v)) < 1  # noqa: B023, E731
        effect, recovery = near("monetary_effect", t["effect"]), near("recovery", t["recovery"])
        rows.append(
            {
                "report": a["report"],
                "book": a["book"],
                "model": a["model"],
                "programme": t["programme"],
                "findings": n,
                "effect": effect,
                "recovery": recovery,
                "amounts": effect and recovery,
                "right": n and effect and recovery,
                "passed": not a["failed"],
                "failed": a["failed"],
                "answer": x,
                "official": {"findings": int(t["findings"]), "effect": float(t["effect"]), "recovery": float(t["recovery"])},
                "seconds": a["seconds"],
            }
        )
    return rows


def share(rows, key):
    return sum(bool(r[key]) for r in rows) / len(rows) if rows else None


def summary(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["programme"]].append(r)
    passed = [r for r in rows if r["passed"]]
    return {
        "reports": len(rows), "findings": share(rows, "findings"), "effect": share(rows, "effect"), "recovery": share(rows, "recovery"), "amounts": share(rows, "amounts"), "right": share(rows, "right"),
        "passed": len(passed), "passed_share": len(passed) / len(rows), "passed_right": share(passed, "right"), "passed_findings": share(passed, "findings"),
        "programmes": {k: {"reports": len(v), "findings": share(v, "findings"), "amounts": share(v, "amounts"), "right": share(v, "right")} for k, v in sorted(groups.items())},
        "seconds": sum(r["seconds"] for r in rows) / len(rows),
    }  # fmt: skip


def load(folder):
    files = [Path(folder)] if Path(folder).is_file() else sorted(Path(folder).rglob("*.jsonl"))
    return [json.loads(line) for f in files for line in f.read_text().splitlines()]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--use", default="test")
    p.add_argument("--wrong", action="store_true")
    a = p.parse_args()
    rows = judge(load(a.folder), official(a.use))
    print(json.dumps(summary(rows), indent=1))
    if a.wrong:
        for r in rows:
            if not r["right"] or not r["passed"]:
                x = r["answer"]
                print(
                    r["report"],
                    r["programme"],
                    "| model",
                    x.get("findings"),
                    x.get("monetary_effect"),
                    x.get("recovery"),
                    "| official",
                    *r["official"].values(),
                    "| checks",
                    r["failed"],
                    "|",
                    x.get("columns"),
                    "|",
                    x.get("totals"),
                    "|",
                    x.get("proof"),
                )
