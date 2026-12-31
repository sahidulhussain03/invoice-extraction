import streamlit as st


def docs_with(*statuses):
    return [d for d in st.session_state.docs.values() if d["status"] in statuses]
