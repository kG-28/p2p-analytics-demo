"""Original AI-assisted synthetic procure-to-pay analytics learning demo."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_AS_OF = "2026-12-27"
FLAGS = (
    "missing_po", "supplier_mismatch", "no_receipt", "over_ordered",
    "over_received", "price_mismatch",
)

# Fictional coded suppliers and items; no contact, address, or actual PO data.
PO_LINES = [
    ("PO-001", 1, "SUP-A", "Widget A", "2026-12-01", "2026-12-10", 10, 1000),
    ("PO-001", 2, "SUP-A", "Widget B", "2026-12-01", "2026-12-10", 5, 2000),
    ("PO-002", 1, "SUP-B", "Cable", "2026-12-03", "2026-12-15", 8, 750),
    ("PO-003", 1, "SUP-C", "Module", "2026-12-04", "2026-12-18", 12, 1250),
    ("PO-004", 1, "SUP-A", "Bracket", "2026-12-05", "2026-12-20", 7, 500),
    ("PO-005", 1, "SUP-D", "Housing", "2026-12-06", "2026-12-25", 6, 3000),
    ("PO-006", 1, "SUP-B", "Fastener", "2026-12-07", "2026-12-30", 20, 250),
    ("PO-007", 1, "SUP-D", "Gasket", "2026-12-09", "2026-12-20", 10, 900),
    ("PO-008", 1, "SUP-E", "Connector", "2026-12-10", "2026-12-31", 4, 1500),
]
RECEIPTS = [
    ("GR-01", "PO-001", 1, "2026-12-08", 4),
    ("GR-02", "PO-001", 1, "2026-12-09", 6),
    ("GR-03", "PO-001", 2, "2026-12-08", 5),
    ("GR-04", "PO-002", 1, "2026-12-12", 5),
    ("GR-05", "PO-002", 1, "2026-12-29", 3),  # after default report date
    ("GR-06", "PO-003", 1, "2026-12-16", 12),
    ("GR-07", "PO-005", 1, "2026-12-21", 6),
    ("GR-08", "PO-006", 1, "2026-12-23", 10),
    ("GR-09", "PO-007", 1, "2026-12-19", 10),
]
INVOICES = [
    ("INV-01", 1, "SUP-A", "PO-001", 1, "2026-12-10", 4, 1000),
    ("INV-01", 2, "SUP-A", "PO-001", 2, "2026-12-10", 5, 2000),
    ("INV-02", 1, "SUP-A", "PO-001", 1, "2026-12-11", 6, 1000),
    ("INV-03", 1, "SUP-B", "PO-002", 1, "2026-12-14", 6, 750),
    ("INV-04", 1, "SUP-C", "PO-003", 1, "2026-12-17", 12, 1300),
    ("INV-05", 1, "SUP-A", "PO-004", 1, "2026-12-18", 7, 500),
    ("INV-06", 1, "SUP-D", "PO-005", 1, "2026-12-22", 4, 3000),
    ("INV-07", 1, "SUP-D", "PO-005", 1, "2026-12-23", 3, 3200),
    ("INV-08", 1, "SUP-B", "PO-006", 1, "2026-12-24", 10, 250),
    ("INV-09", 1, "SUP-X", "PO-007", 1, "2026-12-25", 10, 900),
    ("INV-10", 1, "SUP-Y", "PO-999", 1, "2026-12-26", 2, 1200),
    ("INV-11", 1, "SUP-E", "PO-008", 1, "2026-12-29", 4, 1500), # omitted at default cutoff
]


def date_arg(value: str) -> str:
    """Reject invalid dates or non-canonical formats; SQL compares ISO dates."""
    try:
        canonical = dt.date.fromisoformat(value).isoformat()
        if canonical != value:
            raise ValueError
    except ValueError as exc:
        raise argparse.ArgumentTypeError("use YYYY-MM-DD") from exc
    return value


def build_demo(as_of: str = DEFAULT_AS_OF) -> sqlite3.Connection:
    as_of = date_arg(as_of)
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
        conn.executemany("INSERT INTO po_lines VALUES (?,?,?,?,?,?,?,?)", PO_LINES)
        conn.executemany("INSERT INTO receipts VALUES (?,?,?,?,?)", RECEIPTS)
        conn.executemany("INSERT INTO invoice_lines VALUES (?,?,?,?,?,?,?,?)", INVOICES)
        conn.execute("CREATE TEMP TABLE report_cutoff(as_of TEXT NOT NULL)")
        conn.execute("INSERT INTO report_cutoff VALUES (?)", (as_of,))
        conn.executescript((ROOT / "analysis.sql").read_text(encoding="utf-8"))
        return conn
    except Exception:
        conn.close()
        raise


def extract_report(conn: sqlite3.Connection) -> dict:
    one = lambda sql: dict(conn.execute(sql).fetchone())
    rows = lambda sql: [dict(row) for row in conn.execute(sql)]
    kpis = one("SELECT * FROM invoice_kpis")
    kpis["match_rate_pct"] = (
        round(100 * kpis["matched_lines"] / kpis["invoice_lines"], 2)
        if kpis["invoice_lines"] else None
    )
    exceptions = rows(
        "SELECT invoice_id,invoice_line_no,supplier,po_id,po_line_no,"
        "invoice_date,invoiced_qty,cumulative_invoiced_qty,ordered_qty,received_qty,"
        "unit_price_cents,po_price_cents,invoice_value_cents,primary_status,"
        + ",".join(FLAGS) +
        " FROM matching_results WHERE primary_status<>'MATCH' ORDER BY invoice_date,invoice_id,invoice_line_no"
    )
    for row in exceptions:
        row["flags"] = [flag for flag in FLAGS if row.pop(flag)]
    return {
        "as_of": one("SELECT as_of FROM report_cutoff")["as_of"],
        "currency": "EUR",
        "data_source": "deterministic synthetic demo data",
        "kpis": kpis,
        "exceptions": exceptions,
        "suppliers": rows("SELECT * FROM supplier_kpis ORDER BY exception_value_cents DESC,supplier"),
        "open_po_lines": rows("SELECT * FROM open_po_lines ORDER BY expected_date,po_id,line_no"),
    }


def euro(cents: int) -> str:
    return f"EUR {cents // 100:,}.{cents % 100:02d}"


def render_text(report: dict) -> str:
    k = report["kpis"]
    rate = "n/a" if k["match_rate_pct"] is None else f'{k["match_rate_pct"]:.2f}%'
    output = [
        f'PROCURE-TO-PAY | as of {report["as_of"]} | synthetic data',
        f'Invoice lines: {k["invoice_lines"]} | matched: {k["matched_lines"]} | exceptions: {k["exception_lines"]} ({rate} matched)',
        f'Total invoiced value: {euro(k["invoice_value_cents"])} | exception-line value: {euro(k["exception_value_cents"])}',
        "", "EXCEPTION QUEUE (review, not payment decisions)",
    ]
    for row in report["exceptions"]:
        output.append(
            f'{row["invoice_id"]}/{row["invoice_line_no"]} {row["po_id"]}/{row["po_line_no"]} '
            f'{row["primary_status"]}: {", ".join(row["flags"])} | {euro(row["invoice_value_cents"])}'
        )
    if not report["exceptions"]:
        output.append("None")
    output += ["", "SUPPLIER SUMMARY"]
    for row in report["suppliers"]:
        output.append(
            f'{row["supplier"]}: {row["exception_lines"]}/{row["invoice_lines"]} exception lines | '
            f'{euro(row["exception_value_cents"])} exception-line value'
        )
    output += ["", "OPEN PO LINES (receipt backlog)"]
    for row in report["open_po_lines"]:
        label = "overdue" if row["overdue"] else "not due"
        output.append(
            f'{row["po_id"]}/{row["line_no"]} {row["item"]}: {row["remaining_qty"]} units outstanding, '
            f'{euro(row["outstanding_order_value_cents"])} | {label}'
        )
    if not report["open_po_lines"]:
        output.append("None")
    return "\n".join(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", default=DEFAULT_AS_OF, type=date_arg,
                        help="include source rows recorded on or before YYYY-MM-DD")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()
    with closing(build_demo(args.as_of)) as conn:
        report = extract_report(conn)
    print(json.dumps(report, indent=2) if args.format == "json" else render_text(report))


if __name__ == "__main__":
    main()
