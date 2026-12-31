import streamlit as st


def remove_file():
    state = st.session_state
    doc_id = list(state.docs)[state.remove_click.row]
    del state.docs[doc_id]
    state.grid_version += 1  # row numbers shifted, so rebuild the selection
    state.reference = None
