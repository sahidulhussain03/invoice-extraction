import streamlit as st

from shared.helpers.load_extraction import load_extraction


def reset_doc(doc_id):
    state = st.session_state
    doc = state.docs[doc_id]
    load_extraction(doc)
    for key, value in doc["values"].items():
        state[f"field_{doc_id}_{key}"] = value
    state.reference = None
