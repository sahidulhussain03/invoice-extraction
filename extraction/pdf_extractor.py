"""Run page ingestion and item-table extraction over a whole PDF."""

import logging
from decimal import Decimal
from pathlib import Path

import pdfplumber

from extraction.config import ExtractorConfig
from extraction.item_table import Columns, ItemTable, ItemTableExtractor
from extraction.models import ExtractionResult, InvoiceItem, PageResult
from extraction.page_loader import PageData, PageLoader
from extraction.parsing import find_numbers, infer_decimal_separator

logger = logging.getLogger(__name__)


class PDFExtractor:
    def __init__(self, config: ExtractorConfig | None = None):
        self.config = config or ExtractorConfig()
        self._loader = PageLoader(self.config)
        self._tables = ItemTableExtractor(self.config)

    def extract(self, pdf_path: str | Path, password: str | None = None) -> ExtractionResult:
        cfg = self.config
        path = Path(pdf_path)
        result = ExtractionResult(file=path.name)

        error = self._validation_error(path)
        if error is None:
            try:
                pages = self._load_pages(path, password)
            except Exception as exc:  # pdfminer raises many unrelated types
                if "password" in repr(exc).lower():
                    error = "PDF is encrypted: password missing or incorrect"
                else:
                    error = f"could not read PDF: {type(exc).__name__}: {exc}"
        if error is not None:
            logger.error("%s: %s", path.name, error)
            result.errors.append(error)
            return result

        separator = cfg.decimal_separator or infer_decimal_separator(
            word.text for page in pages for word in page.words
        )
        carried = None
        stated_totals: list[Decimal] = []
        totals_page = None
        for page in pages:
            page_result, table = self._page_result(page, carried, separator)
            result.pages.append(page_result)
            carried = table.columns if table and table.is_open else None
            if table and table.total_lines:
                totals_page = page_result
                stated_totals += [
                    number
                    for line in table.total_lines
                    for number in find_numbers(line, separator)
                ]

        amounts = [
            item.amount
            for page_result in result.pages
            for item in page_result.items
            if item.amount is not None
        ]
        totals_mismatch = bool(amounts and stated_totals) and not any(
            abs(sum(amounts) - total) <= cfg.totals_tolerance for total in stated_totals
        )
        if totals_mismatch:
            totals_page.warnings.append(
                f"item amounts sum to {sum(amounts)} but no stated total matches"
            )
        if not any(page_result.items for page_result in result.pages):
            result.errors.append("no line items were found")
        result.needs_review = (
            bool(result.errors)
            or totals_mismatch
            or any(p.confidence < cfg.review_threshold for p in result.pages)
        )
        logger.info(
            "%s: %d pages, %d items, %d warnings, needs_review=%s",
            path.name,
            len(result.pages),
            sum(len(p.items) for p in result.pages),
            sum(len(p.warnings) for p in result.pages),
            result.needs_review,
        )
        return result

    def _validation_error(self, path: Path) -> str | None:
        if not path.is_file():
            return "file not found"
        if path.suffix.lower() != ".pdf":
            return "file does not have a .pdf extension"
        size_mb = path.stat().st_size / 1_048_576
        if size_mb > self.config.max_file_size_mb:
            return f"file is {size_mb:.1f} MB; the limit is {self.config.max_file_size_mb} MB"
        with path.open("rb") as handle:
            if b"%PDF-" not in handle.read(1024):
                return "file does not contain a PDF header"
        return None

    def _load_pages(self, path: Path, password: str | None) -> list[PageData]:
        with pdfplumber.open(path, password=password) as pdf:
            if len(pdf.pages) > self.config.max_pages:
                raise ValueError(
                    f"{len(pdf.pages)} pages; the limit is {self.config.max_pages}"
                )
            return [
                self._load_page(page, number)
                for number, page in enumerate(pdf.pages, start=1)
            ]

    def _load_page(self, page, number: int) -> PageData:
        try:
            return self._loader.load(page, number)
        except Exception as exc:  # one unreadable page must not abort the document
            logger.exception("page %d could not be read", number)
            message = f"page could not be read: {type(exc).__name__}: {exc}"
            return PageData(number, "failed", warnings=[message])

    def _page_result(
        self, page: PageData, carried: Columns | None, separator: str
    ) -> tuple[PageResult, ItemTable | None]:
        cfg = self.config
        if not page.words:
            if page.source != "failed":
                page.warnings.append("no text found on the page")
            failed = PageResult(
                page=page.number, source=page.source, warnings=page.warnings
            )
            return failed, None

        table = self._tables.extract(page, carried)
        scores = [sum(word.confidence for word in page.words) / len(page.words)]
        items: list[InvoiceItem] = []
        if table:
            items, parse_rate = self._build_items(table, separator, page.warnings)
            mapped = sum(name in table.columns.fields for name in cfg.required_fields)
            scores += [mapped / len(cfg.required_fields), parse_rate]
        result = PageResult(
            page=page.number,
            source=page.source,
            text="\n".join(line.text for line in page.lines),
            tables=[
                rows
                for bbox, rows in page.tables
                if table is None
                or self._overlap_ratio(bbox, table.region) < cfg.table_overlap_ratio
            ],
            items=items,
            warnings=page.warnings,
            confidence=round(min(scores), 3),
        )
        return result, table

    @staticmethod
    def _build_items(
        table: ItemTable, separator: str, warnings: list[str]
    ) -> tuple[list[InvoiceItem], float]:
        items, attempted, parsed = [], 0, 0
        for row_number, cells in enumerate(table.rows, start=1):
            values = {}
            for name, index in table.columns.fields.items():
                cell = cells[index]
                if name == "description":
                    values[name] = cell
                elif cell:
                    attempted += 1
                    numbers = find_numbers(cell, separator)
                    if numbers:
                        values[name] = numbers[0]
                        parsed += 1
                    else:
                        warnings.append(
                            f"row {row_number}: could not parse {name} from {cell!r}"
                        )
            items.append(InvoiceItem(raw_cells=cells, **values))
        if not items:
            warnings.append("item table header found but it has no rows")
        return items, parsed / attempted if attempted else 0.0

    @staticmethod
    def _overlap_ratio(bbox: tuple, region: tuple) -> float:
        width = min(bbox[2], region[2]) - max(bbox[0], region[0])
        height = min(bbox[3], region[3]) - max(bbox[1], region[1])
        area = (bbox[2] - bbox[0]) * (bbox[3] - bbox[1])
        return max(width, 0) * max(height, 0) / area if area > 0 else 0.0
