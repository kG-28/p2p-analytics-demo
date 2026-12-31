"""Export an AI-assisted synthetic P2P review queue as CSV (no payment actions)."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import sys
from contextlib import closing
from typing import TextIO

from demo import DEFAULT_AS_OF, build_demo, date_arg, extract_report

# Illustrative routing only: actual organizations have their own roles and policies.
GUIDANCE = {
    "missing_po": ("Purchasing / AP", "Verify PO reference and authorized non-PO policy"),
    "supplier_mismatch": ("Purchasing / supplier master team", "Verify approved supplier and order reference"),
    "no_receipt": ("Receiving / AP", "Check goods receipt record and delivery evidence"),
    "over_ordered": ("Purchasing / AP", "Compare approved quantities and cumulative invoice claims"),
    "over_received": ("Receiving / AP", "Compare received quantities and cumulative invoice claims"),
    "price_mismatch": ("Purchasing / AP", "Compare agreed unit price with invoice and PO"),
}
FIELDS = (
    "snapshot_date", "invoice_id", "invoice_line_no", "supplier", "po_id",
    "po_line_no", "invoice_date", "age_days", "primary_status", "all_flags",
    "invoice_value_cents", "currency", "suggested_review_teams", "checks",
    "review_status",
)


def make_queue(report: dict) -> list[dict]:
    """Create one row per flagged invoice line; rank by gross line value then age."""
    cutoff = dt.date.fromisoformat(report["as_of"])
    result = []
    for row in report["exceptions"]:
        guides = [GUIDANCE[flag] for flag in row["flags"]]
        age = (cutoff - dt.date.fromisoformat(row["invoice_date"])).days
        result.append({
            "snapshot_date": report["as_of"],
            **{k: row[k] for k in ("invoice_id", "invoice_line_no", "supplier",
                                  "po_id", "po_line_no", "invoice_date",
                                  "primary_status", "invoice_value_cents")},
            "age_days": age,
            "all_flags": "; ".join(row["flags"]),
            "currency": report["currency"],
            "suggested_review_teams": "; ".join(dict.fromkeys(t for t, _ in guides)),
            "checks": "; ".join(check for _, check in guides),
            "review_status": "REVIEW_REQUIRED",
        })
    return sorted(result, key=lambda r: (-r["invoice_value_cents"], -r["age_days"],
                                        r["invoice_id"], r["invoice_line_no"]))


def write_csv(queue: list[dict], out: TextIO) -> None:
    writer = csv.DictWriter(out, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(queue)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=date_arg, default=DEFAULT_AS_OF)
    args = parser.parse_args()
    with closing(build_demo(args.as_of)) as conn:
        queue = make_queue(extract_report(conn))
    write_csv(queue, sys.stdout)


if __name__ == "__main__":
    main()
