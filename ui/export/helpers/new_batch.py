import streamlit as st

from shared.constants import UPLOAD


def new_batch():
    state = st.session_state
    state.docs = {}
    state.selected_ids = []
    state.reference = None
    state.upload_errors = []
    state.tab = UPLOAD
