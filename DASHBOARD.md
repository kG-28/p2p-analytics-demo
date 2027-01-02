# Offline procure-to-pay dashboard

This **original AI-assisted learning demo** visualizes the existing synthetic three-way matching output. It does not connect to a real ERP or make payment decisions. No third-party dependencies are required.

## Run it locally

From this repository directory, use Python 3.10+:

```sh
python dashboard.py --as-of 2026-12-27 --output dashboard.html
python -m unittest discover -v
```

Open the generated HTML file in a browser. The bundled `sample_dashboard.html` shows the default cutoff, and can be opened offline. Change the cutoff to 2026-12-29 to see the effect of new invoice and receipt records.

## What the dashboard means

- Invoice-line match rate is matched invoice lines divided by total invoice lines; an empty denominator is N/A, not zero.
- Exception reasons overlap: a line can have more than one flag, so the reason counts are not a unique line count.
- Gross flagged value (EUR 446 at the default cutoff) is the face value of the six flagged synthetic lines, **not an estimate of loss or overpayment**.
- Supplier summary and open PO backlog are separate views. A missing delivery does not by itself establish a payable amount.

All data is fictional. A reviewer would check approved documents, investigate the mismatch with the responsible team and follow the organization's controls before any payment. This demo does not model approvals or payment status.

**Interview takeaway:** “I can turn three-way match results into a simple dashboard, identify the flagged invoices and route exceptions for review. A flagged value isn't automatically a loss.”
