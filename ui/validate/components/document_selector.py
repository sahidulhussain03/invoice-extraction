import streamlit as st


def draw(ids):
    """Returns the chosen document."""
    state = st.session_state
    if state.get("selected_doc") not in ids:
        state.selected_doc = state.last_doc if state.last_doc in ids else ids[0]
    doc_id = st.selectbox(
        "Document",
        ids,
        key="selected_doc",
        format_func=lambda i: f"{state.docs[i]['name']} ({state.docs[i]['status']})",
        label_visibility="collapsed",
    )
    state.last_doc = doc_id  # survives leaving the tab, unlike the widget value
    return state.docs[doc_id]
