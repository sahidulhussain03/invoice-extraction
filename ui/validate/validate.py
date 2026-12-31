import streamlit as st

from shared.constants import APPROVED, EXTRACTED
from shared.helpers.docs_with import docs_with
from validate.components import document_selector, fields_form, line_items, pdf_viewer


def draw():
    """Returns the document being validated, or None."""
    ready = docs_with(EXTRACTED, APPROVED)
    if not ready:
        st.info("Nothing to validate yet. Add PDFs and extract them on the Upload tab.")
        return None

    left, right = st.columns(2, gap="small", vertical_alignment="center")
    with left:
        doc = document_selector.draw([d["id"] for d in ready])
    with right:
        st.markdown("**Extracted data**  \u00a0 * required")

    left, right = st.columns(2, gap="small")
    with left, st.container(key="pdf_panel", border=True):
        pdf_viewer.draw(doc)
    with right, st.container(key="data_panel", border=True):
        fields_form.draw(doc)
        line_items.draw(doc)
    return doc
