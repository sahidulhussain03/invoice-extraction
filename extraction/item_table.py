"""Find the line-item table on a page and split it into rows."""

import re
from bisect import bisect_right
from collections.abc import Iterable
from dataclasses import dataclass
from statistics import median

from extraction.config import ExtractorConfig
from extraction.page_loader import Line, PageData, Word
from extraction.parsing import NUMBER_RE

NUMERIC_FIELDS = ("quantity", "unit_price", "amount")

_VALUE_WORD_RE = re.compile(r"[^\w%]*\d[\d.,]*[^\w%]*$")
_STATED_TOTAL_RE = re.compile(r"\b(?:sub\s*-?\s*)?total\b", re.IGNORECASE)


def column_index(boundaries: list[float], word: Word) -> int | None:
    index = bisect_right(boundaries, (word.x0 + word.x1) / 2) - 1
    return index if 0 <= index < len(boundaries) - 1 else None


@dataclass
class Header:
    words: list[Word]
    top: float
    bottom: float
    score: tuple[int, int]


@dataclass
class Columns:
    boundaries: list[float]
    fields: dict[str, int]


@dataclass
class ItemTable:
    columns: Columns
    region: tuple[float, float, float, float]
    rows: list[list[str]]
    is_open: bool
    total_lines: list[str]


