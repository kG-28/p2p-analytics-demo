import copy
import tempfile
import subprocess
import sys
import unittest
from contextlib import closing
from pathlib import Path

from dashboard import render_dashboard
from demo import build_demo, extract_report


class DashboardTests(unittest.TestCase):
    def report(self, date="2026-12-27"):
        with closing(build_demo(date)) as conn:
            return extract_report(conn)

    def test_reconciles_default_totals_and_labels(self):
        page = render_dashboard(self.report())
        for expected in ("EUR 446.00", "45.45%", "INV-07/1", "2 overdue line(s)", "not a loss"):
            self.assertIn(expected, page)

    def test_multi_reason_counts(self):
        page = render_dashboard(self.report())
        self.assertIn('value="3">3</meter>', page)
        self.assertIn("must not be summed", page)

    def test_later_cutoff(self):
        page = render_dashboard(self.report("2026-12-29"))
        self.assertIn("EUR 461.00", page)
        self.assertIn("INV-11/1", page)
        self.assertNotIn("INV-03/1", page)

    def test_empty_cutoff(self):
        page = render_dashboard(self.report("2026-11-01"))
        self.assertIn("N/A", page)
        self.assertIn("No records at this cutoff.", page)
        self.assertIn('max="1" value="0"', page)

    def test_escape_data(self):
        report = self.report()
        report["exceptions"][0]["supplier"] = '<script>alert("x")</script>'
        page = render_dashboard(report)
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;alert", page)

    def test_actual_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "result.html"
            subprocess.run([sys.executable, str(Path(__file__).with_name("dashboard.py")), "--output", str(output)], check=True)
            self.assertEqual(output.read_text(), render_dashboard(self.report()))


if __name__ == "__main__":
    unittest.main()
