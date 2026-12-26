"""Fetch the open files and prove that nothing is missing.

Before the first page is read, the server is asked for its own row count and its own sum. After the last page both
are worked out again from the files on disk. If they differ, the run stops: an incomplete file is not tested.

    python -m audit.fetch            # everything, about 20 minutes and 1.5 GB
    python -m audit.fetch invoices
"""

import csv
import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from decimal import Decimal

from .paths import CACHE

csv.field_size_limit(10**9)
SOCRATA = "https://opendata.usac.org/resource"
TABLES = {
    "invoices": {
        "id": "jpiu-tj8h",
        "page": 250_000,
        "sum": "approved_inv_line_amt",
        "where": "",
        "columns": "invoice_id,invoice_type,inv_service_provider_id_number_spin,inv_service_provider_name,inv_received_date,inv_line_num,inv_line_item_status,"
        "funding_year,form_471_app_num,funding_request_number,service_type,chosen_category_of_service,invoice_delivery_deadline_dt,billed_entity_number,"
        "billed_entity_name,applicant_type,billed_entity_state,bill_frequency,customer_billed_dt,shipping_date_to_customer,inv_tot_undiscounted_amt,"
        "discount_rate,requested_inv_line_amt,approved_inv_line_amt,inv_line_completion_date,reimb_request_decision_codes,reimb_request_decision_descrip_plain",
    },
    "agreements": {
        "id": "qdmp-ygft",
        "page": 200_000,
        "sum": "total_authorized_disbursement",
        "where": "form_version='Current'",
        "columns": "application_number,funding_year,state,ben,funding_request_number,form_471_frn_status_name,form_471_service_type_name,contract_type_name,"
        "bid_count,epc_organization_id,service_start_date,contract_expiration_date,total_monthly_recurring_eligible_costs,months_of_service,"
        "total_pre_discount_eligible_recurring_costs,total_pre_discount_eligible_one_time_costs,total_pre_discount_costs,dis_pct,"
        "funding_commitment_request,actual_start_date,last_date_to_invoice,fcdl_letter_date,invoicing_mode,total_authorized_disbursement,"
        "organization_entity_type_name,award_date",
    },
}
PURCHASES = "https://data.4tu.nl/file/35ed7122-966a-484e-a0e1-749b64e3366d/864493d1-3a58-47f6-ad6f-27f95f995828"
PURCHASES_MD5 = "4eb909242351193a61e1c15b9c3cc814"  # the publisher's own checksum


def get(url, dest=None, tries=5):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "every-line-checked"}), timeout=900) as r:
                if dest is None:
                    return r.read()
                with open(dest, "wb") as f:
                    while chunk := r.read(1 << 20):
                        f.write(chunk)
                return None
        except OSError:
            if i == tries - 1:
                raise
            time.sleep(5 * (i + 1))


def table(name):
    t, folder = TABLES[name], CACHE / name
    folder.mkdir(parents=True, exist_ok=True)
    q = urllib.parse.quote
    where = f"&$where={q(t['where'])}" if t["where"] else ""
    server = json.loads(get(f"{SOCRATA}/{t['id']}.json?$select={q(f'count(*) as n, sum({t["sum"]}) as s')}{where}"))[0]
    want, rows, total, files, page = int(server["n"]), 0, Decimal(0), [], 0
    print(name, "the publisher counts", want, "rows and", server["s"])
    for old in folder.glob("part_*.csv"):
        old.unlink()
    while rows < want:
        dest = folder / f"part_{page:03d}.csv"
        get(f"{SOCRATA}/{t['id']}.csv?$select={q(t['columns'])}&$order={q(':id')}&$limit={t['page']}&$offset={page * t['page']}{where}", dest)
        got = 0
        with open(dest, newline="", encoding="utf8") as f:
            for r in csv.DictReader(f):
                got += 1
                total += Decimal(r[t["sum"]] or 0)
        rows, page = rows + got, page + 1
        files.append({"file": dest.name, "rows": got, "sha256": sha(dest)})
        print(" ", dest.name, got)
        if not got:
            break
    ok = rows == want and abs(total - Decimal(server["s"])) < Decimal("0.01")
    (folder / "control.json").write_text(
        json.dumps({"table": t["id"], "fetched": datetime.now(UTC).isoformat(timespec="seconds"), "server_rows": want, "server_sum": server["s"], "rows": rows, "sum": str(total), "ok": ok, "files": files}, indent=1)
    )
    if not ok:
        raise SystemExit(f"{name}: {rows} rows and {total} on disk, {want} rows and {server['s']} at the publisher. Nothing is tested on an incomplete file.")


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def purchases():
    folder = CACHE / "purchases"
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / "BPI_Challenge_2019.xes"
    if not dest.exists():
        get(PURCHASES, dest)
    with open(dest, "rb") as f:
        if hashlib.file_digest(f, "md5").hexdigest() != PURCHASES_MD5:
            raise SystemExit("purchases: the file differs from the one the publisher describes")


if __name__ == "__main__":
    for part in sys.argv[1:] or ["invoices", "agreements", "purchases"]:
        purchases() if part == "purchases" else table(part)
