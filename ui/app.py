"""PDF extraction UI entry point. Each tab is a package; backend calls live in shared/backend.py."""

from pathlib import Path

import streamlit as st

from export import export
from export.components import footer as export_footer
from shared.components import titlebar
from shared.constants import TABS, UPLOAD, VALIDATE
from shared.helpers.init_state import init_state
from upload import upload
from upload.components import footer as upload_footer
from validate import validate
from validate.components import footer as validate_footer

st.set_page_config(page_title="PDF data extraction", layout="wide")
css_path = Path(__file__).parent / "styles" / "style.css"

st.html(f"<style>{css_path.read_text(encoding='utf-8')}</style>")

init_state()

with st.container(key="page"):
    titlebar.draw()

    slot = doc = None
    payload = []
    upload_tab, validate_tab, export_tab = st.tabs(TABS, key="tab", on_change="rerun")
    if upload_tab.open:
        with upload_tab, st.container(key="body_upload"):
            slot = upload.draw()
    if validate_tab.open:
        with validate_tab, st.container(key="body_validate"):
            doc = validate.draw()
    if export_tab.open:
        with export_tab, st.container(key="body_export"):
            payload = export.draw()

    tab = st.session_state.tab
    if tab == UPLOAD:
        upload_footer.draw(slot)
    elif tab == VALIDATE:
        validate_footer.draw(doc)
    else:
        export_footer.draw(payload)
