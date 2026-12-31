import streamlit as st

from export.components import approved_table, json_preview
from export.helpers.to_payload import to_payload
from shared.constants import APPROVED
from shared.helpers.docs_with import docs_with


def draw():
    """Returns the approved documents as the payload for backend.submit()."""
    payload = [to_payload(d) for d in docs_with(APPROVED)]
    if not payload:
        st.info("Nothing to export yet. Approve at least one document on the Validate tab.")
        return payload
    left, right = st.columns(2, gap="small")
    with left:
        approved_table.draw(payload)
    with right:
        json_preview.draw(payload)
    return payload
