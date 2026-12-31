"""Regression checks for exception triage/export."""
import csv
import io
import subprocess
import sys
import unittest
from contextlib import closing
from pathlib import Path

from demo import build_demo, extract_report
from review_queue import FIELDS, make_queue, write_csv

ROOT = Path(__file__).resolve().parent


def report(as_of="2026-12-27"):
    with closing(build_demo(as_of)) as conn:
        return extract_report(conn)


class ReviewTests(unittest.TestCase):
    def test_queue_reconciles_and_preserves_grain(self):
        data = report()
        queue = make_queue(data)
        self.assertEqual(len(queue), data["kpis"]["exception_lines"])
        self.assertEqual(len({(r["invoice_id"], r["invoice_line_no"]) for r in queue}), len(queue))
        self.assertEqual(sum(r["invoice_value_cents"] for r in queue), data["kpis"]["exception_value_cents"])

    def test_order_and_age(self):
        queue = make_queue(report())
        self.assertEqual([r["invoice_value_cents"] for r in queue],
                         sorted([r["invoice_value_cents"] for r in queue], reverse=True))
        self.assertEqual({r["invoice_id"]: r["age_days"] for r in queue}["INV-03"], 13)
        self.assertTrue(all(r["review_status"] == "REVIEW_REQUIRED" for r in queue))

    def test_multiple_flags_remain_visible(self):
        row = next(r for r in make_queue(report()) if r["invoice_id"] == "INV-07")
        self.assertEqual(row["all_flags"], "over_ordered; over_received; price_mismatch")
        self.assertIn("Compare agreed unit price", row["checks"])
        self.assertIn("Compare received quantities", row["checks"])

    def test_snapshot_reevaluates_exceptions(self):
        rows = {r["invoice_id"]: r for r in make_queue(report("2026-12-29"))}
        self.assertNotIn("INV-03", rows)
        self.assertEqual(rows["INV-11"]["primary_status"], "NO_RECEIPT")

    def test_empty_snapshot_still_exports_header(self):
        output = io.StringIO()
        write_csv(make_queue(report("2026-11-01")), output)
        self.assertEqual(list(csv.reader(io.StringIO(output.getvalue()))), [list(FIELDS)])

    def test_real_cli(self):
        result = subprocess.run([sys.executable, "-B", str(ROOT/"review_queue.py")],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = list(csv.DictReader(io.StringIO(result.stdout)))
        self.assertEqual(len(rows), 6)
        self.assertEqual(sum(int(r["invoice_value_cents"]) for r in rows), 44600)


if __name__ == "__main__":
    unittest.main()
