# Invoice and PO Validation System - Design

Status: draft for review. Date: 2026-12-31.

## 1. Intent and why

Accounts-payable clerks currently re-key invoice data from vendor PDFs and match each invoice to a purchase order (PO) by hand. This causes delays and duplicate payments. The system lets an accountant upload vendor invoice and PO PDFs, stores them as clean structured data, cross-checks every invoice against its PO (items and amounts), blocks duplicate invoices and duplicate payments, and answers plain-English questions about outstanding invoices and vendor balances.

Already built by the user (inputs to this system, not part of it):
- A Python PDF extractor. Output per file: `{file, pages[{page, source, text, tables, items, warnings, confidence}], errors, needs_review}`.
- A Python mapper that turns that output into a fixed JSON schema (`schema_version 1.0`: document_information, supplier_information, buyer_information, line_item_information, financial_information, tax_information, payment_information, extraction_metadata, and others). The mapper reports `document_type` (invoice or purchase order).

Source PDFs are clean, text-based (no OCR), with different layouts per vendor. Documents are mostly Indian GST invoices, but a sample PO shows "Rs." amounts with a US address, so currency and tax formats are not uniform.

## 2. Goals

1. Upload PDFs (invoices and POs), extract, map and store them with no re-keying.
2. Detect duplicate invoices, exact and likely, and block duplicate payments.
3. Validate each invoice against its PO: items, quantities, prices and amounts.
4. Support a PO with two invoices: invoiced totals never exceed the PO, and the final invoice brings the total to the PO amount.
5. Let a clerk review and correct anything flagged, against the original PDF.
6. Record payments and prevent paying anything unresolved or already paid.
7. Answer natural-language questions: outstanding invoices, and vendor-wise transactions and balances for the last month or any period.

## 3. Non-goals

- Replacing the extractor or mapper, or changing the fixed schema.
- Sending money, bank integration, or ERP integration.
- Importing payment files (planned later; the payments table is shaped so it can be added).
- Currency conversion, multi-tenant use, role-based approval flows.
- Free-form LLM-written SQL.

## 4. Anti-goals (failures even if it technically works)

- Any figure shown to the user that the LLM wrote rather than the database computed.
- An invoice auto-linked to a guessed PO.
- A duplicate invoice stored as a second payable invoice, or a payment on an unresolved or already-paid invoice.
- Silent changes: every edit, exception, rejection and payment must be traceable to a person and a time.
- Discarding a corrected or reissued invoice because it shares an invoice number.

## 5. Constraints

