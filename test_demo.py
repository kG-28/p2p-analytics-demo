"""Regression tests for the SQL and the real CLI boundary."""
import json
import subprocess
import sys
import unittest
from contextlib import closing
from pathlib import Path

from demo import build_demo, extract_report, euro

ROOT = Path(__file__).resolve().parent


class MatchingTests(unittest.TestCase):
    def setUp(self):
        self.conn = build_demo()
        self.addCleanup(self.conn.close)
        self.report = extract_report(self.conn)

    def status(self, invoice_id, line=1):
        return self.conn.execute(
            "SELECT * FROM matching_results WHERE invoice_id=? AND invoice_line_no=?",
            (invoice_id, line),
        ).fetchone()

    def test_totals_no_receipt_invoice_join_fanout(self):
        """Two receipts × two billing claims must not inflate cost or line count."""
        self.assertEqual(self.report["kpis"], {
            "invoice_lines": 11, "matched_lines": 5, "exception_lines": 6,
            "invoice_value_cents": 79100, "exception_value_cents": 44600,
            "match_rate_pct": 45.45,
        })
        first, second = self.status("INV-01"), self.status("INV-02")
        self.assertEqual((first["received_qty"], second["received_qty"]), (10, 10))
        self.assertEqual((first["cumulative_invoiced_qty"], second["cumulative_invoiced_qty"]), (4, 10))
        self.assertEqual((first["primary_status"], second["primary_status"]), ("MATCH", "MATCH"))

    def test_po_grain_is_composite(self):
        row = self.status("INV-01", 2)
        self.assertEqual((row["ordered_qty"], row["received_qty"], row["po_price_cents"]), (5, 5, 2000))

    def test_primary_status_and_all_flags(self):
        rows = {i["invoice_id"]: i for i in self.report["exceptions"]}
        self.assertEqual({k: v["primary_status"] for k, v in rows.items()}, {
            "INV-03": "OVER_RECEIVED", "INV-04": "PRICE_MISMATCH",
            "INV-05": "NO_RECEIPT", "INV-07": "OVER_ORDERED",
            "INV-09": "SUPPLIER_MISMATCH", "INV-10": "MISSING_PO",
        })
        self.assertEqual(rows["INV-07"]["flags"], ["over_ordered", "over_received", "price_mismatch"])
        self.assertEqual(rows["INV-05"]["flags"], ["no_receipt", "over_received"])
        self.assertIsNone(rows["INV-10"]["ordered_qty"])

    def test_split_invoice_cumulative_overbilling(self):
        self.assertEqual(self.status("INV-06")["primary_status"], "MATCH")
        second = self.status("INV-07")
        self.assertEqual((second["invoiced_qty"], second["cumulative_invoiced_qty"], second["ordered_qty"]), (3, 7, 6))
        self.assertEqual(second["primary_status"], "OVER_ORDERED")

    def test_cutoff_excludes_later_events_and_reassesses_at_next_snapshot(self):
        self.assertIsNone(self.status("INV-11"))
        self.assertEqual(self.status("INV-03")["received_qty"], 5)
        with closing(build_demo("2026-12-29")) as later:
            self.assertEqual(later.execute("SELECT primary_status FROM matching_results WHERE invoice_id='INV-03'").fetchone()[0], "MATCH")
            self.assertEqual(later.execute("SELECT primary_status FROM matching_results WHERE invoice_id='INV-11'").fetchone()[0], "NO_RECEIPT")

    def test_supplier_rollup_reconciles(self):
        self.assertEqual(sum(r["invoice_value_cents"] for r in self.report["suppliers"]), 79100)
        self.assertEqual(sum(r["exception_value_cents"] for r in self.report["suppliers"]), 44600)
        self.assertEqual(sum(r["exception_lines"] for r in self.report["suppliers"]), 6)

    def test_open_po_line_value_and_overdue_logic(self):
        rows = {(r["po_id"], r["line_no"]):r for r in self.report["open_po_lines"]}
        self.assertEqual(set(rows), {("PO-002", 1),("PO-004", 1),("PO-006", 1),("PO-008", 1)})
        self.assertEqual(rows[("PO-002", 1)]["outstanding_order_value_cents"], 2250)
        self.assertEqual(rows[("PO-002", 1)]["overdue"], 1)
        self.assertEqual(rows[("PO-006", 1)]["overdue"], 0)

    def test_empty_date_is_not_an_invented_perfect_match_rate(self):
        with closing(build_demo("2026-11-01")) as empty:
            result = extract_report(empty)
            self.assertEqual(result["kpis"]["invoice_lines"], 0)
            self.assertEqual(result["kpis"]["invoice_value_cents"], 0)
            self.assertIsNone(result["kpis"]["match_rate_pct"])
            self.assertEqual(result["exceptions"], [])
            self.assertEqual(result["open_po_lines"], [])

    def test_integer_currency_format(self):
        self.assertEqual(euro(750), "EUR 7.50")
        self.assertEqual(euro(123456), "EUR 1,234.56")


class CLITests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-B", str(ROOT / "demo.py"), *args],
                              capture_output=True, text=True)

    def test_json_cli_actual_entrypoint(self):
        result = self.run_cli("--format","json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["kpis"]["exception_lines"], 6)
        self.assertEqual(report["data_source"], "deterministic synthetic demo data")

    def test_text_and_date_cli(self):
        result = self.run_cli("--as-of","2026-11-01")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("n/a matched", result.stdout)
        self.assertIn("None", result.stdout)
        invalid = self.run_cli("--as-of","2026-02-30")
        self.assertNotEqual(invalid.returncode, 0)
        self.assertIn("use YYYY-MM-DD", invalid.stderr)


if __name__ == "__main__":
    unittest.main()
