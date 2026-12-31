import pandas as pd
import streamlit as st

from shared.constants import FAILED, ROW_HEIGHT
from upload.helpers.remove_file import remove_file
from upload.helpers.retry_file import retry_file

VISIBLE_ROWS = 5


def draw():
    state = st.session_state
    ids = list(state.docs)
    st.markdown(f"**Files ({len(ids)})**")
    table = pd.DataFrame(
        [
            {
                "File": d["name"],
                "Pages": d["pages"],
                "Size (KB)": round(len(d["data"]) / 1024, 1),
                "Upload": "Uploaded" if d["uploaded"] else "Not uploaded",
                "Extraction": d["status"],
                "Message": d["note"],
                "Retry": "Retry" if d["status"] == FAILED else None,
                "Remove": "Remove",
            }
            for d in state.docs.values()
        ]
    )
    key = f"files_{state.grid_version}"
    if key not in state:  # first draw, or back from another tab
        state.grid_default = [ids.index(i) for i in state.selected_ids if i in ids]
    event = st.dataframe(
        table,
        key=key,
        on_select="rerun",
        selection_mode="multi-row",  # draws checkboxes as first column
        selection_default={"selection": {"rows": state.grid_default}},
        hide_index=True,
        row_height=ROW_HEIGHT,
        height=ROW_HEIGHT * (VISIBLE_ROWS + 1) + 2,  # header + 5 rows + border
        column_config={
            "File": st.column_config.TextColumn(width=120),
            "Pages": st.column_config.NumberColumn(width=55),
            "Size (KB)": st.column_config.NumberColumn(width=70),
            "Upload": st.column_config.TextColumn(width=90),
            "Extraction": st.column_config.TextColumn(width=115),
            "Message": st.column_config.TextColumn(width=170),
            "Retry": st.column_config.ButtonColumn(
                type="tertiary", key="retry_click", on_click=retry_file, width=55
            ),
            "Remove": st.column_config.ButtonColumn(
                type="tertiary", key="remove_click", on_click=remove_file, width=70
            ),
        },
        placeholder="",
        alt="Uploaded PDF files with their extraction status. Select files to extract.",
    )
    state.selected_ids = [ids[row] for row in event.selection.rows if row < len(ids)]
    if state.selected_ids:
        state.last_doc = state.selected_ids[0]
