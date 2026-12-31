"""Page ingestion: words and ruled lines from digital pages, OCR for scanned ones."""

import logging
from dataclasses import dataclass, field

import pytesseract

from extraction.config import ExtractorConfig

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Word:
    text: str
    x0: float
    x1: float
    top: float
    bottom: float
    confidence: float = 1.0


@dataclass
class Line:
    words: list[Word]
    top: float
    bottom: float

    @property
    def text(self) -> str:
        return " ".join(word.text for word in self.words)

    @property
    def middle(self) -> float:
        return (self.top + self.bottom) / 2


@dataclass
class PageData:
    number: int
    source: str
    bbox: tuple[float, float, float, float] = (0, 0, 0, 0)
    words: list[Word] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)
    vertical_edges: list[tuple[float, float, float]] = field(default_factory=list)
    tables: list[tuple[tuple[float, float, float, float], list]] = field(
        default_factory=list
    )
    warnings: list[str] = field(default_factory=list)


def group_lines(words: list[Word], min_overlap: float) -> list[Line]:
    lines: list[Line] = []
    for word in sorted(words, key=lambda w: (w.top, w.x0)):
        best, best_overlap = None, min_overlap
        for line in lines:
            shared = min(line.bottom, word.bottom) - max(line.top, word.top)
            shortest = min(line.bottom - line.top, word.bottom - word.top)
            overlap = shared / shortest if shortest > 0 else 0.0
            if overlap >= best_overlap:
                best, best_overlap = line, overlap
        if best is None:
            lines.append(Line([word], word.top, word.bottom))
        else:
            best.words.append(word)
            best.top = min(best.top, word.top)
            best.bottom = max(best.bottom, word.bottom)
    for line in lines:
        line.words.sort(key=lambda w: w.x0)
    return sorted(lines, key=lambda line: line.top)


class PageLoader:
    def __init__(self, config: ExtractorConfig):
        self.config = config
        self.table_settings = {
            "vertical_strategy": "lines",
            "horizontal_strategy": "lines",
            "snap_tolerance": config.snap_tolerance,
            "join_tolerance": config.join_tolerance,
            "intersection_tolerance": config.intersection_tolerance,
        }

    def load(self, page, number: int) -> PageData:
        cfg = self.config
        data = PageData(number, "digital", bbox=page.bbox)
        raw_words = page.extract_words(
            x_tolerance=cfg.x_tolerance, y_tolerance=cfg.y_tolerance
        )
        if sum(len(word["text"]) for word in raw_words) >= cfg.min_chars_for_digital:
            data.words = [
                Word(w["text"], w["x0"], w["x1"], w["top"], w["bottom"])
                for w in raw_words
            ]
            data.tables = [
                (table.bbox, table.extract())
                for table in page.find_tables(table_settings=self.table_settings)
            ]
        else:
            data.source = "ocr"
            data.words, dropped = self._ocr_words(page)
            if dropped:
                data.warnings.append(f"{dropped} low-confidence OCR words dropped")
        data.lines = group_lines(data.words, cfg.line_overlap_ratio)
        data.vertical_edges = [
            (edge["x0"], edge["top"], edge["bottom"])
            for edge in page.edges
            if edge.get("orientation") == "v"
        ]
        page.close()
        return data

    def _ocr_words(self, page) -> tuple[list[Word], int]:
        cfg = self.config
        image = page.to_image(resolution=cfg.ocr_resolution).original
        data = pytesseract.image_to_data(
            image, lang=cfg.ocr_language, output_type=pytesseract.Output.DICT
        )
        scale = float(page.width) / image.width
        x_offset, y_offset = page.bbox[0], page.bbox[1]
        words, dropped = [], 0
        for text, left, top, width, height, confidence in zip(
            data["text"], data["left"], data["top"],
            data["width"], data["height"], data["conf"],
        ):
            text = text.strip()
            if not text:
                continue
            confidence = float(confidence)
            if confidence < cfg.ocr_min_word_confidence:
                dropped += 1
                continue
            words.append(
                Word(
                    text,
                    x_offset + left * scale,
                    x_offset + (left + width) * scale,
                    y_offset + top * scale,
                    y_offset + (top + height) * scale,
                    confidence / 100,
                )
            )
        return words, dropped
