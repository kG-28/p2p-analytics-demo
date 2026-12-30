-- All amounts are exact minor units (EUR cents), not floating-point prices.
-- Set the single-row report_cutoff table before querying these views.
-- Preaggregate receipt events; never join raw receipt events to invoice lines.
CREATE TEMP VIEW receipt_totals AS
SELECT po_id,line_no,SUM(received_qty) AS received_qty,MAX(receipt_date) AS last_receipt_date
FROM receipts CROSS JOIN report_cutoff
WHERE receipt_date <= as_of
GROUP BY po_id,line_no;

-- Cumulative invoice quantity across the PO line, including all claims regardless
-- of status. The tie-breaker is stable for invoices dated the same day.
CREATE TEMP VIEW invoice_claims AS
SELECT i.*,
  SUM(invoiced_qty) OVER (
    PARTITION BY po_id,po_line_no ORDER BY invoice_date,invoice_id,invoice_line_no
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) AS cumulative_invoiced_qty
FROM invoice_lines i CROSS JOIN report_cutoff
WHERE invoice_date <= as_of;

CREATE TEMP VIEW invoice_flags AS
SELECT i.*,
       p.ordered_qty,p.unit_price_cents AS po_price_cents,
       COALESCE(r.received_qty,0) AS received_qty,
       i.invoiced_qty*i.unit_price_cents AS invoice_value_cents,
       CASE WHEN p.po_id IS NULL THEN 1 ELSE 0 END AS missing_po,
       CASE WHEN p.po_id IS NOT NULL AND i.supplier<>p.supplier THEN 1 ELSE 0 END AS supplier_mismatch,
       CASE WHEN p.po_id IS NOT NULL AND COALESCE(r.received_qty,0)=0 THEN 1 ELSE 0 END AS no_receipt,
       CASE WHEN p.po_id IS NOT NULL AND i.cumulative_invoiced_qty>p.ordered_qty THEN 1 ELSE 0 END AS over_ordered,
       CASE WHEN p.po_id IS NOT NULL AND i.cumulative_invoiced_qty>COALESCE(r.received_qty,0) THEN 1 ELSE 0 END AS over_received,
       CASE WHEN p.po_id IS NOT NULL AND i.unit_price_cents<>p.unit_price_cents THEN 1 ELSE 0 END AS price_mismatch
FROM invoice_claims i
LEFT JOIN po_lines p ON p.po_id=i.po_id AND p.line_no=i.po_line_no
  AND p.ordered_date <= (SELECT as_of FROM report_cutoff)
LEFT JOIN receipt_totals r ON r.po_id=p.po_id AND r.line_no=p.line_no;

CREATE TEMP VIEW matching_results AS
SELECT *,
  CASE
    WHEN missing_po THEN 'MISSING_PO'
    WHEN supplier_mismatch THEN 'SUPPLIER_MISMATCH'
    WHEN no_receipt THEN 'NO_RECEIPT'
    WHEN over_ordered THEN 'OVER_ORDERED'
    WHEN over_received THEN 'OVER_RECEIVED'
    WHEN price_mismatch THEN 'PRICE_MISMATCH'
    ELSE 'MATCH'
  END AS primary_status
FROM invoice_flags;

CREATE TEMP VIEW invoice_kpis AS
SELECT COUNT(*) AS invoice_lines,
  COALESCE(SUM(primary_status='MATCH'),0) AS matched_lines,
  COALESCE(SUM(primary_status<>'MATCH'),0) AS exception_lines,
  COALESCE(SUM(invoice_value_cents),0) AS invoice_value_cents,
  COALESCE(SUM(CASE WHEN primary_status<>'MATCH' THEN invoice_value_cents ELSE 0 END),0) AS exception_value_cents
FROM matching_results;

CREATE TEMP VIEW supplier_kpis AS
SELECT supplier,COUNT(*) AS invoice_lines,
  SUM(primary_status<>'MATCH') AS exception_lines,
  SUM(invoice_value_cents) AS invoice_value_cents,
  SUM(CASE WHEN primary_status<>'MATCH' THEN invoice_value_cents ELSE 0 END) AS exception_value_cents
FROM matching_results GROUP BY supplier;

CREATE TEMP VIEW open_po_lines AS
SELECT p.po_id,p.line_no,p.supplier,p.item,p.expected_date,p.ordered_qty,
  COALESCE(r.received_qty,0) AS received_qty,
  MAX(p.ordered_qty-COALESCE(r.received_qty,0),0) AS remaining_qty,
  MAX(p.ordered_qty-COALESCE(r.received_qty,0),0)*p.unit_price_cents AS outstanding_order_value_cents,
  CASE WHEN p.expected_date<(SELECT as_of FROM report_cutoff) THEN 1 ELSE 0 END AS overdue
FROM po_lines p LEFT JOIN receipt_totals r ON p.po_id=r.po_id AND p.line_no=r.line_no
WHERE p.ordered_date <= (SELECT as_of FROM report_cutoff)
  AND COALESCE(r.received_qty,0)<p.ordered_qty;
