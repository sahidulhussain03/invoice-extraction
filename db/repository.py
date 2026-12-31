"""Store canonical invoice and purchase order documents, and record payments."""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from psycopg import Connection
from psycopg.types.json import Jsonb

FIND_VENDOR_BY_GSTIN = "SELECT id FROM vendors WHERE gstin = %(gstin)s ORDER BY id LIMIT 1"

FIND_VENDOR_BY_PAN = "SELECT id FROM vendors WHERE pan = %(pan)s ORDER BY id LIMIT 1"

UPSERT_VENDOR = """
INSERT INTO vendors (name, name_key, gstin, pan, other_tax_ids, address_json, bank_accounts_json)
VALUES (
    %(name)s, %(name_key)s, %(gstin)s, %(pan)s, %(other_tax_ids)s,
    %(address)s, %(bank_accounts)s
)
ON CONFLICT (name_key) DO UPDATE SET
    gstin = COALESCE(vendors.gstin, EXCLUDED.gstin),
    pan = COALESCE(vendors.pan, EXCLUDED.pan)
RETURNING id
"""

INSERT_INVOICE = """
INSERT INTO invoices (
    upload_id, source_pages, vendor_id, invoice_number, invoice_date, due_date,
    po_number_on_invoice, po_id, currency, subtotal, tax_total, grand_total, mapped_json
)
VALUES (
    %(upload_id)s, %(source_pages)s, %(vendor_id)s, %(number)s, %(date)s, %(due_date)s,
    %(po_number)s,
    (
        SELECT id FROM purchase_orders
        WHERE vendor_id = %(vendor_id)s AND upper(po_number) = upper(%(po_number)s)
    ),
    %(currency)s, %(subtotal)s, %(total_tax_amount)s, %(grand_total)s, %(document)s
)
ON CONFLICT (vendor_id, upper(invoice_number)) DO NOTHING
RETURNING id
"""

FIND_INVOICE = """
SELECT i.id, i.grand_total, b.paid
FROM invoices i JOIN invoice_balances b ON b.invoice_id = i.id
WHERE i.vendor_id = %(vendor_id)s AND upper(i.invoice_number) = upper(%(number)s)
"""

INSERT_DUPLICATE_LOG = """
INSERT INTO duplicate_log (upload_id, vendor_id, invoice_number, original_invoice_id)
VALUES (%(upload_id)s, %(vendor_id)s, %(number)s, %(original_id)s)
"""

INSERT_INVOICE_LINE = """
INSERT INTO invoice_lines (
    invoice_id, line_no, item_code, description, hsn_sac_code, qty, uom,
    unit_price, net_amount, tax_amount, gross_amount, po_line_number
)
VALUES (
    %(parent_id)s, %(line_number)s, %(item_code)s, %(description)s, %(hsn_sac_code)s,
    %(quantity)s, %(uom)s, %(unit_price)s, %(net_amount)s, %(tax_amount)s,
    %(gross_amount)s, %(po_line_number)s
)
"""

INSERT_PURCHASE_ORDER = """
INSERT INTO purchase_orders (
    vendor_id, po_number, po_date, currency, subtotal, tax_total, other_charges, total,
    upload_id, source_pages, mapped_json
)
VALUES (
    %(vendor_id)s, %(number)s, %(date)s, %(currency)s, %(subtotal)s,
    %(total_tax_amount)s, %(other_charges)s, %(grand_total)s,
    %(upload_id)s, %(source_pages)s, %(document)s
)
ON CONFLICT (vendor_id, upper(po_number)) DO NOTHING
RETURNING id
"""

FIND_PURCHASE_ORDER = """
SELECT id FROM purchase_orders
WHERE vendor_id = %(vendor_id)s AND upper(po_number) = upper(%(number)s)
"""

INSERT_PURCHASE_ORDER_LINE = """
INSERT INTO po_lines (
    po_id, line_no, item_code, description, hsn_sac_code, qty, uom, unit_price, amount
)
VALUES (
    %(parent_id)s, %(line_number)s, %(item_code)s, %(description)s, %(hsn_sac_code)s,
    %(quantity)s, %(uom)s, %(unit_price)s, %(amount)s
)
"""

# Invoices that arrived before their purchase order. A "no_po" invoice goes back to
# "unchecked" so the next Run checks picks it up.
LINK_WAITING_INVOICES = """
UPDATE invoices SET
    po_id = %(purchase_order_id)s,
    check_status = CASE WHEN check_status = 'no_po' THEN 'unchecked' ELSE check_status END
WHERE vendor_id = %(vendor_id)s AND po_id IS NULL
  AND upper(po_number_on_invoice) = upper(%(number)s)
"""