class ItemTableExtractor:
    def __init__(self, config: ExtractorConfig):
        self.config = config
        synonyms = sorted(
            (
                (synonym, name)
                for name, group in config.header_synonyms.items()
                for synonym in group
            ),
            key=lambda pair: len(pair[0]),
            reverse=True,
        )
        # Longest synonym first, so "total price" wins over "price".
        self._field_patterns = [
            (name, self._keyword_pattern([synonym])) for synonym, name in synonyms
        ]
        self._ignored_pattern = self._keyword_pattern(config.ignored_header_keywords)
        self._totals_pattern = self._keyword_pattern(
            config.totals_keywords, prefix=r"\W*"
        )

    @staticmethod
    def _keyword_pattern(keywords: Iterable[str], prefix: str = r"\b") -> re.Pattern:
        alternatives = "|".join(re.escape(keyword) for keyword in keywords)
        return re.compile(rf"{prefix}(?:{alternatives})\b", re.IGNORECASE)

    def extract(self, page: PageData, carried: Columns | None) -> ItemTable | None:
        header = self._find_header(page.lines)
        if header is None and carried is None:
            return None
        start = header.bottom if header else page.bbox[1]
        totals = next(
            (
                line for line in page.lines
                if line.middle >= start and self._totals_pattern.match(line.text)
            ),
            None,
        )
        end = totals.top if totals else page.bbox[3]

        columns = carried
        if header:
            boundaries = self._ruled_boundaries(page, header)
            columns = self._map_columns(boundaries, header)
            if len(columns.fields) >= 2:
                box_bottom = self._ruled_bottom(page, boundaries, header)
                if box_bottom > header.bottom + self.config.edge_merge_tolerance:
                    end = min(end, box_bottom)
            else:
                body = [line for line in page.lines if start <= line.middle < end]
                columns = self._map_columns(
                    self._gap_boundaries(page, header, body), header
                )
            if len(columns.fields) < 2:
                page.warnings.append(
                    "item table header found but its columns could not be resolved"
                )
                return None

        body = [line for line in page.lines if start <= line.middle < end]
        rows = self._build_rows(body, columns)
        if header is None:
            if not rows:
                return None
            page.warnings.append("item table continued from the previous page")
        below = [line for line in page.lines if line.middle >= end]
        return ItemTable(
            columns=columns,
            region=(
                columns.boundaries[0],
                header.top if header else start,
                columns.boundaries[-1],
                end,
            ),
            rows=rows,
            is_open=totals is None and not below,
            total_lines=[
                line.text for line in below if _STATED_TOTAL_RE.search(line.text)
            ],
        )

    def _header_fields(self, text: str) -> set[str]:
        found = set()
        for name, pattern in self._field_patterns:
            text, count = pattern.subn(" ", text)
            if count:
                found.add(name)
        return found

    def _find_header(self, lines: list[Line]) -> Header | None:
        best = None
        for index, line in enumerate(lines):
            candidates = [[line]]
            if index + 1 < len(lines):
                following = lines[index + 1]
                # A header wrapped over two lines.
                if following.top - line.bottom <= line.bottom - line.top:
                    candidates.append([line, following])
            for group in candidates:
                words = [word for part in group for word in part.words]
                if any(_VALUE_WORD_RE.match(word.text) for word in words):
                    continue
                fields = self._header_fields(" ".join(part.text for part in group))
                score = (len(fields), -len(group))
                if len(fields) >= 2 and (best is None or score > best.score):
                    best = Header(words, group[0].top, group[-1].bottom, score)
        return best

    def _ruled_boundaries(self, page: PageData, header: Header) -> list[float]:
        tolerance = self.config.edge_merge_tolerance
        crossing = sorted(
            x for x, top, bottom in page.vertical_edges
            if top <= header.top + tolerance and bottom >= header.bottom - tolerance
        )
        merged: list[float] = []
        for x in crossing:
            if not merged or x - merged[-1] > tolerance:
                merged.append(x)
        left = min(word.x0 for word in header.words)
        right = max(word.x1 for word in header.words)
        # Only the nearest edge on each side, so page borders are left out.
        outer_left = [x for x in merged if x <= left][-1:] or [page.bbox[0]]
        outer_right = [x for x in merged if x >= right][:1] or [page.bbox[2]]
        return outer_left + [x for x in merged if left < x < right] + outer_right

    def _ruled_bottom(
        self, page: PageData, boundaries: list[float], header: Header
    ) -> float:
        tolerance = self.config.edge_merge_tolerance
        bottom = header.bottom
        for x, top, edge_bottom in sorted(page.vertical_edges, key=lambda e: e[1]):
            on_boundary = any(abs(x - boundary) <= tolerance for boundary in boundaries)
            if on_boundary and top <= bottom + tolerance:
                bottom = max(bottom, edge_bottom)
        return bottom

    def _gap_boundaries(
        self, page: PageData, header: Header, body: list[Line]
    ) -> list[float]:
        # Lines without a number are notes or wrapped text that would bridge columns.
        words = header.words + [
            word for line in body if NUMBER_RE.search(line.text) for word in line.words
        ]
        gap = self.config.column_gap_ratio * median(w.bottom - w.top for w in words)
        clusters: list[list[float]] = []
        for word in sorted(words, key=lambda w: w.x0):
            if clusters and word.x0 - clusters[-1][1] <= gap:
                clusters[-1][1] = max(clusters[-1][1], word.x1)
            else:
                clusters.append([word.x0, word.x1])
        inner = [
            (left[1] + right[0]) / 2 for left, right in zip(clusters, clusters[1:])
        ]
        return [page.bbox[0]] + inner + [page.bbox[2]]

    def _map_columns(self, boundaries: list[float], header: Header) -> Columns:
        cells: dict[int, list[str]] = {}
        for word in header.words:
            index = column_index(boundaries, word)
            if index is not None:
                cells.setdefault(index, []).append(word.text)
        fields: dict[str, int] = {}
        for index in sorted(cells):
            text = " ".join(cells[index])
            if self._ignored_pattern.search(text):
                continue
            name = next(
                (name for name, pattern in self._field_patterns if pattern.search(text)),
                None,
            )
            # The rightmost amount column is the line total.
            if name and (name == "amount" or name not in fields):
                fields[name] = index
        return Columns(boundaries, fields)

    @staticmethod
    def _build_rows(lines: list[Line], columns: Columns) -> list[list[str]]:
        numeric_columns = [
            index for name, index in columns.fields.items() if name in NUMERIC_FIELDS
        ]
        rows: list[list[str]] = []
        for line in lines:
            cells = [""] * (len(columns.boundaries) - 1)
            for word in line.words:
                index = column_index(columns.boundaries, word)
                if index is not None:
                    cells[index] = f"{cells[index]} {word.text}".strip()
            if any(NUMBER_RE.search(cells[index]) for index in numeric_columns):
                rows.append(cells)
            elif rows:
                # A wrapped cell: fold it into the row above.
                rows[-1] = [f"{a} {b}".strip() for a, b in zip(rows[-1], cells)]
        return rows
