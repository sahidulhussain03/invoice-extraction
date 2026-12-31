import streamlit as st

from export.helpers.new_batch import new_batch
from export.helpers.submit_batch import submit_batch
from shared.components.footer import footer_bar
from shared.helpers.status_summary import status_summary


def draw(payload):
    submitted = st.session_state.reference is not None
    with footer_bar(status_summary()):
        if st.button("Submit", size="small", disabled=not payload or submitted):
            submit_batch(payload)
        st.button(
            "New batch", type="primary", size="small", disabled=not submitted, on_click=new_batch
        )
