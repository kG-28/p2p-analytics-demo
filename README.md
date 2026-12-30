# Procure-to-Pay Analytics | Three-Way Matching

An original **AI-assisted learning portfolio demo** written in Python and SQLite. It uses fully synthetic, deterministic purchase orders, goods receipts and invoice lines, not company or customer data. This illustrates a reconciliation workflow; it is neither production ERP software nor evidence of paid work.

## Business question

Which invoice lines need review because the order, goods received and invoice do not reconcile, and what receipt backlog is still open?

- **Purchase order:** what the buyer ordered, in what quantity and at what unit price.
- **Goods receipt:** what was recorded as received. Several receipts may relate to the same order line.
- **Invoice:** what the supplier claims is payable. Several invoices may relate to a single order line.

The three-way match aims to cross-check those records before any authorized payment decision. This project only classifies and reports exceptions.

## Run

Python 3.10+ with SQLite 3.25+ (window-function support), no external packages or accounts required.

```sh
python demo.py
python demo.py --format json
python demo.py --as-of 2026-12-29
python -m unittest -v test_demo.py
```

On Windows, `py` can substitute for `python`. The CLI creates an in-memory synthetic database on each run. It never writes, changes, or accesses real accounting systems.

## Model and query design

| Table | Grain | Key fields |
|---|---|---|
| `po_lines` | Purchase order line | (po_id, line_no), supplier, ordered quantity, unit price, expected date |
| `receipts` | Goods receipt event | receipt_id, PO + line, receipt date, quantity |
| `invoice_lines` | Invoice line | (invoice_id, invoice_line_no), supplier, PO + line, invoice date, quantity and unit price |

1. `receipt_totals` aggregates goods received before the reporting cutoff by order-line key.
2. `invoice_claims` uses a window function to calculate cumulative billed quantity for the same order line through each invoice date.
3. `matching_results` joins aggregated receipts and PO data, produces all applicable flags, and chooses a single primary status by rule priority.
4. `invoice_kpis`, `supplier_kpis`, and `open_po_lines` summarize exceptions, values, and receipt backlog.

Why aggregate before joining? Joining two receipt records to two invoice lines directly produces four rows. A naïve sum would inflate the invoiced value. Keeping one row per invoice line avoids that fan-out. The tests specifically check this case.

Amounts are integer euro cents. The PO reference on invoice lines intentionally has no foreign-key constraint, so bad references are flagged rather than being excluded. Receipt references do have a foreign-key constraint.

### Matching policy (simplified exact match)

Primary status priority: missing PO → supplier mismatch → no receipt → cumulative invoice quantity exceeds PO quantity → cumulative invoice quantity exceeds received quantity → unit price differs → match. Each invoice line has exactly one primary status, but all flags are retained. For a missing PO no dependent PO comparisons are made.

This demo is a **report-date snapshot**, not a historical payment decision: receipt events through the selected date are considered, even when received after the invoice date. For example, a late receipt clears one quantity exception in the later report. Same-date invoice claims are ordered by invoice ID and line number; previous claims are included even if flagged. No actual invoice or payment is approved automatically.

## Example results (fixed snapshot: 27 Dec 2026)

| KPI | Result | Definition |
|---|---:|---|
| Invoice lines | 11 | Count of line-level claims in the report date |
| Matched lines | 5 | Lines with no flags |
| Exception lines | 6 | Lines with at least one flag |
| Match rate | 45.45% | Matched lines / total lines; undefined for an empty report |
| Gross invoiced value | EUR 791.00 | Quantity × invoice unit price, summed once per line |
| Gross exception-line value | EUR 446.00 | Full value of flagged invoice lines, not estimated loss |
| Outstanding PO lines | 4 | PO lines where recorded receipts are below ordered quantity |

Cases intentionally include correct split billing, late receipts, wrong price, no receipt, cumulative overbilling, a mismatched supplier, and a missing PO. Changing the report date shows how both invoice and receipt data influence the snapshot.

**Business interpretation:** prioritize review of exception-line values, but the gross flagged amount is not savings, confirmed fraud, actual overpayment, or net financial exposure. A price variance may be small relative to the full invoice; a quantity mismatch can be caused by partial delivery or timing. Open PO amounts are the valuation of remaining receipt quantities at order price, not accounts-payable balances, actual spend or commitments net of cancellations. Overdue means expected delivery date strictly before the snapshot date. No currency conversion, tax, discounts, credit notes, duplicate detection, tolerances, contract versioning, returns, cancellations, or payment records are handled. Production systems need all relevant rules, audit trails, permissions, and a human approval process.

## Interview explanation

**What did you build?** A small AI-assisted SQL/Python learning example that models PO lines, goods receipts and invoice lines, matches them using deterministic data, and reports exceptions and receipt backlog.

**What would you check if results looked wrong?** First check grain and cardinality, PO line keys, report date filters, and whether totals reconcile before and after joins.

**How did you deal with split invoices?** Aggregate receipts by PO line, then use a cumulative invoice quantity window so two individually small claims cannot collectively exceed what was received or ordered.

**What does 45.45% match rate mean?** Five of the 11 synthetic invoice lines satisfy the exact demo rules; it is not a company benchmark, not supplier performance in the real world, and not invoice-header-level match rate.

**What comes next?** Add authorized system extracts, business tolerances, duplicate checks, returns/credit adjustments, currency/tax treatment, invoice-header aggregation, and review states. Design a dashboard only after agreeing KPI definitions and testing reconciled totals.

Files:
- `schema.sql`: normalized SQLite schema
- `analysis.sql`: SQL calculation and analysis views
- `demo.py`: synthetic fixture, report extraction, and CLI
- `test_demo.py`: tests for data grains, cumulative billing, cutoff, flags, currencies, supplier roll-ups, backlog, and end-to-end CLI
- `sample_report.txt`: generated text output from the default synthetic snapshot

## Test verification

`python -m unittest -v test_demo.py` runs the included regression suite. No live ERP integrations are tested or claimed.
