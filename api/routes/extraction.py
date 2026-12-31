import logging
from typing import Literal

import psycopg
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from api.helpers import save_pdf as storage
from api.helpers.extract_document import (
    EXTRACTOR_VERSION,
    ExtractionFailed,
    map_document,
    read_pdf,
)
from api.helpers.review_view import review_view
from db.connection import connect
from db.repository import (
    claim_upload,
    fail_upload,
    finish_upload,
    store_document,
    upload_status,
)

router = APIRouter()
log = logging.getLogger(__name__)


class ReviewField(BaseModel):
    key: str
    label: str
    value: str
    check: bool
    required: bool


class Extraction(BaseModel):
    outcome: Literal["extracted", "duplicate", "not_saved"]
    message: str
    fields: list[ReviewField]
    line_items: list[dict]
    issues: list[str]


@router.post("/uploads/{upload_id}/extract")
def extract_upload(upload_id: int) -> Extraction:
    """Read the stored PDF, map it with the LLM and save the invoice or purchase order."""
    try:
        with connect() as conn:
            claimed = claim_upload(conn, upload_id)
            status = None if claimed else upload_status(conn, upload_id)
    except (psycopg.Error, RuntimeError):
        log.exception("could not claim upload %s", upload_id)
        raise HTTPException(503, "The database is not available") from None
    if not claimed:
        if status is None:
            raise HTTPException(404, "Upload not found")
        raise HTTPException(409, f"This file is already {status}")
    file_name, stored_path = claimed

    # No connection is held while reading and mapping, which can take minutes.
    stage, extracted = "read", None
    try:
        result = read_pdf(storage.ROOT / stored_path, file_name)
        extracted = result.model_dump(mode="json")
        stage = "map"
        mapping = map_document(result)
        stage = "save"
        with connect() as conn, conn.transaction():
            stored = store_document(
                conn,
                mapping.document,
                upload_id=upload_id,
                source_pages=[page.page for page in result.pages],
            )
            if stored.status == "rejected":
                fail_upload(conn, upload_id, stage, stored.reason, extracted)
            else:
                finish_upload(conn, upload_id, extracted, EXTRACTOR_VERSION)
    except ExtractionFailed as exc:
        _record_failure(upload_id, stage, str(exc), extracted)
        raise HTTPException(422, f"{stage}: {exc}") from None
    except Exception:
        log.exception("upload %s failed at %s", upload_id, stage)
        _record_failure(upload_id, stage, "unexpected error", extracted)
        raise HTTPException(500, f"{stage}: unexpected error, see the API log") from None

    if stored.status == "duplicate":
        outcome, message = "duplicate", f"DUPLICATE: {stored.reason}"
        if stored.original_paid:
            message += " (the original is already paid)"
    elif stored.status == "rejected":
        outcome, message = "not_saved", f"Not saved: {stored.reason}"
    else:
        outcome = "extracted"
        message = f"Check {len(mapping.issues)} issue(s)" if mapping.issues else ""
    return Extraction(
        outcome=outcome,
        message=message,
        issues=mapping.issues,
        **review_view(mapping.document),
    )


def _record_failure(upload_id: int, stage: str, message: str, extracted: dict | None):
    try:
        with connect() as conn:
            fail_upload(conn, upload_id, stage, message, extracted)
    except (psycopg.Error, RuntimeError):
        log.exception("could not record the failure of upload %s", upload_id)
