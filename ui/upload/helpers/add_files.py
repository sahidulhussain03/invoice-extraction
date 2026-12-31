import hashlib

import pypdfium2 as pdfium
import streamlit as st

from shared.constants import PENDING
from upload.helpers.page_count import page_count


def add_files():
    state = st.session_state
    state.upload_errors = []
    for file in state[f"uploader_{state.uploader_version}"] or []:
        data = file.getvalue()
        doc_id = hashlib.sha256(data).hexdigest()[:16]
        if doc_id in state.docs:
            state.upload_errors.append(f"{file.name}: already in the list")
            continue
        try:
            pages = page_count(data)
        except pdfium.PdfiumError:
            state.upload_errors.append(f"{file.name}: damaged or password-protected")
            continue
        state.docs[doc_id] = {
            "id": doc_id,
            "name": file.name,
            "data": data,
            "pages": pages,
            "uploaded": False,
            "upload_id": None,
            "status": PENDING,
            "note": "",
        }
        state.reference = None
    state.uploader_version += 1  # clears the uploader; our table is the only list
