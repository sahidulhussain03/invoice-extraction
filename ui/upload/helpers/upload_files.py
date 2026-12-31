import streamlit as st

from shared import backend
from shared.constants import PROCESSED


def upload_files():
    for doc in st.session_state.docs.values():
        if doc["uploaded"]:
            continue
        try:
            saved = backend.upload(doc["name"], doc["data"])
        except Exception as error:  # one bad file must not stop the batch
            doc["note"] = f"Upload failed: {error}"
            continue
        doc["uploaded"], doc["upload_id"], doc["note"] = True, saved["id"], ""
        if saved["processed_on"]:
            doc["status"], doc["note"] = PROCESSED, f"Processed on {saved['processed_on']}"
