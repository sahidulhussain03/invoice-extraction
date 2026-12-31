import streamlit as st

from shared.constants import ROW_HEIGHT
from validate.helpers.mark_edited import mark_edited


def draw(doc):
    if doc["items"].empty and not doc["result"]["line_items"]:
        return
    st.markdown("**Line items**")
    editor_key = f"items_{doc['id']}_{doc['editor_version']}"
    if editor_key not in st.session_state:  # first draw, or back from another tab
        doc["items_base"] = doc["items"]
    doc["items"] = st.data_editor(
        doc["items_base"],
        key=editor_key,
        num_rows="dynamic",
        hide_index=True,
        row_height=ROW_HEIGHT,
        column_config={
            c: st.column_config.Column(c.replace("_", " ").capitalize())
            for c in doc["items_base"].columns
        },
        on_change=mark_edited,
        args=(doc["id"],),
        alt=f"Editable line items for {doc['name']}",
    )
