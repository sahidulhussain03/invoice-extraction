import streamlit as st

from validate.helpers.render_pages import MAX_PREVIEW_PAGES, render_pages


def draw(doc):
    for number, image in enumerate(render_pages(doc["data"]), 1):
        st.image(image, width="stretch", alt=f"{doc['name']}, page {number}")
    if doc["pages"] > MAX_PREVIEW_PAGES:
        st.caption(f"Showing the first {MAX_PREVIEW_PAGES} of {doc['pages']} pages.")
