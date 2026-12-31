-- 001_init.sql
CREATE EXTENSION IF NOT EXISTS vector;    -- embeddings (pgvector)
CREATE EXTENSION IF NOT EXISTS pg_trgm;   -- fuzzy vendor-name lookup

CREATE TABLE users (
  id    BIGSERIAL PRIMARY KEY,
  name  TEXT NOT NULL UNIQUE
);

CREATE TABLE uploads (
  id                 BIGSERIAL PRIMARY KEY,
  file_name          TEXT NOT NULL,
  sha256             CHAR(64) NOT NULL UNIQUE,
  stored_path        TEXT NOT NULL,
  page_count         INT,
  status             TEXT NOT NULL DEFAULT 'uploaded'
                     CHECK (status IN ('uploaded','processing','done','failed')),
  error_stage        TEXT CHECK (error_stage IN ('read','map','save')),
  error_message      TEXT,
  extracted_json     JSONB,
  extractor_version  TEXT,
  uploaded_by        BIGINT REFERENCES users(id),
  uploaded_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  processed_at       TIMESTAMPTZ
);

CREATE TABLE vendors (
  id                BIGSERIAL PRIMARY KEY,
  name              TEXT NOT NULL,
  gstin             TEXT,
  pan               TEXT,
  other_tax_ids     JSONB NOT NULL DEFAULT '[]',
  address_json      JSONB,
  bank_accounts_json JSONB NOT NULL DEFAULT '[]'
);
CREATE UNIQUE INDEX vendors_gstin_uq ON vendors (gstin) WHERE gstin IS NOT NULL;
CREATE INDEX vendors_pan_idx  ON vendors (pan);
CREATE INDEX vendors_name_trgm ON vendors USING gin (name gin_trgm_ops);

CREATE TABLE purchase_orders (
  id             BIGSERIAL PRIMARY KEY,
  vendor_id      BIGINT NOT NULL REFERENCES vendors(id),
  po_number      TEXT NOT NULL,
  po_date        DATE,
  currency       CHAR(3) NOT NULL,
  subtotal       NUMERIC(14,2),
  tax_total      NUMERIC(14,2),
  other_charges  NUMERIC(14,2),
  total          NUMERIC(14,2) NOT NULL,
  upload_id      BIGINT REFERENCES uploads(id),
  source_pages   INT[],
  mapped_json    JSONB,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (vendor_id, po_number)
);

CREATE TABLE po_lines (
  id           BIGSERIAL PRIMARY KEY,
  po_id        BIGINT NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
  line_no      INT NOT NULL,
  item_code    TEXT,
  description  TEXT,
  qty          NUMERIC(14,3),
  uom          TEXT,
  unit_price   NUMERIC(14,4),
  amount       NUMERIC(14,2),
  embedding    vector(1536),             -- size depends on the embedding model
  UNIQUE (po_id, line_no)
);
CREATE INDEX po_lines_item_code_idx ON po_lines (item_code);

CREATE TABLE invoices (
  id                    BIGSERIAL PRIMARY KEY,
  upload_id             BIGINT NOT NULL REFERENCES uploads(id),
  source_pages          INT[] NOT NULL,
  vendor_id             BIGINT NOT NULL REFERENCES vendors(id),
  invoice_number        TEXT NOT NULL,
  invoice_date          DATE,
  due_date              DATE,
  po_number_on_invoice  TEXT,
  po_id                 BIGINT REFERENCES purchase_orders(id),
  currency              CHAR(3) NOT NULL,
  subtotal              NUMERIC(14,2),
  tax_total             NUMERIC(14,2),
  grand_total           NUMERIC(14,2) NOT NULL,
  mapped_json           JSONB NOT NULL,
  check_status          TEXT NOT NULL DEFAULT 'unchecked'
                        CHECK (check_status IN ('unchecked','matched','mismatch','no_po','possible_duplicate')),
  review_status         TEXT NOT NULL DEFAULT 'pending'
                        CHECK (review_status IN ('pending','reviewed')),
  decision              TEXT NOT NULL DEFAULT 'none'
                        CHECK (decision IN ('none','exception','rejected')),
  created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (vendor_id, invoice_number)
);
CREATE INDEX invoices_possible_dup_idx ON invoices (vendor_id, grand_total, invoice_date);
CREATE INDEX invoices_review_idx ON invoices (review_status) WHERE review_status = 'pending';
CREATE INDEX invoices_po_idx ON invoices (po_id);
CREATE INDEX invoices_date_idx ON invoices (invoice_date);

CREATE TABLE invoice_lines (
  id            BIGSERIAL PRIMARY KEY,
  invoice_id    BIGINT NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
  line_no       INT NOT NULL,
  item_code     TEXT,
  description   TEXT,
  qty           NUMERIC(14,3),
  uom           TEXT,
  unit_price    NUMERIC(14,4),
  net_amount    NUMERIC(14,2),
  tax_amount    NUMERIC(14,2),
  gross_amount  NUMERIC(14,2),
  po_line_id    BIGINT REFERENCES po_lines(id),
  embedding     vector(1536),
  UNIQUE (invoice_id, line_no)
);

CREATE TABLE validation_results (
  id          BIGSERIAL PRIMARY KEY,
  invoice_id  BIGINT NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
  checked_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  check_name  TEXT NOT NULL,
  passed      BOOLEAN NOT NULL,
  field_path  TEXT,
  expected    TEXT,
  actual      TEXT,
  reason      TEXT
);
CREATE INDEX validation_results_invoice_idx ON validation_results (invoice_id, checked_at DESC);

CREATE TABLE review_actions (
  id          BIGSERIAL PRIMARY KEY,
  invoice_id  BIGINT NOT NULL REFERENCES invoices(id),
  action      TEXT NOT NULL CHECK (action IN
              ('link_po','reject','exception','confirm_duplicate','not_duplicate','mark_reviewed')),
  reason      TEXT,
  by_user     BIGINT REFERENCES users(id),
  at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (action NOT IN ('reject','exception') OR reason IS NOT NULL)
);

CREATE TABLE field_edits (
  id          BIGSERIAL PRIMARY KEY,
  table_name  TEXT NOT NULL,
  row_id      BIGINT NOT NULL,
  field       TEXT NOT NULL,
  old_value   TEXT,
  new_value   TEXT,
  by_user     BIGINT REFERENCES users(id),
  at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX field_edits_row_idx ON field_edits (table_name, row_id);

CREATE TABLE duplicate_log (
  id                   BIGSERIAL PRIMARY KEY,
  upload_id            BIGINT REFERENCES uploads(id),
  vendor_id            BIGINT REFERENCES vendors(id),
  invoice_number       TEXT NOT NULL,
  original_invoice_id  BIGINT NOT NULL REFERENCES invoices(id),
  attempted_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE payments (
  id               BIGSERIAL PRIMARY KEY,
  invoice_id       BIGINT NOT NULL REFERENCES invoices(id),
  paid_on          DATE NOT NULL,
  amount           NUMERIC(14,2) NOT NULL CHECK (amount > 0),
  method           TEXT NOT NULL,
  reference        TEXT NOT NULL,
  recorded_by      BIGINT REFERENCES users(id),
  recorded_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  reversed_at      TIMESTAMPTZ,
  reversed_by      BIGINT REFERENCES users(id),
  reversal_reason  TEXT,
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