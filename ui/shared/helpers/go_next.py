import streamlit as st

from shared.constants import TABS


def go_next():
    state = st.session_state
    state.tab = TABS[TABS.index(state.tab) + 1]
