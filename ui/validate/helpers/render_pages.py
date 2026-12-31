import pypdfium2 as pdfium
import streamlit as st

from shared.helpers.pdf_lock import pdf_lock

MAX_PREVIEW_PAGES = 20


@st.cache_data(max_entries=20, show_spinner=False)
def render_pages(data: bytes) -> list:
    with pdf_lock():
        pdf = pdfium.PdfDocument(data)
        try:
            count = min(len(pdf), MAX_PREVIEW_PAGES)
            return [pdf[i].render(scale=1.6).to_pil() for i in range(count)]
        finally:
            pdf.close()
