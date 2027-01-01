# Exception movement between reporting dates

Original AI-assisted learning extension using the same synthetic fixtures and
matching rules as the existing demo. It compares two report-date snapshots of
the review queue instead of assuming every change means a payment was made.

## Run

```sh
python snapshot_compare.py --before 2026-12-27 --after 2026-12-29
python -m unittest -v test_snapshot_compare.py
```

Each invoice line has a stable composite key (invoice ID, line number). The
comparison takes the union of flagged line keys in both reports and labels each
line newly flagged, no longer flagged, flags changed, or still flagged. Integer
cents preserve exact reconciliation. The generated example is
`sample_snapshot_compare.json`.

## Example (synthetic EUR)

| Measure | 27 Dec | 29 Dec |
|---|---:|---:|
| Flagged invoice lines | 6 | 6 |
| Gross flagged line value | 446.00 | 461.00 |

On 29 Dec, a late receipt brings cumulative received quantity into line with
INV-03, removing its quantity flag. A new invoice INV-11 enters the later
snapshot, with no matching goods receipt yet. Five other lines remain flagged.
The unchanged total count hides the movement: one line left the review list and
one joined it. Even so, neither a cleared flag nor a new flag establishes
payment, savings, loss, fraud, or a person's responsibility.

## Interview-ready explanation

Why compare two dates? A single report tells us what needs review today,
while comparison helps identify what changed and what may need follow-up.
First reconcile the data and dates; then explain each changed flag through the
underlying PO, receipt, or invoice. A functional analyst would verify the
business rule and document the issue before escalating, not edit data or
approve payment independently.

Limitations: deterministic fixture, exact rules only, no live ERP or payment
records, no status history or audit evidence beyond synthetic input. No
automatic updates to records, no approvals, no actual financial conclusions.
