import streamlit as st

from shared.constants import EXTRACTED


def mark_edited(doc_id):
    st.session_state.docs[doc_id]["status"] = EXTRACTED
    st.session_state.reference = None
