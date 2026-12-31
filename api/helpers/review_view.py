"""Flatten the canonical document into the fields and rows the review screen edits."""

import re


def _get(document, path: str):
    node = document
    for part in re.findall(r"[^.\[\]]+", path):
        try:
            node = node[int(part)] if part.isdigit() else node[part]
        except (KeyError, IndexError, TypeError):
            return None
    return node


def review_view(document: dict) -> dict:
    kind = str(_get(document, "document_information.document_type") or "").lower()
    is_order = "purchase order" in kind
    prefix, noun = ("po", "PO") if is_order else ("invoice", "Invoice")
    doubtful = {
        entry["field_path"]
        for entry in document["extraction_metadata"]["field_provenance"]
        if entry["validation_status"] in ("invalid", "review_required")
    }

    def field(key, label, *paths, required=False):
        path = next((p for p in paths if _get(document, p) is not None), paths[0])
        value = _get(document, path)
        return {
            "key": key,
            "label": label,
            "value": "" if value is None else str(value),
            "check": path in doubtful or (required and value is None),
            "required": required,
        }

    info, totals = "document_information", "financial_information"
    fields = [
        field(
            f"{prefix}_number", f"{noun} number",
            f"{info}.{prefix}_number", f"{info}.document_number", required=True,
        ),
        field("vendor", "Vendor", "supplier_information.supplier_name", required=True),
        field(
            f"{prefix}_date", f"{noun} date",
            f"{info}.{prefix}_date", f"{info}.document_date",
        ),
        field("due_date", "Due date", "payment_information.payment_due_date"),
    ]
    if not is_order:
        fields.append(field(
            "po_number", "PO number",
            f"{info}.po_number", "document_references.purchase_orders[0].po_number",
        ))
    fields += [
        field("currency", "Currency", f"{info}.currency", f"{totals}.currency", required=True),
        field(
            "tax", "Tax",
            f"{totals}.total_tax_amount", "tax_information.total_tax_amount",
        ),
        field(
            "total", "Total",
            f"{totals}.grand_total", f"{totals}.order_total", required=True,
        ),
    ]

    line_items = []
    for line in document.get("line_item_information") or []:
        amounts = (line.get(k) for k in ("line_gross_amount", "line_net_amount", "gross_amount"))
        line_items.append({
            "description": line.get("description"),
            "hsn_sac_code": line.get("hsn_sac_code"),
            "quantity": line.get("quantity"),
            "unit_price": line.get("unit_price"),
            "amount": next((a for a in amounts if a is not None), None),
        })
    return {"fields": fields, "line_items": line_items}
