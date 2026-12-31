import pypdfium2 as pdfium

from shared.helpers.pdf_lock import pdf_lock


def page_count(data: bytes) -> int:
    with pdf_lock():
        pdf = pdfium.PdfDocument(data)
        try:
            return len(pdf)
        finally:
            pdf.close()
