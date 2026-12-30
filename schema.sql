PRAGMA foreign_keys=ON;
CREATE TABLE po_lines (
    po_id TEXT NOT NULL,
    line_no INTEGER NOT NULL CHECK(line_no > 0),
    supplier TEXT NOT NULL,
    item TEXT NOT NULL,
    ordered_date TEXT NOT NULL,
    expected_date TEXT NOT NULL,
    ordered_qty INTEGER NOT NULL CHECK(ordered_qty > 0),
    unit_price_cents INTEGER NOT NULL CHECK(unit_price_cents >= 0),
    PRIMARY KEY(po_id, line_no)
);
CREATE TABLE receipts (
    receipt_id TEXT PRIMARY KEY,
    po_id TEXT NOT NULL,
    line_no INTEGER NOT NULL,
    receipt_date TEXT NOT NULL,
    received_qty INTEGER NOT NULL CHECK(received_qty > 0),
    FOREIGN KEY(po_id,line_no) REFERENCES po_lines(po_id,line_no)
);
CREATE TABLE invoice_lines (
    invoice_id TEXT NOT NULL,
    invoice_line_no INTEGER NOT NULL CHECK(invoice_line_no > 0),
    supplier TEXT NOT NULL,
    po_id TEXT NOT NULL,
    po_line_no INTEGER NOT NULL,
    invoice_date TEXT NOT NULL,
    invoiced_qty INTEGER NOT NULL CHECK(invoiced_qty > 0),
    unit_price_cents INTEGER NOT NULL CHECK(unit_price_cents >= 0),
    PRIMARY KEY(invoice_id,invoice_line_no)
);
-- No PO FK on invoice_lines deliberately: unlinked invoices must surface as exceptions.
CREATE INDEX receipts_by_po_date ON receipts(po_id,line_no,receipt_date);
CREATE INDEX invoices_by_po_date ON invoice_lines(po_id,po_line_no,invoice_date);