- Language: Python (the user's extractor and mapper are Python). Database: PostgreSQL (user requested Postgres migration scripts).
- Expected volume: hundreds of invoices per month (assumption stated to the user, not contradicted).
- One file can contain several invoices (observed: `Invoice1.pdf` has two separate invoices on pages 1 and 2, with different sellers and invoice numbers).
- Invoices may carry no PO number (observed: the sample shows only a marketplace order number).
- Invoice and PO text contains financial data; any LLM use must respect whatever provider policy the user has (see open questions).

## 6. Approaches considered

### 6.1 Overall architecture (chosen: A)

- **A. Relational database, rule-based checks, intent-based natural-language queries.** Normalized tables. Duplicate and PO checks in plain Python and SQL. The LLM only turns a question into a structured request that selects a fixed, tested SQL query. Trade-off: only the question types that were built are answered.
- B. Same as A, with the LLM writing SQL freely against read-only views. Rejected for now: a subtly wrong query silently gives wrong money figures. Can be added later as a separate "free-form" mode.
- C. JSON document store with the LLM doing matching and queries. Rejected: matching and totals become non-deterministic exactly where duplicates and payments must be reliable.

### 6.2 Payment status (chosen: A)

- **A. Payments screen where a clerk records a payment against one invoice.** Simple, under our control, makes the payment guard real.
- B. Import a bank or ERP payment file and match rows to invoices. Deferred: needs a file format from the user and a review step for unmatched rows.
- C. Both. Deferred; the `payments` table is shared, so B can be added without redesign.

### 6.3 Where LLM and vector search fit

- Mapper (already built): LLM, if the user's mapper uses one.
- Ask screen: LLM classifies the question into a structured request only.
- PO matching: embeddings for description similarity, after exact item-code match. Stored in a `vector` column (pgvector) on `po_lines` and `invoice_lines`; no separate vector database (builder's call is to keep it this way at the stated volume).

## 7. End-to-end flow

Three stages. Upload and Extract are separate buttons on Screen 1. Run checks is on Screen 2.

1. **Upload:** save the file, compute SHA-256, record in `uploads`. If a file with the same hash already has status `done`, skip it and say when it was processed. A `failed` or crashed (`processing` past a time limit) file is retried.
2. **Extract:** run the extractor and mapper; store the extractor output in `uploads.extracted_json`; split a file into one document per invoice or PO; sanity-check each (required fields present, lines add to totals; failures become `needs_review` with reasons); upsert the vendor (match by GSTIN or PAN first, then by name); insert the invoice and lines, or the PO and lines, all-or-nothing per document. Exact duplicates are detected here via the unique key.
3. **Run checks:** likely-duplicate check and PO match for every invoice with `check_status = unchecked`. Can be re-run later (for example after a missing PO is uploaded).

Each file succeeds or fails independently. The error shows the stage that failed (read, map, save).

## 8. Screens

### Screen 1: Upload
- Drag and drop or browse, several PDFs, PDF only, 20 MB limit (builder may adjust).
- `Upload files` saves and hashes; `Extract selected` runs Stage 2.
- Table per file: uploaded state, extraction state, error message, Retry and Remove on failures.
- Already-processed files show "Already processed on <date>" with a link to the results.
- A file with several invoices expands into one row per invoice.
- Exact duplicates show "DUPLICATE of <invoice> (status)", marked high severity if the original is already paid.
- The screen does not validate or match anything.

### Screen 2: Review
- Top: dropdown listing only invoices with `review_status = pending`, with Previous and Next. A banner offers `Run checks` when unchecked invoices exist.
- Right: the original PDF, opened on the invoice's own page(s), with page navigation and zoom.
- Left: default view is "Needs attention", showing only fields with a failed check or low extractor confidence, each with its reason. A toggle shows "All fields" grouped as Header, Vendor, Lines, Totals, Tax, with flagged ones marked. A read-only "Raw JSON" tab shows the rest of the schema.
- Editable fields are those stored in columns and used by checks: invoice and vendor details, line items, totals. Saving writes to the relevant tables and logs old and new value in `field_edits`, then re-runs checks for that invoice.
- Buttons: `Save changes` (stays in the dropdown); `Save & mark reviewed` (leaves the dropdown; refuses if a check still fails, telling the user to fix it or use an exception); `Link to another PO` (suggested POs: same vendor, similar items and amounts; re-runs the match); `Reject` (reason required; stays stored but not outstanding); `Approve as exception` (reason required; makes it payable; failed checks stay on record).
- Possible-duplicate invoices show the original's key fields and use `Confirm duplicate` (rejects) and `Not a duplicate` (releases to PO matching).

### Screen 3: Ask
- A text box. The screen shows "I understood: ..." with the interpreted query, vendor and dates, with a way to change them, then a table of figures from the database.
- Supported question types: outstanding invoices (optionally by vendor), vendor-wise transactions and balances for a period, processed versus pending.
- Flow: LLM produces a structured request (query type, vendor, period); code validates it, matches the vendor to a real record (ambiguous or unknown asks a follow-up), converts periods such as "last month", "Q3", "1 Oct to 15 Nov" to dates from today's date; a fixed parameterized SQL query runs; the result is displayed. The LLM never writes figures or SQL.
- Rows drill down to the invoice list; an invoice opens on Review. CSV download.
- Outstanding means not fully paid and not rejected. Rejected invoices and logged duplicates never count in totals.
- "Balance" for a period: show both movement (invoiced minus paid in the period) and position (unpaid at period end), as separate columns. Which is the headline figure is an open question (section 12).

### Screen 4: Payments
- List of invoices that are payable (`check_status = matched` or `decision = exception`, not rejected) with a balance above zero; vendor filter and search; select one invoice at a time.
- Form: paid-on date, method, amount (defaults to the balance), reference (required).
- A smaller amount records a partial payment; overpayment is refused; a reused reference on the same vendor shows a warning.
- Payment history under the list. `Reverse payment` requires a reason; the payment record is kept, marked reversed, and the invoice becomes outstanding again.

## 9. Validation rules

Duplicates:
- **Exact:** same vendor and invoice number as a stored invoice. The unique key blocks the insert; the attempt is written to `duplicate_log`; the new copy is not stored as an invoice. High severity if the original is paid.
- **Same vendor and invoice number but a different amount:** keep and flag for a clerk to compare with the original. Do not discard (my call; the user has not confirmed). Implementation note: the unique key conflicts with storing this, so the builder needs a way to hold such a document, for example stored with a suffix and flagged. This needs a decision at planning time.
- **Likely:** different invoice number, same vendor, amount and date. Stored with `check_status = possible_duplicate`; blocked from payment until a clerk decides.

PO match:
- Find the PO by the invoice's PO number, exact. If none, suggest candidate POs (same vendor, similar items and amounts) for a clerk to confirm. Never auto-link a guess.
- Match lines by item code first, then by description similarity (embeddings). Compare quantities, unit prices and amounts per line. Report each difference with a plain-language reason.
- Amount tolerance: a small configurable tolerance (default: up to one currency unit) passes with a note.
- Vendor on the invoice must equal the PO's vendor.
- Two-invoice rule: the sum of linked, non-rejected invoice totals for a PO must not exceed the PO total; the final invoice must bring the sum to exactly the PO total. A third invoice, or a sum over the total, is flagged. The user stated "one PO can have two invoices"; whether a hard limit of two is enforced is not confirmed (see section 12).

Payment guard: recording a payment is refused if the invoice is paid, rejected, a possible duplicate not yet resolved, or has an unresolved mismatch. Overpayment is checked in the app inside a transaction with the invoice row locked.

## 10. Data design

Full Postgres DDL is in Appendix A. Summary:

- `uploads`: one row per file (hash, stored path, status, error stage and message, raw `extracted_json`, extractor version, uploader, times).
- `vendors`: name, GSTIN (unique where present), PAN, other tax ids, address, bank accounts.
- `purchase_orders` and `po_lines`: PO header and lines, with `mapped_json`, `source_pages`, and an embedding per line.
- `invoices` and `invoice_lines`: invoice header and lines, `mapped_json`, `source_pages`, `po_id`, embeddings per line; unique on (vendor, invoice number).
- Three separate status columns on an invoice: `check_status` (unchecked, matched, mismatch, no_po, possible_duplicate), `review_status` (pending, reviewed), `decision` (none, exception, rejected). Payment status is not stored; it is computed (total minus non-reversed payments) in the view `invoice_balances`.
- `validation_results`: each check's result with reason, per run.
- `review_actions`, `field_edits`, `duplicate_log`: audit trail.
- `payments`: amount, method, reference, who and when; reversals are kept, not deleted.
- Raw and mapped JSON are never edited; corrections go into columns and `field_edits`.

## 11. Decisions made by the user

- They build it themselves, in Python.
- Extractor and mapper already exist.
- PDFs are uploaded through a screen.
- Upload and Extract are separate buttons.
- Review screen layout: dropdown of unreviewed invoices, original PDF on the right, fields needing attention on the left, editable, saved to their tables; actions kept (Link to another PO, Reject, Approve as exception).
- Payments are recorded manually, one invoice at a time (option A).
- Postgres is the database; raw extractor JSON and mapped JSON are both stored in tables.

## 12. Calls made by the designer, not yet confirmed by the user

- Streamlit for the UI (fits the Python stack; not discussed beyond mention).
- PostgreSQL with SQLAlchemy; pgvector for embeddings.
- Exceptions can be approved by the accountant themselves, with a required reason and audit entry.
- Single shared user to start (`users` has one row); login can be added later.
- Tolerance default of one currency unit.
- Show "All fields" with only column-backed fields editable.
- Same vendor and invoice number with a different amount is kept and flagged, not discarded.

## 13. Open questions for the user

1. What does "balance" mean as the headline figure on Ask: movement in the period, or position at period end? (Default: show both.)
2. Is exactly two invoices per PO a hard limit, or is it "sum must not exceed the PO and the last one must close it"?
3. Which embedding model will be used? (Sets the `vector(...)` size, currently a placeholder of 1536.)
4. Which LLM provider does the mapper use, and is the same provider allowed for the Ask screen and embeddings?
5. Is a login needed so that "by user" is a real person?

## 14. Left to the builder

- Exact interface for calling the extractor and mapper from the app.
- The PO-match scoring thresholds and the suggested-PO ranking.
- LLM prompt and output validation for the Ask screen.
- Streamlit page structure, PDF viewer component, file storage location.
- Migration tooling (the DDL below is a draft).
- Tests, and how the retry-after-crash time limit is implemented.

## Appendix A: PostgreSQL draft DDL

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE users (
  id    BIGSERIAL PRIMARY KEY,
  name  TEXT NOT NULL UNIQUE
);

CREATE TABLE uploads (
  id                 BIGSERIAL PRIMARY KEY,
  file_name          TEXT NOT NULL,
  sha256             CHAR(64) NOT NULL UNIQUE,
  stored_path        TEXT NOT NULL,
  page_count         INT,
  status             TEXT NOT NULL DEFAULT 'uploaded'
                     CHECK (status IN ('uploaded','processing','done','failed')),
  error_stage        TEXT CHECK (error_stage IN ('read','map','save')),
  error_message      TEXT,
  extracted_json     JSONB,
  extractor_version  TEXT,
  uploaded_by        BIGINT REFERENCES users(id),
  uploaded_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  processed_at       TIMESTAMPTZ
);

CREATE TABLE vendors (
  id                  BIGSERIAL PRIMARY KEY,
  name                TEXT NOT NULL,
  gstin               TEXT,
  pan                 TEXT,
  other_tax_ids       JSONB NOT NULL DEFAULT '[]',
  address_json        JSONB,
  bank_accounts_json  JSONB NOT NULL DEFAULT '[]'
);
CREATE UNIQUE INDEX vendors_gstin_uq ON vendors (gstin) WHERE gstin IS NOT NULL;
CREATE INDEX vendors_pan_idx ON vendors (pan);
CREATE INDEX vendors_name_trgm ON vendors USING gin (name gin_trgm_ops);

CREATE TABLE purchase_orders (
  id             BIGSERIAL PRIMARY KEY,
  vendor_id      BIGINT NOT NULL REFERENCES vendors(id),
  po_number      TEXT NOT NULL,
  po_date        DATE,
  currency       CHAR(3) NOT NULL,
  subtotal       NUMERIC(14,2),
  tax_total      NUMERIC(14,2),
  other_charges  NUMERIC(14,2),
  total          NUMERIC(14,2) NOT NULL,
  upload_id      BIGINT REFERENCES uploads(id),
  source_pages   INT[],
  mapped_json    JSONB,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (vendor_id, po_number)
);

CREATE TABLE po_lines (
  id           BIGSERIAL PRIMARY KEY,
  po_id        BIGINT NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
  line_no      INT NOT NULL,
  item_code    TEXT,
  description  TEXT,
  qty          NUMERIC(14,3),
  uom          TEXT,
  unit_price   NUMERIC(14,4),
  amount       NUMERIC(14,2),
  embedding    vector(1536),
  UNIQUE (po_id, line_no)
);
CREATE INDEX po_lines_item_code_idx ON po_lines (item_code);

CREATE TABLE invoices (
  id                    BIGSERIAL PRIMARY KEY,
  upload_id             BIGINT NOT NULL REFERENCES uploads(id),
  source_pages          INT[] NOT NULL,
  vendor_id             BIGINT NOT NULL REFERENCES vendors(id),
  invoice_number        TEXT NOT NULL,
  invoice_date          DATE,
  due_date              DATE,
  po_number_on_invoice  TEXT,
  po_id                 BIGINT REFERENCES purchase_orders(id),
  currency              CHAR(3) NOT NULL,
  subtotal              NUMERIC(14,2),
  tax_total             NUMERIC(14,2),
  grand_total           NUMERIC(14,2) NOT NULL,
  mapped_json           JSONB NOT NULL,
  check_status          TEXT NOT NULL DEFAULT 'unchecked'
                        CHECK (check_status IN ('unchecked','matched','mismatch','no_po','possible_duplicate')),
  review_status         TEXT NOT NULL DEFAULT 'pending'
                        CHECK (review_status IN ('pending','reviewed')),
  decision              TEXT NOT NULL DEFAULT 'none'
                        CHECK (decision IN ('none','exception','rejected')),
  created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (vendor_id, invoice_number)
);
CREATE INDEX invoices_possible_dup_idx ON invoices (vendor_id, grand_total, invoice_date);
CREATE INDEX invoices_review_idx ON invoices (review_status) WHERE review_status = 'pending';
CREATE INDEX invoices_po_idx ON invoices (po_id);
CREATE INDEX invoices_date_idx ON invoices (invoice_date);

CREATE TABLE invoice_lines (
  id            BIGSERIAL PRIMARY KEY,
  invoice_id    BIGINT NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
  line_no       INT NOT NULL,
  item_code     TEXT,
  description   TEXT,
  qty           NUMERIC(14,3),
  uom           TEXT,
  unit_price    NUMERIC(14,4),
  net_amount    NUMERIC(14,2),
  tax_amount    NUMERIC(14,2),
  gross_amount  NUMERIC(14,2),
  po_line_id    BIGINT REFERENCES po_lines(id),
  embedding     vector(1536),
  UNIQUE (invoice_id, line_no)
);

CREATE TABLE validation_results (
  id          BIGSERIAL PRIMARY KEY,
  invoice_id  BIGINT NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
  checked_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  check_name  TEXT NOT NULL,
  passed      BOOLEAN NOT NULL,
  field_path  TEXT,
  expected    TEXT,
  actual      TEXT,
  reason      TEXT
);
CREATE INDEX validation_results_invoice_idx ON validation_results (invoice_id, checked_at DESC);

CREATE TABLE review_actions (
  id          BIGSERIAL PRIMARY KEY,
  invoice_id  BIGINT NOT NULL REFERENCES invoices(id),
  action      TEXT NOT NULL CHECK (action IN
              ('link_po','reject','exception','confirm_duplicate','not_duplicate','mark_reviewed')),
  reason      TEXT,
  by_user     BIGINT REFERENCES users(id),
  at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (action NOT IN ('reject','exception') OR reason IS NOT NULL)
);

CREATE TABLE field_edits (
  id          BIGSERIAL PRIMARY KEY,
  table_name  TEXT NOT NULL,
  row_id      BIGINT NOT NULL,
  field       TEXT NOT NULL,
  old_value   TEXT,
  new_value   TEXT,
  by_user     BIGINT REFERENCES users(id),
  at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX field_edits_row_idx ON field_edits (table_name, row_id);

CREATE TABLE duplicate_log (
  id                   BIGSERIAL PRIMARY KEY,
  upload_id            BIGINT REFERENCES uploads(id),
  vendor_id            BIGINT REFERENCES vendors(id),
  invoice_number       TEXT NOT NULL,
  original_invoice_id  BIGINT NOT NULL REFERENCES invoices(id),
  attempted_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE payments (
  id               BIGSERIAL PRIMARY KEY,
  invoice_id       BIGINT NOT NULL REFERENCES invoices(id),
  paid_on          DATE NOT NULL,
  amount           NUMERIC(14,2) NOT NULL CHECK (amount > 0),
  method           TEXT NOT NULL,
  reference        TEXT NOT NULL,
  recorded_by      BIGINT REFERENCES users(id),
  recorded_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  reversed_at      TIMESTAMPTZ,
  reversed_by      BIGINT REFERENCES users(id),
  reversal_reason  TEXT,
  CHECK ((reversed_at IS NULL) = (reversal_reason IS NULL))
);
CREATE INDEX payments_invoice_idx ON payments (invoice_id);
CREATE INDEX payments_reference_idx ON payments (reference);

CREATE VIEW invoice_balances AS
SELECT i.id AS invoice_id, i.vendor_id, i.invoice_number, i.invoice_date,
       i.due_date, i.grand_total, i.currency,
       COALESCE(SUM(p.amount) FILTER (WHERE p.reversed_at IS NULL), 0) AS paid,
       i.grand_total
         - COALESCE(SUM(p.amount) FILTER (WHERE p.reversed_at IS NULL), 0) AS balance,
       (i.decision <> 'rejected'
         AND (i.check_status = 'matched' OR i.decision = 'exception')) AS payable
FROM invoices i
LEFT JOIN payments p ON p.invoice_id = i.id
GROUP BY i.id;
```