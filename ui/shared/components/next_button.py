import streamlit as st

from shared.helpers.go_next import go_next


def draw(enabled: bool):
    st.button("Next", type="primary", size="small", disabled=not enabled, on_click=go_next)
