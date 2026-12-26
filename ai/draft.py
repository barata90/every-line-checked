"""Pilot 3: a small open language model writes the first draft of a question.

The model gets the facts of one case and writes three short parts: what was seen, why it matters, what is asked for.
Code checks every draft: no number and no code that is not in the facts, no accusing word, all three parts there.
A draft that fails is not shown to anybody. A draft that passes still goes to a person, who may change or drop it.

    python -m ai.draft --model granite-4.2-3b-Q4_K_M.gguf --use test --part 1 --of 2
    python -m ai.draft --score folder-with-drafts
"""

import argparse
import json
import re
import time
from pathlib import Path

HERE = Path(__file__).parent

RULES = """You write the first draft of a short, polite letter with a question. Write to the person who can answer it. Use only the facts you get.
Do not guess a reason. Do not accuse anybody. There may be a good explanation. Copy every number, date and code exactly as written.
Use plain words and full sentences. Answer with JSON only:
"seen": what the records show, with the code of the case and the amount, two to four sentences.
"why": what should be true, and that the records do not show it. One sentence. Never write what the case may indicate, suggest or mean.
"ask": what you ask for, one or two sentences."""

EXAMPLES = [  # invented cases, none of them from the test
    (
        "To: the supplier\nFacts:\n- Funding request R-AAAAAAAA, funding year 2019, supplier S-BBBBBB.\n- 2 invoice lines were paid although an equal line had been paid before: same request, same supplier, same date and same amount.\n- Total of the repeated lines: US$8,400.00.\n- The agreement pays US$4,200.00 for each month.\n- Paid for March 2020: US$8,400.00.\n- The last of these invoices arrived on 2 May 2020.\n- No record on file explains the second payment.\nWhat should be true: Payments are made once for each service delivered.\nWhat to ask for: Both invoices, and the supplier's bill for that month.",
        {
            "seen": "For funding request R-AAAAAAAA of funding year 2019, 2 invoice lines were paid although an equal line had been paid before. They add up to US$8,400.00. The agreement pays US$4,200.00 for each month, and US$8,400.00 was paid for March 2020. The last of these invoices arrived on 2 May 2020.",
            "why": "Each service should be paid once, and the records do not show why these lines were paid again.",
            "ask": "Please send us both invoices and your bill for that month.",
        },
    ),
    (
        "To: the head of purchasing\nFacts:\n- Purchase line 4000000001, item 00010, supplier vendorID_9999, kind of purchase: Office.\n- Value of the line: EUR 12,300.\n- The supplier's invoice is dated 3 May 2018.\n- The order was written on 20 June 2018, 48 days later, by account user_999.\nWhat should be true: Every purchase is approved before the supplier starts.\nWhat to ask for: The first request to the supplier, and who approved it.",
        {
            "seen": "Purchase line 4000000001, item 00010, from supplier vendorID_9999 has a value of EUR 12,300. The supplier's invoice is dated 3 May 2018. Account user_999 wrote the order on 20 June 2018, 48 days later.",
            "why": "Every purchase should be approved before the supplier starts, and the records do not show an earlier approval.",
            "ask": "Please send us the first request to the supplier, and tell us who approved it.",
        },
    ),
]
SHAPE = {"type": "object", "properties": {"seen": {"type": "string"}, "why": {"type": "string"}, "ask": {"type": "string"}}, "required": ["seen", "why", "ask"], "additionalProperties": False}
ACCUSING = re.compile(
    r"\b(fraud\w*|theft|thie\w+|st[eo]l\w*|illegal\w*|crim\w+|guilt\w*|mistak\w+|errors?|erroneous\w*|wrong\w*|violat\w+|misconduct|improper\w*|suspicious\w*|abus\w+|finding|findings|negligen\w+|irregular\w*|unauthori[sz]ed|overcharg\w*|false\w*|corrupt\w*)\b",
    re.I,
)

GUESSING = re.compile(r"\b(may indicate|might indicate|indicates?|suggests?|suggesting|implies|implying|appears? to|seems? to|possibl[ey]|probabl[ey]|likely|duplicate payments?|premature|suspect\w*)\b", re.I)


def ask(case):
    return f"To: {case['to']}\nFacts:\n" + "\n".join(f"- {f}" for f in case["facts"]) + f"\nWhat should be true: {case['goal']}\nWhat to ask for: {case['ask_for']}"


