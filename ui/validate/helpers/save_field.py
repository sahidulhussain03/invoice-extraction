import streamlit as st

from validate.helpers.mark_edited import mark_edited


def save_field(doc_id, key):
    state = st.session_state
    state.docs[doc_id]["values"][key] = state[f"field_{doc_id}_{key}"]
    mark_edited(doc_id)
