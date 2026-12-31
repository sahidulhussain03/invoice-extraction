"""Fake backend. Replace the bodies of extract() and submit() with real calls.

app.py imports nothing else from the backend, so keeping these two signatures
and return shapes is all that is needed. Raise any exception to report a
failure; its message is shown to the user.
"""

import hashlib
import time


def extract(file_name: str, pdf_bytes: bytes) -> dict:
    """Extract data from one PDF.

    Returns:
        fields: list of {key, label, value, confidence (0-1), required}.
                The form is built from this list, so any fields work.
        line_items: list of flat dicts sharing the same keys (may be empty).
    """
    time.sleep(0.7)
    if "fail" in file_name.lower():  # lets you see the error state
        raise RuntimeError("Simulated extraction failure")

    # Derived from the content, so the same file always gives the same data.
    seed = int(hashlib.sha256(pdf_bytes).hexdigest()[:8], 16)
    vendors = ["Northwind Traders", "Contoso Ltd", "Fabrikam Inc", "Adventure Works"]
    items = [
        {
            "description": name,
            "quantity": (seed >> i) % 9 + 1,
            "unit_price": float((seed >> (i + 3)) % 400 + 25),
        }
        for i, name in enumerate(["Consulting hours", "Software licence", "Support plan"])
    ]
    subtotal = sum(i["quantity"] * i["unit_price"] for i in items)
    tax = subtotal * 0.18

    def field(key, label, value, confidence, required=False):
        return {
            "key": key,
            "label": label,
            "value": value,
            "confidence": confidence,
            "required": required,
        }

    return {
        "fields": [
            field("invoice_number", "Invoice number", f"INV-{seed % 100000:05d}", 0.98, True),
            field("vendor", "Vendor", vendors[seed % len(vendors)], 0.95, True),
            field("invoice_date", "Invoice date", f"2026-11-{seed % 28 + 1:02d}", 0.93, True),
            field("due_date", "Due date", f"2026-12-{seed % 28 + 1:02d}", 0.71),
            field("po_number", "PO number", "", 0.32),
            field("currency", "Currency", "USD", 0.99, True),
            field("tax", "Tax", f"{tax:.2f}", 0.88),
            field("total", "Total", f"{subtotal + tax:.2f}", 0.97, True),
        ],
        "line_items": items,
    }


def submit(documents: list[dict]) -> dict:
    """Send approved documents: [{file_name, fields: {key: value}, line_items}].

    Returns: {reference: str}
    """
    time.sleep(0.8)
    return {"reference": f"BATCH-{int(time.time())}"}
