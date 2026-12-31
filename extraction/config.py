from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True)
class ExtractorConfig:
    x_tolerance: float = 2
    y_tolerance: float = 3
    # Share of the shorter height that two words must overlap to share a line.
    line_overlap_ratio: float = 0.5

    snap_tolerance: float = 3
    join_tolerance: float = 3
    intersection_tolerance: float = 5
    edge_merge_tolerance: float = 2
    # Share of a generic table inside the item table that makes it a duplicate.
    table_overlap_ratio: float = 0.5
    # Minimum gap between borderless columns, in median word heights.
    column_gap_ratio: float = 0.6

    min_chars_for_digital: int = 20
    ocr_resolution: int = 300
    ocr_language: str = "eng"
    # Tesseract scale, 0-100.
    ocr_min_word_confidence: float = 40

    max_pages: int = 200
    max_file_size_mb: float = 50

    # "." or ","; None infers it per document.
    decimal_separator: str | None = None
    totals_tolerance: Decimal = Decimal("0.05")
    review_threshold: float = 0.7

    header_synonyms: dict[str, tuple[str, ...]] = field(
        default_factory=lambda: {
            "description": (
                "description", "particulars", "item", "items",
                "product", "details", "goods", "service", "services",
            ),
            "quantity": ("quantity", "qty", "units", "total quantity", "total qty"),
            "unit_price": ("unit price", "unit cost", "price", "rate", "mrp"),
            "amount": (
                "amount", "total", "total price", "total amount",
                "net amount", "line total", "value",
            ),
        }
    )
    # Header cells containing these are never mapped to a field.
    ignored_header_keywords: tuple[str, ...] = (
        "tax", "gst", "cgst", "sgst", "igst", "vat", "discount",
        "code", "hsn", "sku", "no",
    )
    required_fields: tuple[str, ...] = ("description", "amount")
    # A line starting with one of these ends the item table.
    totals_keywords: tuple[str, ...] = (
        "subtotal", "sub total", "sub-total", "total", "grand total",
        "net total", "tax", "gst", "vat", "charges", "amount due",
        "balance due", "amount payable", "amount in words",
    )
