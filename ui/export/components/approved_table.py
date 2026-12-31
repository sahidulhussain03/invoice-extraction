import pandas as pd
import streamlit as st

from shared.constants import ROW_HEIGHT


def draw(payload):
    st.markdown(f"**Approved documents ({len(payload)})**")
    st.dataframe(
        pd.DataFrame(
            [{"File": d["file_name"], "Line items": len(d["line_items"])} for d in payload]
        ),
        hide_index=True,
        row_height=ROW_HEIGHT,
        height=min(len(payload) + 1, 14) * ROW_HEIGHT + 2,
        alt="Approved documents ready to submit",
    )
    if st.session_state.reference:
        st.success(f"Submitted. Reference: {st.session_state.reference}")
