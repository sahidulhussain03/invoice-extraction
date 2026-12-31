import streamlit as st

from shared import backend
from shared.constants import DUPLICATE, FAILED
from shared.helpers.load_extraction import load_extraction


def run_extraction(slot, queue):
    for i, doc in enumerate(queue):
        slot.progress(i / len(queue), text=f"Extracting {i + 1} of {len(queue)}: {doc['name']}")
        try:
            result = backend.extract(doc["upload_id"])
            if result["outcome"] == "duplicate":
                doc["status"], doc["note"] = DUPLICATE, result["message"]
            else:
                doc["result"] = result
                load_extraction(doc)
        except Exception as error:  # one bad file must not stop the batch
            doc["status"], doc["note"] = FAILED, str(error)
    st.rerun()
