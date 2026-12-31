import pypdfium2 as pdfium

from api.helpers.pdf_lock import PDF_LOCK


def count_pages(data: bytes) -> int | None:
    """Returns None when the bytes cannot be opened as a PDF."""
    with PDF_LOCK:
        try:
            pdf = pdfium.PdfDocument(data)
        except pdfium.PdfiumError:
            return None
        try:
            return len(pdf)
        finally:
            pdf.close()
