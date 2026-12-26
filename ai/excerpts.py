"""The audit reports that the model reads.

The administrator of the fund publishes its audit reports in books of 10 to 420 pages. Every book opens with a table that
gives, for each report, the number of findings, the monetary effect and the amount to recover. That table is the answer
sheet: reports.csv holds it, with the pages of the report. This file cuts out the passage with the results.

    python -m ai.excerpts          # needs pdftotext (poppler)
"""

import csv
import json
import re
import subprocess
from pathlib import Path

from audit.fetch import get
from audit.paths import CACHE

HERE = Path(__file__).parent
BOOKS = CACHE / "books"
START = re.compile(
    r"(?is)(based\s+on\s+(?:the|our)\s+(?:audit|test|testing|examination)?\s*(?:test\s+)?(?:work|procedures|testing)\s*(?:we\s+)?performed"
    r"|our\s+(?:audit|examination|performance\s+audit|testing)\s+(?:disclosed|identified|did\s+not\s+disclose|found)"
    r"|(?:audit|testing)\s+(?:disclosed|identified)\s+\w+\s+(?:\(\d+\)\s+)?(?:detailed\s+)?(?:audit\s+)?finding)"
)
STOP = re.compile(r"(?im)^\s*(?:purpose\b.{0,70}|background\b.{0,40}|detailed\s+audit\s+findings?\b.{0,60}|objectives?,.{0,60}|procedures?\s+performed.{0,20}|audit\s+objective.{0,40})\s*$")
STANDARD = re.compile(
    r"(?is)(USAC may have omitted certain information.*?requesting third party\.|Certain information may have been omitted.*?upon request\.|This report is intended solely for the use of.*?(?:upon request|third party)\.)"
)
FURNITURE = re.compile(r"(?m)^\s*(?:.*Page \d+ of \d+|Available [Ff]or [Pp]ublic [Uu]se|USAC Audit No\..*|Briefing book excludes.*)\s*$")
CLOSING = re.compile(r"(?is)We appreciate the cooperation.*?(?=\n\s*(?:AUDIT RESULTS|Audit Results))")


def reports():
    with open(HERE / "reports.csv", newline="", encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r.update({k: int(r[k]) for k in ("first_page", "last_page", "findings")} | {k: float(r[k]) for k in ("support", "effect", "recovery")})
    return rows


def pages(url):
    name = url.rsplit("/", 1)[1]
    text = BOOKS / (name + ".txt")
    if not text.exists():
        BOOKS.mkdir(parents=True, exist_ok=True)
        get(url, BOOKS / name)
        subprocess.run(["pdftotext", "-layout", BOOKS / name, text], check=True)
    return text.read_text(encoding="utf8", errors="ignore").split("\f")


def excerpt(r):
    text = "\n".join(line for line in "\n".join(pages(r["book"])[r["first_page"] - 1 : r["last_page"]]).split("\n") if not re.search(r"\.{6,}", line))
    found = START.search(text)
    part = text[max(0, text.rfind("\n", 0, found.start())) :]
    ends = [m.start() for m in STOP.finditer(part) if m.start() > 900]
    part = FURNITURE.sub("", STANDARD.sub("", part[: min(ends[0] if ends else 16000, 16000)]))
    part = re.sub(r"(?m)^[ \t]+", "", part)
    part = re.sub(r"[ \t]+", " ", re.sub(r"[ \t]{3,}", " | ", part))  # keeps the columns of a table apart
    return CLOSING.sub("", re.sub(r"\n\s*\n+", "\n", part).strip()[:7000])


if __name__ == "__main__":
    out = CACHE / "excerpts.jsonl"
    with open(out, "w") as f:
        for r in reports():
            f.write(json.dumps(r | {"text": excerpt(r)}) + "\n")
    print(out)
