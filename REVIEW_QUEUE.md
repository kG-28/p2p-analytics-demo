# Exception review queue (CSV export)

An AI-assisted extension of this synthetic P2P learning demo. It models a functional support analyst's **review, not approval** workflow. No real invoices, ERP access, payments, supplier messaging, or permission changes take place.

## Run

```sh
python review_queue.py > review_queue.csv
python review_queue.py --as-of 2026-12-29 > later_queue.csv
python -m unittest -v
```

Open the CSV in Excel or import it into Power BI. A sample generated from the fixed Dec 27 dataset is included as `sample_review_queue.csv`.

## How to read it

One row represents a flagged invoice line. Rows are sorted by **gross flagged invoice-line value**, then by invoice age (days since its date at the report snapshot), with stable ID tie-breakers. Age is not overdue status. Gross flagged value is not proven overpayment or loss. The queue preserves every flag, proposes review teams and suggests source-document checks. The suggested routing is illustrative, not an organization's escalation policy.

| Example | What to check |
|---|---|
| No receipt | Delivery evidence and goods receipt records |
| Over received | Recorded receipts and cumulative billed quantities |
| Price mismatch | Agreed price, PO, invoice |
| Missing PO | PO reference or authorized non-PO policy |
| Supplier mismatch | Approved supplier and order reference |

Multi-flag lines remain one row, so values do not double-count. On the default synthetic snapshot, the export contains six lines totaling EUR 446.00 in flagged gross value. The date can change which lines need review as late receipts appear.

## Interview memory cue

**Check → Flag → Escalate → Resolve.**

"I would verify the purchase order, receipt and invoice, identify the mismatch, and involve the appropriate team. I would follow the approved process rather than changing data or authorizing payment myself."

The export does not implement real-world duplicate handling, tax, currency conversions, approval history, tolerances, payment records, or data access permissions. These require defined business policies and authorized source data.