LOCK_INVOICE = """
SELECT grand_total, check_status, decision FROM invoices WHERE id = %(invoice_id)s FOR UPDATE
"""

SUM_PAYMENTS = """
SELECT COALESCE(sum(amount), 0) FROM payments
WHERE invoice_id = %(invoice_id)s AND reversed_at IS NULL
"""

REFERENCE_USED = """
SELECT EXISTS (
    SELECT 1 FROM payments p JOIN invoices i ON i.id = p.invoice_id
    WHERE p.reference = %(reference)s AND p.reversed_at IS NULL
      AND i.vendor_id = (SELECT vendor_id FROM invoices WHERE id = %(invoice_id)s)
)
"""

INSERT_PAYMENT = """
INSERT INTO payments (invoice_id, paid_on, amount, method, reference, recorded_by)
VALUES (%(invoice_id)s, %(paid_on)s, %(amount)s, %(method)s, %(reference)s, %(recorded_by)s)
RETURNING id
"""

REVERSE_PAYMENT = """
UPDATE payments SET reversed_at = now(), reversed_by = %(reversed_by)s,
    reversal_reason = %(reason)s
WHERE id = %(payment_id)s AND reversed_at IS NULL
RETURNING id
"""

# A failed upload is reset so it can be retried; a finished or running one is left alone.
UPSERT_UPLOAD = """
INSERT INTO uploads (file_name, sha256, stored_path, page_count)
VALUES (%(file_name)s, %(sha256)s, %(stored_path)s, %(page_count)s)
ON CONFLICT (sha256) DO UPDATE SET
    file_name = EXCLUDED.file_name, stored_path = EXCLUDED.stored_path,
    page_count = EXCLUDED.page_count, status = 'uploaded',
    error_stage = NULL, error_message = NULL, uploaded_at = now()
WHERE uploads.status IN ('uploaded', 'failed')
RETURNING id, status, processed_at
"""

FIND_UPLOAD = "SELECT id, status, processed_at FROM uploads WHERE sha256 = %(sha256)s"

# processed_at doubles as the start time, so a crashed extraction can be claimed again.
CLAIM_UPLOAD = """
UPDATE uploads SET status = 'processing', processed_at = now(),
    error_stage = NULL, error_message = NULL
WHERE id = %(upload_id)s AND (
    status IN ('uploaded', 'failed')
    OR (status = 'processing' AND processed_at < now() - interval '15 minutes')
)
RETURNING file_name, stored_path
"""

UPLOAD_STATUS = "SELECT status FROM uploads WHERE id = %(upload_id)s"

FINISH_UPLOAD = """
UPDATE uploads SET status = 'done', processed_at = now(),
    extracted_json = %(extracted)s, extractor_version = %(version)s
WHERE id = %(upload_id)s
"""

FAIL_UPLOAD = """
UPDATE uploads SET status = 'failed', processed_at = now(),
    error_stage = %(stage)s, error_message = %(message)s,
    extracted_json = COALESCE(%(extracted)s, extracted_json)
WHERE id = %(upload_id)s
"""

CHARGE_FIELDS = (
    "freight_charges", "shipping_charges", "handling_charges", "insurance_charges",
    "other_charges",
)


@dataclass(frozen=True)
class StoreResult:
    status: str  # "inserted", "duplicate" or "rejected"
    table: str | None = None
    id: int | None = None
    reason: str | None = None
    original_paid: bool = False  # duplicate of an invoice that already has payments
    amount_differs: bool = False  # duplicate number, but a different grand total


def _text(value) -> str | None:
    if value is None or isinstance(value, (dict, list)):
        return None
    return str(value).strip() or None


def _amount(value) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return Decimal(str(value))


def _date(value) -> date | None:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def _tax_id(value) -> str | None:
    text = _text(value)
    return re.sub(r"\s+", "", text).upper() if text else None


def _json(value) -> Jsonb | None:
    return Jsonb(value) if value else None


def _value(conn: Connection, query: str, params):
    row = conn.execute(query, params).fetchone()
    return row[0] if row else None


def _other_charges(totals: dict) -> Decimal | None:
    amounts = [a for a in (_amount(totals.get(name)) for name in CHARGE_FIELDS) if a is not None]
    return sum(amounts, Decimal(0)) if amounts else None


