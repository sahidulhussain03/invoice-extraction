import streamlit as st


def retry_file():
    # Run later by the footer, where the progress bar can be drawn.
    state = st.session_state
    state.retry_id = list(state.docs)[state.retry_click.row]
