"""Check each mapped value against the page text and record where it came from."""

import copy
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from extraction.mapping.conform import as_decimal, iter_leaves, squash
from extraction.parsing import find_numbers

# Normalised codes that rarely appear on the page as written.
DERIVED_KEYS = {"currency", "country_code", "language", "document_type", "document_subtype"}

_AMOUNT_KEY_RE = re.compile(
    r"amount|total|charges|_rate$|unit_price|^quantity$|price_basis_quantity|_paid$|balance_due"
)
_DATE_KEY_RE = re.compile(r"_date$|^service_period_(?:start|end)$")
_NUMERIC_DATE_RE = re.compile(r"\b(\d{1,4})[-/.](\d{1,2})[-/.](\d{1,4})\b")
_NAMED_DATE_RE = re.compile(
    r"\b(?:(\d{1,2})(?:st|nd|rd|th)?[\s,.-]+([A-Za-z]{3,9})"
    r"|([A-Za-z]{3,9})[\s.]+(\d{1,2})(?:st|nd|rd|th)?)[\s,.-]+(\d{4}|\d{2})\b"
)
_MONTHS = {
    name: number
    for number, name in enumerate(
        ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"),
        start=1,
    )
}


@dataclass
class PageEvidence:
    page: int
    text: str
    numbers: set[Decimal]
    dates: set[date]


def find_dates(text: str) -> set[date]:
    triples = []
    for first, second, third in _NUMERIC_DATE_RE.findall(text):
        first, second, third = int(first), int(second), int(third)
        if first > 31:
            triples.append((first, second, third))
        else:
            # Day-first and month-first are both kept; the page cannot tell them apart.
            triples += [(third, second, first), (third, first, second)]
    for day_a, month_a, month_b, day_b, year in _NAMED_DATE_RE.findall(text):
        month = _MONTHS.get((month_a or month_b)[:3].lower())
        if month:
            triples.append((int(year), month, int(day_a or day_b)))
    found = set()
    for year, month, day in triples:
        try:
            found.add(date(year + 2000 if year < 100 else year, month, day))
        except ValueError:
            continue
    return found


def _verify(name: str, value, evidence: list[PageEvidence]) -> tuple[str, int | None]:
    """Check a mapped value against the page text it should have come from."""

    def first_page(found) -> int | None:
        return next((page.page for page in evidence if found(page)), None)

    if isinstance(value, bool):
        return "not_verified", None
    if _DATE_KEY_RE.search(name):
        try:
            wanted = date.fromisoformat(str(value))
        except ValueError:
            return "invalid", None
        page = first_page(lambda page: wanted in page.dates)
    elif _AMOUNT_KEY_RE.search(name) and as_decimal(value) is None:
        return "invalid", None
    elif isinstance(value, (int, float)):
        number = abs(as_decimal(value))
        page = first_page(lambda page: number in page.numbers)
    else:
        needle = squash(str(value))
        page = first_page(lambda page: f" {needle} " in page.text)
        if page is None:
            words = needle.split()
            scattered = words and any(
                all(f" {word} " in page.text for word in words) for page in evidence
            )
            if name in DERIVED_KEYS or scattered:
                return "not_verified", None
    return ("valid", page) if page is not None else ("review_required", None)


def build_provenance(
    blank: dict,
    mapped: dict,
    evidence: list[PageEvidence],
    separator: str,
    issues: list[str],
) -> list[dict]:
    """One entry per mapped value; amounts given as text are converted in place."""
    entries = []
    for path, node, key in iter_leaves(mapped):
        extracted = node[key]
        if extracted is None or node is mapped:
            continue
        name = key if isinstance(key, str) else ""
        if _AMOUNT_KEY_RE.search(name) and isinstance(extracted, str):
            numbers = find_numbers(extracted, separator)
            if numbers:
                whole = numbers[0] == numbers[0].to_integral_value()
                node[key] = int(numbers[0]) if whole else float(numbers[0])
        status, page = _verify(name, node[key], evidence)
        if status == "invalid":
            kind = "date" if _DATE_KEY_RE.search(name) else "number"
            issues.append(f"{path}: {node[key]!r} is not a valid {kind}")
        entry = copy.deepcopy(blank)
        entry.update(
            field_path=path,
            extracted_value=extracted,
            normalized_value=node[key],
            original_text=extracted if status == "valid" and isinstance(extracted, str) else None,
            source_page=page,
            extraction_method="llm",
            validation_status=status,
        )
        entries.append(entry)
    return entries