def _vendor_id(conn: Connection, name: str, name_key: str, supplier: dict) -> int:
    vat_id = _tax_id(supplier.get("vat_id"))
    other_tax_ids = [*(supplier.get("other_tax_ids") or []), *([vat_id] if vat_id else [])]
    bank_accounts = [
        account for account in supplier.get("bank_accounts") or []
        if isinstance(account, dict) and any(account.values())
    ]
    params = {
        "name": name,
        "name_key": name_key,
        "gstin": _tax_id(supplier.get("gstin")),
        "pan": _tax_id(supplier.get("pan")),
        "other_tax_ids": Jsonb(other_tax_ids),
        "address": _json(supplier.get("address")),
        "bank_accounts": Jsonb(bank_accounts),
    }
    # A tax ID wins over the name, which vendors print in different ways.
    for query, key in ((FIND_VENDOR_BY_GSTIN, "gstin"), (FIND_VENDOR_BY_PAN, "pan")):
        vendor_id = params[key] and _value(conn, query, params)
        if vendor_id:
            return vendor_id
    return _value(conn, UPSERT_VENDOR, params)


def _line_rows(document: dict, parent_id: int) -> list[dict]:
    rows = []
    for position, line in enumerate(document.get("line_item_information") or [], start=1):
        net = _amount(line.get("line_net_amount"))
        gross = _amount(line.get("line_gross_amount"))
        rows.append({
            "parent_id": parent_id,
            "line_number": position,
            "item_code": (
                _text(line.get("product_code"))
                or _text(line.get("supplier_item_code"))
                or _text(line.get("buyer_item_code"))
            ),
            "description": _text(line.get("description")),
            "hsn_sac_code": _text(line.get("hsn_sac_code")),
            "quantity": _amount(line.get("quantity")),
            "uom": _text(line.get("uom")),
            "unit_price": _amount(line.get("unit_price")),
            "net_amount": net,
            "tax_amount": _amount(line.get("line_tax_amount")),
            "gross_amount": gross,
            "amount": net if net is not None else gross,
            "po_line_number": _text(line.get("po_line_number")),
        })
    return rows


def _duplicate_invoice(conn: Connection, params: dict, name: str) -> StoreResult:
    original_id, original_total, paid = conn.execute(FIND_INVOICE, params).fetchone()
    conn.execute(INSERT_DUPLICATE_LOG, {**params, "original_id": original_id})
    differs = original_total != params["grand_total"]
    reason = f"{params['number']} is already stored for {name}"
    if differs:
        reason += f" with a different total ({original_total}, not {params['grand_total']})"
    return StoreResult("duplicate", "invoices", original_id, reason, paid > 0, differs)


def store_document(
    conn: Connection,
    document: dict,
    *,
    upload_id: int | None,
    source_pages: list[int],
    default_currency: str | None = None,
) -> StoreResult:
    """Insert one canonical document; nothing is stored for a duplicate or a rejection.

    An exact duplicate invoice is not stored, but the attempt is written to duplicate_log.
    The new invoice starts as check_status 'unchecked' and review_status 'pending'.
    """
    info = document.get("document_information") or {}
    kind = " ".join(str(info.get("document_type") or "").casefold().split())
    if kind not in ("invoice", "purchase order"):
        reason = f"document type {info.get('document_type')!r} is not stored"
        return StoreResult("rejected", reason=reason)
    is_invoice = kind == "invoice"
    table = "invoices" if is_invoice else "purchase_orders"
    prefix = "invoice" if is_invoice else "po"
    supplier = document.get("supplier_information") or {}
    totals = document.get("financial_information") or {}
    taxes = document.get("tax_information") or {}
    references = (document.get("document_references") or {}).get("purchase_orders") or []

    name = _text(supplier.get("supplier_name"))
    name_key = " ".join(re.sub(r"\W+", " ", (name or "").casefold()).split())
    number = _text(info.get(f"{prefix}_number")) or _text(info.get("document_number"))
    currency = _text(info.get("currency")) or _text(totals.get("currency")) or default_currency
    grand_total = _amount(totals.get("grand_total"))
    if grand_total is None and not is_invoice:
        grand_total = _amount(totals.get("order_total"))
    required = (
        ("supplier name", name_key),
        ("document number", number),
        ("currency", currency),
        ("grand total", grand_total),
    )
    missing = [label for label, value in required if value is None or value == ""]
    if missing:
        return StoreResult("rejected", table, reason="missing " + ", ".join(missing))

    total_tax = _amount(totals.get("total_tax_amount"))
    params = {
        "number": number,
        "date": _date(info.get(f"{prefix}_date")) or _date(info.get("document_date")),
        "due_date": _date((document.get("payment_information") or {}).get("payment_due_date")),
        "po_number": _text(info.get("po_number")) or next(
            (found for found in (_text(ref.get("po_number")) for ref in references) if found),
            None,
        ),
        "currency": currency.upper(),
        "subtotal": _amount(totals.get("subtotal")),
        "total_tax_amount": _amount(taxes.get("total_tax_amount")) if total_tax is None else total_tax,
        "other_charges": _other_charges(totals),
        "grand_total": grand_total,
        "upload_id": upload_id,
        "source_pages": source_pages,
        "document": Jsonb(document),
    }
    with conn.transaction():
        params["vendor_id"] = _vendor_id(conn, name, name_key, supplier)
        document_id = _value(conn, INSERT_INVOICE if is_invoice else INSERT_PURCHASE_ORDER, params)
        if document_id is None:
            if is_invoice:
                return _duplicate_invoice(conn, params, name)
            existing = _value(conn, FIND_PURCHASE_ORDER, params)
            return StoreResult("duplicate", table, existing, f"{number} is already stored for {name}")
        lines = _line_rows(document, document_id)
        if lines:
            conn.cursor().executemany(
                INSERT_INVOICE_LINE if is_invoice else INSERT_PURCHASE_ORDER_LINE, lines
            )
        if not is_invoice:
            conn.execute(LINK_WAITING_INVOICES, {**params, "purchase_order_id": document_id})
    return StoreResult("inserted", table, document_id)


