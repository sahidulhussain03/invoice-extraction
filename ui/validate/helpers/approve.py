import streamlit as st

from shared.constants import APPROVED, EXTRACTED
from shared.helpers.docs_with import docs_with


def approve(doc):
    doc["status"] = APPROVED
    waiting = docs_with(EXTRACTED)
    if waiting:
        st.session_state.next_doc = waiting[0]["id"]
    st.rerun()
