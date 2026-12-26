"""Adds up the raw answers of the two language-model pilots. The answers stand in ai/answers, so anybody can count again.

python -m ai.summary          # writes data/ai/read.json and data/ai/draft.json
"""

import csv
import json
from collections import Counter, defaultdict

from audit.paths import DATA

from .draft import score
from .score_read import HERE, judge, official, summary

ANSWERS = HERE / "answers"
WHERE = {"machine": "A rented computer with 4 processor cores and no graphics card (GitHub Actions)", "sent_elsewhere": "Nothing. The model file was downloaded to that computer, and the documents were read there."}
MODEL = {"name": "Granite 4.2, 3 billion parameters", "maker": "IBM", "licence": "Apache 2.0", "size": "4 bits per parameter, a file of 2.2 GB", "url": "https://huggingface.co/ibm-granite/granite-4.2-3b-GGUF"}
OTHER = "Ministral 3, 3 billion parameters"


def answers(name):
    return [json.loads(line) for line in (ANSWERS / f"{name}.jsonl").read_text().splitlines()]


def table(name):
    with open(HERE / name) as f:
        return list(csv.DictReader(f))


def read():
    rows, tune = judge(answers("read-granite-test"), official("test")), official("tune")
    s = summary(rows)
    first = {(a["report"], a["book"]): a["answer"] for a in answers("read-granite-test")}
    again = answers("read-granite-test-other-order")
    same = [all(first[(a["report"], a["book"])].get(k) == a["answer"].get(k) for k in ("findings", "monetary_effect", "recovery")) for a in again]
    large = {k: v for k, v in s["programmes"].items() if v["reports"] >= 20}
    apart = table("reports-read.csv")
    known = {r["report"] for r in apart}
    miscounted = [r for r in rows if not r["findings"]]
    limits = {"findings": s["findings"], "amounts": s["amounts"], "passed": s["passed_right"], "worst_programme": min(v["findings"] for v in large.values()), "repeat": sum(same) / len(same)}
    choice = [{"model": m} | {k: summary(judge(answers(f), tune))[k] for k in ("reports", "findings", "amounts", "right")} for m, f in ((MODEL["name"], "read-granite-tune"), (OTHER, "read-ministral-tune"))]
    return {
        "ran": "2026-12-26", **WHERE, "model": MODEL, "choice": choice, "limits": limits, "summary": s,
        "fates": {"right and passed": sum(r["right"] and r["passed"] for r in rows), "wrong and stopped": sum(not r["right"] and not r["passed"] for r in rows), "right and stopped": sum(r["right"] and not r["passed"] for r in rows), "wrong and passed": sum(not r["right"] and r["passed"] for r in rows)},
        "repeated": len(same),
        # The nine reports with another number of findings were opened and read. In six of them the report itself says what the model says.
        "miscounted": {"all": len(miscounted), "no_answer": sum("findings" not in r["answer"] for r in miscounted), "report_agrees_with_model": sum(r["report"] in known and r["answer"]["findings"] == next(int(a["report_says"]) for a in apart if a["report"] == r["report"]) for r in miscounted if "findings" in r["answer"]), "list": apart},
        "sentence": f"It counts the findings right in {s['findings']:.0%} of {s['reports']} reports, but it copies a wrong amount in {round(100 * (1 - s['amounts']))} of 100. So it stays switched off.",
    }  # fmt: skip


def draft():
    s = score(ANSWERS / "draft-granite-test.jsonl")
    seen = {(r["kind"], r["case"]): r for r in table("drafts-read.csv")}
    kinds = defaultdict(Counter)
    for c in s["cases"]:
        r = seen[(c["kind"], c["id"])]
        c["read"] = {"verdict": r["verdict"], "reason": r["reason"]}
        kinds[c["kind"]][r["verdict"]] += 1
    bad = sum(k["change"] for k in kinds.values())
    s["read"] = {"change": bad, "fine": s["drafts"] - bad, "kinds": {k: {"drafts": sum(v.values()), "fine": v["fine"], "allowed": v["fine"] >= 0.9 * sum(v.values())} for k, v in kinds.items()}}
    ok = sum(k["allowed"] for k in s["read"]["kinds"].values())
    s["read"]["allowed_kinds"] = ok
    return {
        "ran": "2026-12-26", **WHERE, "model": MODEL, **s,
        "sentence": f"All {s['drafts']} drafts passed the checks. Then a second AI read every draft, and {bad} needed another sentence. So it may write {ok} of {len(kinds)} kinds of letters, and a person reads each one before it is sent.",
    }  # fmt: skip


def main():
    for name, make in (("read", read), ("draft", draft)):
        out = make()
        (DATA / "ai" / f"{name}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
        print(name, out["limits"], "|", out["sentence"])
    return


if __name__ == "__main__":
    main()