def record_upload(
    conn: Connection, file_name: str, sha256: str, stored_path: str, page_count: int
) -> tuple:
    """Insert or refresh the row for this content; returns (id, status, processed_at)."""
    params = {
        "file_name": file_name,
        "sha256": sha256,
        "stored_path": stored_path,
        "page_count": page_count,
    }
    with conn.transaction():
        row = conn.execute(UPSERT_UPLOAD, params).fetchone()
        return row or conn.execute(FIND_UPLOAD, params).fetchone()


def claim_upload(conn: Connection, upload_id: int) -> tuple | None:
    """Mark an upload as processing; returns (file_name, stored_path), or None if not allowed."""
    return conn.execute(CLAIM_UPLOAD, {"upload_id": upload_id}).fetchone()


def upload_status(conn: Connection, upload_id: int) -> str | None:
    return _value(conn, UPLOAD_STATUS, {"upload_id": upload_id})


def finish_upload(conn: Connection, upload_id: int, extracted: dict, version: str) -> None:
    params = {"upload_id": upload_id, "extracted": Jsonb(extracted), "version": version}
    conn.execute(FINISH_UPLOAD, params)


def fail_upload(
    conn: Connection, upload_id: int, stage: str, message: str, extracted: dict | None = None
) -> None:
    params = {
        "upload_id": upload_id,
        "stage": stage,
        "message": message,
        "extracted": _json(extracted),
    }
    conn.execute(FAIL_UPLOAD, params)


def reference_reused(conn: Connection, invoice_id: int, reference: str) -> bool:
    """True when this vendor already has a live payment with the same reference."""
    params = {"invoice_id": invoice_id, "reference": _text(reference)}
    return bool(_value(conn, REFERENCE_USED, params))


def record_payment(
    conn: Connection,
    invoice_id: int,
    amount,
    paid_on: date,
    method: str,
    reference: str,
    recorded_by: int | None = None,
) -> int:
    """Record a payment on a payable invoice, refusing one that pays more than the balance."""
    params = {
        "invoice_id": invoice_id,
        "paid_on": paid_on,
        "amount": Decimal(str(amount)),
        "method": _text(method),
        "reference": _text(reference),
        "recorded_by": recorded_by,
    }
    if params["amount"] <= 0:
        raise ValueError("a payment must be more than zero")
    if not params["method"] or not params["reference"]:
        raise ValueError("a payment needs a method and a reference")
    with conn.transaction():
        # The row lock makes concurrent payments for one invoice wait for each other.
        row = conn.execute(LOCK_INVOICE, params).fetchone()
        if row is None:
            raise LookupError(f"invoice {invoice_id} does not exist")
        grand_total, check_status, decision = row
        if decision == "rejected":
            raise ValueError(f"invoice {invoice_id} was rejected and cannot be paid")
        if check_status != "matched" and decision != "exception":
            raise ValueError(
                f"invoice {invoice_id} is not payable: checks are {check_status!r} "
                "and it has no approved exception"
            )
        paid = _value(conn, SUM_PAYMENTS, params)
        if paid + params["amount"] > grand_total:
            raise ValueError(
                f"a payment of {params['amount']} exceeds the balance of "
                f"{grand_total - paid} on invoice {invoice_id}"
            )
        return _value(conn, INSERT_PAYMENT, params)


def reverse_payment(
    conn: Connection, payment_id: int, reason: str, reversed_by: int | None = None
) -> None:
    """Mark a payment reversed; the row is kept and the invoice becomes outstanding again."""
    params = {"payment_id": payment_id, "reason": _text(reason), "reversed_by": reversed_by}
    if not params["reason"]:
        raise ValueError("a reversal needs a reason")
    with conn.transaction():
        if _value(conn, REVERSE_PAYMENT, params) is None:
            raise LookupError(f"payment {payment_id} does not exist or is already reversed")