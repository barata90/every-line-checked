"""Builds everything that is published, in the right order. Run it after `python -m audit.results`.

    python -m pages.build            numbers, documents and pages
    python -m pages.build --quick    only the pages, for a change of words

The pictures need a running server and are made separately: python -m pages.images
"""

import importlib
import subprocess
import sys
import time

from audit.paths import SITE

NUMBERS = ["ai.summary", "ai.verdict", "audit.review", "audit.actions", "audit.monthly", "audit.evidence", "nusabi.report", "powerbi.build"]
DOCUMENTS = ["reports.committee", "reports.workbook", "reports.briefing"]
PAGES = ["home", "tests_page", "review_page", "ai_page", "your_file", "plan_page", "training", "evidence_page", "nusabi_page", "skills", "downloads", "not_found"]


def run(name):
    start = time.time()
    subprocess.run([sys.executable, "-m", name], check=True, stdout=subprocess.DEVNULL)
    print(f"{name:24} {time.time() - start:5.1f} s", flush=True)


def main(quick=False):
    if not quick:
        for name in NUMBERS + ["pages.data"] + DOCUMENTS + ["reports.files", "pages.data"]:  # the letters need the data of the review desk, and the fingerprints need the documents
            run(name)
    for name in PAGES:
        importlib.import_module(f"pages.{name}").main()
    subprocess.run(["npm", "run", "--silent", "build"], cwd=SITE.parent, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"{len(PAGES)} pages")


if __name__ == "__main__":
    main("--quick" in sys.argv)
