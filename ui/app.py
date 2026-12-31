"""PDF extraction UI: upload, validate, export. Backend calls live in api.py."""

import hashlib
import json
import threading
from pathlib import Path

import pandas as pd
import pypdfium2 as pdfium
import streamlit as st

import api

TABS = ["1. Upload", "2. Validate", "3. Export"]
UPLOAD, VALIDATE, EXPORT = TABS
PENDING, FAILED, EXTRACTED, APPROVED = "Pending", "Failed", "Needs review", "Approved"
ROW_HEIGHT = 28
VISIBLE_ROWS = 5
MAX_PREVIEW_PAGES = 20
LOW_CONFIDENCE = 0.8

st.set_page_config(page_title="PDF data extraction", layout="wide")
css_path = Path(__file__).parent / "styles" / "style.css"

st.html(f"<style>{css_path.read_text(encoding='utf-8')}</style>")

state = st.session_state
state.setdefault("docs", {})  # id -> document, in upload order
state.setdefault("upload_errors", [])
state.setdefault("uploader_version", 0)
state.setdefault("grid_version", 0)
state.setdefault("last_doc", None)  # selected file, shared by Upload and Validate
state.setdefault("reference", None)
state.setdefault("tab", UPLOAD)
if "next_doc" in state:  # set by Approve, applied before the selector is drawn
    state.selected_doc = state.pop("next_doc")


# ---------- PDF helpers ----------
@st.cache_resource
def pdf_lock():
    return threading.Lock()  # PDFium is not thread-safe across sessions


def page_count(data: bytes) -> int:
    with pdf_lock():
        pdf = pdfium.PdfDocument(data)
        try:
            return len(pdf)
        finally:
            pdf.close()


@st.cache_data(max_entries=20, show_spinner=False)
def render_pages(data: bytes) -> list:
    with pdf_lock():
        pdf = pdfium.PdfDocument(data)
        try:
            count = min(len(pdf), MAX_PREVIEW_PAGES)
            return [pdf[i].render(scale=1.6).to_pil() for i in range(count)]
        finally:
            pdf.close()


# ---------- State changes ----------
def docs_with(*statuses):
    return [d for d in state.docs.values() if d["status"] in statuses]


def add_files():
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
            "status": PENDING,
            "note": "",
        }
        state.reference = None
    state.uploader_version += 1  # clears the uploader; our table is the only list


def remove_file():
    doc_id = list(state.docs)[state.remove_click.row]
    del state.docs[doc_id]
    state.grid_version += 1  # row numbers shifted, so rebuild the selection
    state.reference = None


def go_next():
    state.tab = TABS[TABS.index(state.tab) + 1]


def new_batch():
    state.docs = {}
    state.reference = None
    state.upload_errors = []
    state.tab = UPLOAD


def mark_edited(doc_id):
    state.docs[doc_id]["status"] = EXTRACTED
    state.reference = None


def save_field(doc_id, key):
    state.docs[doc_id]["values"][key] = state[f"field_{doc_id}_{key}"]
    mark_edited(doc_id)


def load_extraction(doc):
    result = doc["result"]
    doc["values"] = {f["key"]: f["value"] for f in result["fields"]}
    doc["items"] = pd.DataFrame(result["line_items"])
    doc["editor_version"] = doc.get("editor_version", 0) + 1
    doc["status"] = EXTRACTED
    doc["note"] = ""


def reset_doc(doc_id):
    doc = state.docs[doc_id]
    load_extraction(doc)
    for key, value in doc["values"].items():
        state[f"field_{doc_id}_{key}"] = value
    state.reference = None


def missing_fields(doc):
    return [
        f["label"]
        for f in doc["result"]["fields"]
        if f["required"] and not (doc["values"][f["key"]] or "").strip()
    ]


def to_payload(doc):
    return {
        "file_name": doc["name"],
        "fields": doc["values"],
        "line_items": json.loads(doc["items"].to_json(orient="records")),
    }

