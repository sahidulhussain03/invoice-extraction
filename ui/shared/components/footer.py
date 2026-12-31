from contextlib import contextmanager

import streamlit as st


@contextmanager
def footer_bar(status: str):
    """Status text on the left; buttons drawn inside the block sit on the right."""
    with st.container(key="footer", horizontal=True, vertical_alignment="center"):
        st.markdown(status, width="stretch")
        yield
