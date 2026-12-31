from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class InvoiceItem(BaseModel):
    description: str = ""
    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    amount: Decimal | None = None
    raw_cells: list[str]


class PageResult(BaseModel):
    page: int
    source: Literal["digital", "ocr", "failed"]
    text: str = ""
    tables: list[list[list[str | None]]] = []
    items: list[InvoiceItem] = []
    warnings: list[str] = []
    confidence: float = 0.0


class ExtractionResult(BaseModel):
    file: str
    pages: list[PageResult] = []
    errors: list[str] = []
    needs_review: bool = True
