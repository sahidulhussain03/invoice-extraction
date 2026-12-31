"""The read and map stages of extraction."""

from pathlib import Path

from api.helpers.pdf_lock import PDF_LOCK
from extraction.mapping.mapper import CanonicalMapper, MappingResult
from extraction.models import ExtractionResult
from extraction.pdf_extractor import PDFExtractor

EXTRACTOR_VERSION = "notebook-1"


class ExtractionFailed(Exception):
    """A failure whose message is safe to show to the user."""


def read_pdf(path: Path, file_name: str) -> ExtractionResult:
    with PDF_LOCK:  # OCR renders pages with PDFium
        result = PDFExtractor().extract(path)
    result.file = file_name  # the stored file is named after its hash
    if not any(page.text for page in result.pages):
        raise ExtractionFailed("No readable text (scanned pages need Tesseract installed)")
    return result


def map_document(result: ExtractionResult) -> MappingResult:
    try:
        mapper = CanonicalMapper()
    except RuntimeError as exc:  # the API key is missing
        raise ExtractionFailed(str(exc)) from None
    mapping = mapper.map(result)
    if mapping.failed_sections:
        raise ExtractionFailed("; ".join(i for i in mapping.issues if "not mapped" in i))
    return mapping
