import streamlit as st

from shared.components import next_button
from shared.components.footer import footer_bar
from shared.constants import APPROVED
from shared.helpers.docs_with import docs_with
from shared.helpers.status_summary import status_summary
from validate.helpers.approve import approve
from validate.helpers.missing_fields import missing_fields
from validate.helpers.reset_doc import reset_doc


def draw(doc):
    missing = missing_fields(doc) if doc else []
    status = f":red[Required: {', '.join(missing)}]" if missing else status_summary()

    with footer_bar(status):
        st.button(
            "Reset",
            size="small",
            disabled=doc is None,
            on_click=reset_doc,
            args=(doc["id"] if doc else None,),
            help="Discard edits and restore the extracted values",
        )
        if st.button(
            "Approve",
            size="small",
            disabled=doc is None or doc["status"] == APPROVED or bool(missing),
        ):
            approve(doc)
        next_button.draw(bool(docs_with(APPROVED)))
