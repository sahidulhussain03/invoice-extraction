import threading

import streamlit as st


@st.cache_resource
def pdf_lock():
    return threading.Lock()  # PDFium is not thread-safe across sessions