# ---------- Tabs ----------
def draw_upload():
    """Returns the progress slot and the file selected in the grid."""
    with st.container(key="dropzone"):
        st.file_uploader(
            "Drag and drop PDF files",
            type="pdf",
            accept_multiple_files=True,
            key=f"uploader_{state.uploader_version}",
            on_change=add_files,
            label_visibility="collapsed",
        )
    if not state.docs:
        return None, None

    ids = list(state.docs)
    st.markdown(f"**Uploaded files ({len(state.docs)})**")
    table = pd.DataFrame(
        [
            {
                "File": d["name"],
                "Pages": d["pages"],
                "Size (KB)": round(len(d["data"]) / 1024, 1),
                "Status": d["status"],
                "Note": d["note"],
                "Action": "Remove",
            }
            for d in state.docs.values()
        ]
    )
    event = st.dataframe(
        table,
        key=f"files_{state.grid_version}",
        on_select="rerun",
        selection_mode="single-row-required",  # draws radio buttons as first column
        selection_default={
            "selection": {"rows": [ids.index(state.last_doc) if state.last_doc in ids else 0]}
        },
        hide_index=True,
        row_height=ROW_HEIGHT,
        height=ROW_HEIGHT * (VISIBLE_ROWS + 1) + 2,  # header + 5 rows + border
        column_config={
            "File": st.column_config.TextColumn(width="medium"),
            "Pages": st.column_config.NumberColumn(width=60),
            "Size (KB)": st.column_config.NumberColumn(width=80),
            "Status": st.column_config.TextColumn(width=100),
            "Note": st.column_config.TextColumn(width="medium"),
            "Action": st.column_config.ButtonColumn(
                type="tertiary", key="remove_click", on_click=remove_file, width=80
            ),
        },
        placeholder="",
        alt="Uploaded PDF files with their extraction status. Select one file.",
    )
    rows = event.selection.rows
    state.last_doc = ids[rows[0] if rows and rows[0] < len(ids) else 0]
    with st.container(key="progress"):
        slot = st.empty()
    return slot, state.docs[state.last_doc]


def draw_validate():
    """Returns the document being validated, or None."""
    ready = docs_with(EXTRACTED, APPROVED)
    if not ready:
        st.info("Nothing to validate yet. Add PDFs and extract them on the Upload tab.")
        return None

    ids = [d["id"] for d in ready]
    if state.get("selected_doc") not in ids:
        state.selected_doc = state.last_doc if state.last_doc in ids else ids[0]
    left, right = st.columns(2, gap="small", vertical_alignment="center")
    with left:
        doc_id = st.selectbox(
            "Document",
            ids,
            key="selected_doc",
            format_func=lambda i: f"{state.docs[i]['name']} ({state.docs[i]['status']})",
            label_visibility="collapsed",
        )
    state.last_doc = doc_id  # survives leaving the tab, unlike the widget value
    doc = state.docs[doc_id]
    with right:
        st.markdown("**Extracted data**  \u00a0 * required")

    left, right = st.columns(2, gap="small")
    with left, st.container(key="pdf_panel", border=True):
        for number, image in enumerate(render_pages(doc["data"]), 1):
            st.image(image, width="stretch", alt=f"{doc['name']}, page {number}")
        if doc["pages"] > MAX_PREVIEW_PAGES:
            st.caption(f"Showing the first {MAX_PREVIEW_PAGES} of {doc['pages']} pages.")

    with right, st.container(key="data_panel", border=True):
        columns = st.columns(2, gap="small")
        for i, field in enumerate(doc["result"]["fields"]):
            widget_key = f"field_{doc_id}_{field['key']}"
            if widget_key not in state:
                state[widget_key] = doc["values"][field["key"]]
            label = field["label"] + (" *" if field["required"] else "")
            if field["confidence"] < LOW_CONFIDENCE:
                label += f" :orange[(check, {field['confidence']:.0%})]"
            columns[i % 2].text_input(
                label, key=widget_key, on_change=save_field, args=(doc_id, field["key"])
            )
        if not doc["items"].empty or doc["result"]["line_items"]:
            st.markdown("**Line items**")
            editor_key = f"items_{doc_id}_{doc['editor_version']}"
            if editor_key not in state:  # first draw, or back from another tab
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
                args=(doc_id,),
                alt=f"Editable line items for {doc['name']}",
            )
    return doc


