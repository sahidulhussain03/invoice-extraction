import streamlit as st

from upload.helpers.add_files import add_files

MAX_UPLOAD_MB = 20


def draw():
    with st.container(key="dropzone"):
        st.file_uploader(
            "Drag and drop PDF files",
            type="pdf",
            accept_multiple_files=True,
            key=f"uploader_{st.session_state.uploader_version}",
            on_change=add_files,
            max_upload_size=MAX_UPLOAD_MB,
            label_visibility="collapsed",
        )
