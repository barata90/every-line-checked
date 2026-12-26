"""Compares what each pilot reached with the limits that were written down before its test.

    python -m ai.verdict

One missed limit is enough: the pilot is not approved. A pilot without results is marked as not run.
"""

import json
from pathlib import Path

from audit.paths import DATA

HERE = Path(__file__).parent


def rank_values(r):
    model, largest = r["ways"]["model"], r["ways"]["largest"]
    return {
        "money_found": model["money_found"],
        "against_largest": model["lines_found"] / largest["lines_found"],
        "worst_month": min(m["money_found"] for m in model["months"]),
        "fair": max(g["against_average"] for g in r["fair"]["model"]["groups"] if g["by"] == "customer_type"),
    }


def read_values(r):
    return r["limits"]


def draft_values(r):
    return r["limits"]


VALUES = {"rank": rank_values, "read": read_values, "draft": draft_values}


def verdicts():
    limits, out = json.loads((HERE / "limits.json").read_text()), {}
    for key, values in VALUES.items():
        f = DATA / "ai" / f"{key}.json"
        got = values(json.loads(f.read_text())) if f.exists() else {}
        rows = []
        for x in limits[key]["limits"]:
            v = got.get(x["id"])
            passed = None if v is None else (v >= x["at_least"] if "at_least" in x else v <= x["at_most"])
            rows.append(x | {"value": v, "passed": passed})
        out[key] = {"name": limits[key]["name"], "limits": rows, "run": bool(got), "approved": bool(got) and all(r["passed"] for r in rows)}
    # A limit can be met and still not be enough. Reading every draft showed two kinds of letters that no check had stopped.
    if out["draft"]["approved"]:
        kinds = json.loads((DATA / "ai" / "draft.json").read_text())["read"]["kinds"]
        out["draft"] |= {"allowed": [k for k, v in kinds.items() if v["allowed"]], "not_allowed": [k for k, v in kinds.items() if not v["allowed"]]}
    return out


def main():
    out = verdicts()
    (DATA / "ai" / "verdicts.json").write_text(json.dumps(out, indent=1))
    for v in out.values():
        print(v["name"], "| approved" if v["approved"] else "| not approved" if v["run"] else "| not run")
        for x in v["limits"]:
            print("   ", x["id"], x["value"], "limit", x.get("at_least", x.get("at_most")), x["passed"])


if __name__ == "__main__":
    main()