def draw_export():
    """Returns the approved documents as the payload for api.submit()."""
    payload = [to_payload(d) for d in docs_with(APPROVED)]
    if not payload:
        st.info("Nothing to export yet. Approve at least one document on the Validate tab.")
        return payload
    left, right = st.columns(2, gap="small")
    with left:
        st.markdown(f"**Approved documents ({len(payload)})**")
        st.dataframe(
            pd.DataFrame(
                [{"File": d["file_name"], "Line items": len(d["line_items"])} for d in payload]
            ),
            hide_index=True,
            row_height=ROW_HEIGHT,
            height=min(len(payload) + 1, 14) * ROW_HEIGHT + 2,
            alt="Approved documents ready to submit",
        )
        if state.reference:
            st.success(f"Submitted. Reference: {state.reference}")
    with right:
        st.markdown("**Data to submit**")
        with st.container(key="json_panel", border=True):
            st.json(payload)
    return payload


# ---------- Footer actions ----------
def run_extraction(slot, queue):
    for i, doc in enumerate(queue):
        slot.progress(i / len(queue), text=f"Extracting {i + 1} of {len(queue)}: {doc['name']}")
        try:
            doc["result"] = api.extract(doc["name"], doc["data"])
            load_extraction(doc)
        except Exception as error:  # one bad file must not stop the batch
            doc["status"], doc["note"] = FAILED, str(error)
    st.rerun()


def approve(doc):
    doc["status"] = APPROVED
    waiting = docs_with(EXTRACTED)
    if waiting:
        state.next_doc = waiting[0]["id"]
    st.rerun()


def footer_status(tab, doc):
    if tab == VALIDATE and doc and missing_fields(doc):
        return f":red[Required: {', '.join(missing_fields(doc))}]"
    counts = [(s, len(docs_with(s))) for s in (PENDING, FAILED, EXTRACTED, APPROVED)]
    text = " | ".join(f"{s}: {n}" for s, n in counts if n) or "No files added"
    if tab == UPLOAD and state.upload_errors:
        text += f" | :red[Not added: {'; '.join(state.upload_errors)}]"
    return text


# ---------- Page ----------
with st.container(key="page"):
    with st.container(key="titlebar"):
        st.markdown("**PDF data extraction**")

    slot = doc = None
    payload = []
    upload_tab, validate_tab, export_tab = st.tabs(TABS, key="tab", on_change="rerun")
    if upload_tab.open:
        with upload_tab, st.container(key="body_upload"):
            slot, doc = draw_upload()
    if validate_tab.open:
        with validate_tab, st.container(key="body_validate"):
            doc = draw_validate()
    if export_tab.open:
        with export_tab, st.container(key="body_export"):
            payload = draw_export()

    tab = state.tab
    with st.container(key="footer", horizontal=True, vertical_alignment="center"):
        st.markdown(footer_status(tab, doc), width="stretch")
        if tab == UPLOAD:
            waiting = docs_with(PENDING, FAILED)
            if st.button("Extract selected", size="small", disabled=doc not in waiting):
                run_extraction(slot, [doc])
            if st.button("Extract all", size="small", disabled=not waiting):
                run_extraction(slot, waiting)
            can_go_next = bool(docs_with(EXTRACTED, APPROVED))
        elif tab == VALIDATE:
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
                disabled=doc is None or doc["status"] == APPROVED or bool(missing_fields(doc)),
            ):
                approve(doc)
            can_go_next = bool(docs_with(APPROVED))
        else:
            if st.button(
                "Submit", size="small", disabled=not payload or state.reference is not None
            ):
                try:
                    with st.spinner("Submitting"):
                        state.reference = api.submit(payload)["reference"]
                except Exception as error:
                    st.error(f"Submission failed: {error}")
                else:
                    st.rerun()

        if tab == EXPORT:
            st.button(
                "New batch",
                type="primary",
                size="small",
                disabled=state.reference is None,
                on_click=new_batch,
            )
        else:
            st.button(
                "Next", type="primary", size="small", disabled=not can_go_next, on_click=go_next
            )
