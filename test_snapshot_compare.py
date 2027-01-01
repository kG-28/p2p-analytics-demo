import json
import subprocess
import sys
import unittest
from contextlib import closing
from pathlib import Path

from demo import build_demo, extract_report
from snapshot_compare import compare


def report(date):
    with closing(build_demo(date)) as conn:
        return extract_report(conn)


class SnapshotCompareTest(unittest.TestCase):
    def setUp(self):
        self.before = report("2026-12-27")
        self.after = report("2026-12-29")
        self.result = compare(self.before, self.after)
        self.rows = {r["invoice_id"]: r for r in self.result["changes"]}

    def test_late_receipt_clears_quantity_flag(self):
        row = self.rows["INV-03"]
        self.assertEqual(row["state"], "NO_LONGER_FLAGGED")
        self.assertIn("over_received", row["prior_flags"])
        self.assertEqual(row["current_flags"], [])

    def test_later_invoice_is_newly_flagged(self):
        self.assertEqual(self.rows["INV-11"]["state"], "NEWLY_FLAGGED")
        self.assertIn("no_receipt", self.rows["INV-11"]["current_flags"])

    def test_unchanged_price_mismatch(self):
        self.assertEqual(self.rows["INV-04"]["state"], "STILL_FLAGGED")
        self.assertEqual(self.rows["INV-04"]["current_flags"], ["price_mismatch"])

    def test_no_duplicate_line_keys_and_reconciled_values(self):
        changes = self.result["changes"]
        self.assertEqual(len({(r["invoice_id"], r["invoice_line_no"]) for r in changes}), len(changes))
        self.assertEqual(sum(r["prior_flagged_value_cents"] for r in changes),
                         self.before["kpis"]["exception_value_cents"])
        self.assertEqual(sum(r["current_flagged_value_cents"] for r in changes),
                         self.after["kpis"]["exception_value_cents"])

    def test_early_empty_snapshot(self):
        res = compare(report("2026-11-01"), self.before)
        self.assertEqual(res["before_exception_lines"], 0)
        self.assertTrue(all(row["state"] == "NEWLY_FLAGGED" for row in res["changes"]))

    def test_reversed_dates_rejected(self):
        with self.assertRaises(ValueError):
            compare(self.after, self.before)

    def test_cli_json(self):
        cmd = [sys.executable, str(Path(__file__).with_name("snapshot_compare.py"))]
        raw = subprocess.check_output(cmd, text=True)
        self.assertEqual(json.loads(raw), self.result)


if __name__ == "__main__":
    unittest.main()