def numbers(text):
    """US$9,360 and US$9,360.00 are the same number."""
    return {re.sub(r"\.0+$", "", n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def codes(text):
    return set(re.findall(r"\b(?:[RSC]-[0-9A-Z]{6,8}|user_\d+|vendorID_\d+)\b", text))


def words(text):
    return {w for w in re.findall(r"[a-z]{4,}", text.lower())} - {"please", "send", "that", "this", "with", "what", "both", "from", "your", "also", "they", "were", "which", "have", "month"}


def check(draft, case):
    """The three limits, one by one, and one more reason to stop a draft: it guesses. Four empty lists mean that it may go to a person."""
    if not all(isinstance(draft.get(k), str) for k in ("seen", "why", "ask")):
        return {"numbers": [], "accuse": [], "missing": ["no usable answer"], "guesses": []}
    text, source = " ".join(draft[k] for k in ("seen", "why", "ask")), ask(case)
    missing = [k for k, least in (("seen", 12), ("why", 6), ("ask", 5)) if len(draft[k].split()) < least]
    if case["id"].split("_")[0] not in draft["seen"]:
        missing.append("the code of the case")
    if not words(draft["ask"]) & words(case["ask_for"]):
        missing.append("what is asked for")
    return {
        "numbers": sorted(numbers(text) - numbers(source)) + sorted(codes(text) - codes(source)),
        "accuse": sorted({m.lower() for m in ACCUSING.findall(text)}),
        "missing": missing,
        "guesses": sorted({m.lower() for m in GUESSING.findall(text)}),
    }


def score(folder):
    cases = {(c["kind"], c["id"]): c for c in json.loads((HERE / "cases.json").read_text())}
    files = [Path(folder)] if Path(folder).is_file() else sorted(Path(folder).rglob("*.jsonl"))
    rows = [json.loads(line) for f in files for line in f.read_text().splitlines()]
    out = []
    for r in rows:
        c = cases[(r["kind"], r["id"])]
        failed = check(r["draft"], c)
        out.append({"id": r["id"], "kind": r["kind"], "to": c["to"], "facts": c["facts"], "draft": r["draft"], "failed": failed, "passed": not any(failed.values()), "seconds": r["seconds"]})
    n = len(out)
    return {
        "drafts": n, "passed": sum(x["passed"] for x in out), "seconds": sum(x["seconds"] for x in out) / n,
        "limits": {"numbers": sum(bool(x["failed"]["numbers"]) for x in out) / n, "accuse": sum(bool(x["failed"]["accuse"]) for x in out) / n, "complete": sum(not x["failed"]["missing"] for x in out) / n}, "guessing": sum(bool(x["failed"]["guesses"]) for x in out) / n,
        "cases": out,
    }  # fmt: skip


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model")
    p.add_argument("--use", default="test")
    p.add_argument("--part", type=int, default=1)
    p.add_argument("--of", type=int, default=1)
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--score", type=Path, default=None)
    p.add_argument("--save", type=Path, default=None)
    a = p.parse_args()
    if a.score:
        s = score(a.score)
        if a.save:
            a.save.write_text(json.dumps(s, indent=1, ensure_ascii=False))
        print({k: v for k, v in s.items() if k != "cases"})
        for x in s["cases"]:
            if not x["passed"]:
                print(x["kind"], x["id"], x["failed"], x["draft"])
        return
    from llama_cpp import Llama

    llm = Llama(model_path=a.model, n_ctx=4096, n_threads=None, n_batch=512, verbose=False, seed=1)
    name = Path(a.model).stem
    todo = [c for c in json.loads((HERE / "cases.json").read_text()) if c["use"] == a.use][a.part - 1 :: a.of]
    with open(a.out or Path(f"draft-{name}-{a.use}-{a.part}.jsonl"), "w") as f:
        for c in todo:
            began = time.time()
            talk = [
                {"role": "system", "content": RULES},
                *(t for facts, letter in EXAMPLES for t in ({"role": "user", "content": facts}, {"role": "assistant", "content": json.dumps(letter)})),
                {"role": "user", "content": ask(c)},
            ]
            raw = llm.create_chat_completion(messages=talk, temperature=0, max_tokens=420, response_format={"type": "json_object", "schema": SHAPE})["choices"][0]["message"]["content"]
            try:
                draft = json.loads(raw)
            except json.JSONDecodeError:
                draft = {"raw": raw}
            f.write(json.dumps({"id": c["id"], "kind": c["kind"], "model": name, "draft": draft, "seconds": round(time.time() - began, 1)}, ensure_ascii=False) + "\n")
            f.flush()
            print(c["kind"], c["id"], check(draft, c), flush=True)


if __name__ == "__main__":
    main()
