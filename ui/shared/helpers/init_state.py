import streamlit as st

from shared.constants import UPLOAD


def init_state():
    state = st.session_state
    state.setdefault("docs", {})  # id -> document, in upload order
    state.setdefault("upload_errors", [])
    state.setdefault("uploader_version", 0)
    state.setdefault("grid_version", 0)
    state.setdefault("selected_ids", [])  # files ticked on Upload
    state.setdefault("last_doc", None)  # opened first on Validate
    state.setdefault("reference", None)
    state.setdefault("tab", UPLOAD)
    if "next_doc" in state:  # set by approve, applied before the selector is drawn
        state.selected_doc = state.pop("next_doc")
