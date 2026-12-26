"""Where things live."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path(os.environ.get("AUDIT_CACHE", ROOT / "cache"))  # raw files and the warehouse, never committed
WAREHOUSE = CACHE / "warehouse.duckdb"
SQL = ROOT / "sql"
DATA = ROOT / "data"  # small published results
SITE = ROOT / "site" / "public"
EVIDENCE = SITE / "evidence"  # the coded lines that the browser reads
