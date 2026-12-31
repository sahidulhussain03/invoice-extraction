import streamlit as st

from shared.components import next_button
from shared.components.footer import footer_bar
from shared.constants import APPROVED, EXTRACTED, FAILED, PENDING
from shared.helpers.docs_with import docs_with
from shared.helpers.status_summary import status_summary
from upload.helpers.run_extraction import run_extraction
from upload.helpers.upload_files import upload_files


def draw(slot):
    state = st.session_state
    status = status_summary()
    if state.upload_errors:
        status += f" | :red[Not added: {'; '.join(state.upload_errors)}]"

    with footer_bar(status):
        waiting = [d for d in docs_with(PENDING, FAILED) if d["uploaded"]]
        selected = [d for d in waiting if d["id"] in state.selected_ids]
        retry_id = state.pop("retry_id", None)
        if retry_id in state.docs:
            run_extraction(slot, [state.docs[retry_id]])
        st.button(
            "Upload files",
            size="small",
            disabled=all(d["uploaded"] for d in state.docs.values()),
            on_click=upload_files,
        )
        if st.button("Extract selected", size="small", disabled=not selected):
            run_extraction(slot, selected)
        if st.button("Extract all", size="small", disabled=not waiting):
            run_extraction(slot, waiting)
        next_button.draw(bool(docs_with(EXTRACTED, APPROVED)))
