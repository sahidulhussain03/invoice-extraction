import logging
from datetime import date
from hashlib import sha256
from pathlib import PureWindowsPath

import psycopg
from fastapi import APIRouter, HTTPException, UploadFile
from pydantic import BaseModel

from api.helpers.count_pages import count_pages
from api.helpers.save_pdf import save_pdf
from db.connection import connect
from db.repository import record_upload

MAX_UPLOAD_BYTES = 20 * 1024 * 1024

router = APIRouter()
log = logging.getLogger(__name__)


class Upload(BaseModel):
    id: int
    sha256: str
    status: str
    processed_on: date | None


@router.post("/uploads")
def create_upload(file: UploadFile) -> Upload:
    """Save one PDF and record it; a file that is already `done` is left as it is."""
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "The file is larger than 20 MB")
    pages = count_pages(data)
    if pages is None:
        raise HTTPException(422, "Not a readable PDF (damaged or password-protected)")

    digest = sha256(data).hexdigest()
    stored_path = save_pdf(data, digest)
    # The client's name is only stored for display; PureWindowsPath strips both kinds of slash.
    name = PureWindowsPath(file.filename or "").name[:255] or "upload.pdf"
    try:
        with connect() as conn:
            upload_id, status, processed_at = record_upload(conn, name, digest, stored_path, pages)
    except (psycopg.Error, RuntimeError):
        log.exception("could not record the upload")
        raise HTTPException(503, "The database is not available") from None
    return Upload(
        id=upload_id,
        sha256=digest,
        status=status,
        processed_on=processed_at.date() if status == "done" and processed_at else None,
    )
