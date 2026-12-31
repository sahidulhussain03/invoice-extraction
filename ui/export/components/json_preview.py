import streamlit as st


def draw(payload):
    st.markdown("**Data to submit**")
    with st.container(key="json_panel", border=True):
        st.json(payload)
