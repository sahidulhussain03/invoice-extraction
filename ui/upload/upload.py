import streamlit as st

from upload.components import fileuploader, grid


def draw():
    """Returns the progress slot, or None when there are no files."""
    fileuploader.draw()
    if not st.session_state.docs:
        return None
    grid.draw()
    with st.container(key="progress"):
        return st.empty()
