-- Columns and indexes that db/repository.py relies on and 001 does not create.
ALTER TABLE vendors ADD COLUMN name_key TEXT;
UPDATE vendors SET name_key = btrim(regexp_replace(lower(name), '\W+', ' ', 'g'));
ALTER TABLE vendors ALTER COLUMN name_key SET NOT NULL;
CREATE UNIQUE INDEX vendors_name_key_uq ON vendors (name_key);

ALTER TABLE invoice_lines ADD COLUMN hsn_sac_code TEXT, ADD COLUMN po_line_number TEXT;
ALTER TABLE po_lines ADD COLUMN hsn_sac_code TEXT;

-- Document numbers are matched without regard to case.
CREATE UNIQUE INDEX invoices_vendor_number_uq ON invoices (vendor_id, upper(invoice_number));
CREATE UNIQUE INDEX purchase_orders_vendor_number_uq ON purchase_orders (vendor_id, upper(po_number));
