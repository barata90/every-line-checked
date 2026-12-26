"""Pilot 2: a small open language model reads real audit reports.

It runs on the machine that holds the documents, so no report leaves the building. The model copies: the number of
findings, the words that prove it, the headings of the table, the amounts of the total row. Code then checks what it
copied. An answer that fails a check goes to a person.

    python -m ai.read --model granite-4.2-3b-Q4_K_M.gguf --use test --part 1 --of 12
"""

import argparse
import json
import random
import re
import time
from pathlib import Path

from .excerpts import excerpt, reports

RULES = """You copy facts from an excerpt of an audit report. Use only the excerpt. "|" separates the columns of a table. Answer with JSON only:
"findings": number of audit findings, 0 if the report says there are none. "Other matters" are not findings.
"proof": the words of the excerpt that say so, at most 20 words.
"columns": the headings of the money columns, from left to right.
"totals": the amounts of the total row, from left to right, exactly as written.
"monetary_effect": the total monetary effect as a plain number. Amounts in parentheses are negative.
"recovery": the total amount to recover as a plain number."""

EXAMPLES = json.loads((Path(__file__).parent / "examples.json").read_text())  # invented reports, none of them from the test

SHAPE = {
    "type": "object",
    "properties": {
        "findings": {"type": "integer"},
        "proof": {"type": "string", "maxLength": 150},
        "columns": {"type": "string", "maxLength": 140},
        "totals": {"type": "string", "maxLength": 90},
        "monetary_effect": {"type": "number"},
        "recovery": {"type": "number"},
    },
    "required": ["findings", "proof", "columns", "totals", "monetary_effect", "recovery"],
    "additionalProperties": False,
}


def talk(turn=0):
    turns = [{"role": "system", "content": RULES}]
    for e in EXAMPLES[turn:] + EXAMPLES[:turn]:
        turns += [{"role": "user", "content": "Excerpt:\n" + e["excerpt"]}, {"role": "assistant", "content": json.dumps(e["answer"])}]
    return turns


def amounts(text):
    """Every amount in a text as a number. Parentheses and a minus sign mean negative."""
    out = []
    for m in re.finditer(r"(\()?\s*(-)?\s*\$\s?(\()?(-)?([\d,]+(?:\.\d+)?)", text):
        try:
            v = float(m[5].replace(",", ""))
        except ValueError:
            continue
        out.append(-v if m[1] or m[2] or m[3] or m[4] else v)
    return out


def words(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def quoted(quote, text):
    """Is the quote in the report? Nine of ten words must stand there in the same order, close together.

    A model may drop "(Finding)" in the middle of a sentence. It may not make up a sentence."""
    q, t = words(quote).split(), words(text).split()
    if not q:
        return False
    for start in (i for i, w in enumerate(t) if w in q[:3]):
        at, seen = start, 0
        for w in q:
            try:
                at = t.index(w, at, start + len(q) + 12) + 1
                seen += 1
            except ValueError:
                pass
        if seen >= 0.9 * len(q):
            return True
    return False


def checks(answer, text):
    """What code can verify without knowing the right answer."""
    if "findings" not in answer:
        return ["no usable answer"]
    failed, known, totals = [], amounts(text), amounts(answer["totals"])
    if not quoted(answer["proof"], text):
        failed.append("the quote is not in the report")
    for name in ("monetary_effect", "recovery"):
        if answer[name] and not any(abs(answer[name] - k) < 1 for k in known):
            failed.append(f"the {name.replace('_', ' ')} is not in the report")
    if answer["findings"] == 0 and (answer["monetary_effect"] or answer["recovery"]):
        failed.append("money without a finding")
    if answer["recovery"] > max(answer["monetary_effect"], 0) + 1:
        failed.append("more to recover than the effect")
    if known and answer["findings"] and not any(abs(answer["monetary_effect"] - k) < 1 for k in totals or [answer["monetary_effect"]]):
        failed.append("the effect is not in the total row")
    if len({round(v) for v in totals if v and abs(v - answer["monetary_effect"]) >= 1}) > 2:  # the effect, one deduction and the recovery make three
        failed.append("the total row holds several amounts to choose from")
    return failed


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True)
    p.add_argument("--use", default="test")
    p.add_argument("--part", type=int, default=1)
    p.add_argument("--of", type=int, default=1)
    p.add_argument("--turn", type=int, default=0, help="show the examples in another order")
    p.add_argument("--only", type=int, default=0, help="read only this many reports, picked with a fixed seed")
    p.add_argument("--out", type=Path, default=None)
    a = p.parse_args()
    from llama_cpp import Llama

    llm = Llama(model_path=a.model, n_ctx=5120, n_threads=None, n_batch=512, verbose=False, seed=1)
    name = Path(a.model).stem
    out = a.out or Path(f"read-{name}-{a.use}-{a.part}.jsonl")
    todo = [r for r in reports() if r["use"] == a.use]
    if a.only:
        todo = random.Random(1).sample(todo, a.only)
    todo = todo[a.part - 1 :: a.of]
    with open(out, "w") as f:
        for r in todo:
            text, began = excerpt(r), time.time()
            reply = llm.create_chat_completion(messages=[*talk(a.turn), {"role": "user", "content": "Excerpt:\n" + text}], temperature=0, max_tokens=220, response_format={"type": "json_object", "schema": SHAPE})
            raw = reply["choices"][0]["message"]["content"]
            try:
                answer = json.loads(raw)
            except json.JSONDecodeError:
                answer = {"raw": raw}
            f.write(
                json.dumps(
                    {
                        "report": r["report"],
                        "book": r["book"].rsplit("/", 1)[1],
                        "model": name,
                        "turn": a.turn,
                        "answer": answer,
                        "failed": checks(answer, text),
                        "seconds": round(time.time() - began, 1),
                        "tokens": reply["usage"]["prompt_tokens"],
                        "length": len(text),
                    }
                )
                + "\n"
            )
            f.flush()
            print(r["report"], answer.get("findings"), answer.get("monetary_effect"), answer.get("recovery"), flush=True)


if __name__ == "__main__":
    main()
