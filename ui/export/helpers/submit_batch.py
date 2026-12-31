import streamlit as st

from shared import backend


def submit_batch(payload):
    try:
        with st.spinner("Submitting"):
            st.session_state.reference = backend.submit(payload)["reference"]
    except Exception as error:
        st.error(f"Submission failed: {error}")
    else:
        st.rerun()
