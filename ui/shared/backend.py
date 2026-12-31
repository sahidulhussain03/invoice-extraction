"""Every backend call the UI makes.

upload() and extract() call the FastAPI service in api/. submit() is still a fake.
Raise any exception to report a failure; its message is shown to the user.
"""

import os
import time

import requests

API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000")


def _post(path: str, timeout: int, **kwargs) -> dict:
    try:
        response = requests.post(f"{API_URL}{path}", timeout=timeout, **kwargs)
    except requests.RequestException:
        raise RuntimeError(f"No response from the API at {API_URL}") from None
    if not response.ok:
        try:
            detail = response.json()["detail"]
        except (ValueError, KeyError):
            detail = f"HTTP {response.status_code}"
        raise RuntimeError(detail)
    return response.json()


def upload(file_name: str, pdf_bytes: bytes) -> dict:
    """Save one PDF.

    Returns: {id, status, processed_on: ISO date if already extracted, else None}
    """
    files = {"file": (file_name, pdf_bytes, "application/pdf")}
    return _post("/uploads", 60, files=files)


def extract(upload_id: int) -> dict:
    """Extract one uploaded PDF.

    Returns:
        outcome: "extracted", "duplicate" or "not_saved"; message: text for the user.
        fields: list of {key, label, value, check, required}; the form is built from it.
        line_items: list of flat dicts sharing the same keys (may be empty).
        issues: list of strings for the reviewer.
    """
    # Long, because the LLM's rate limit can make each request wait.
    return _post(f"/uploads/{int(upload_id)}/extract", 900)


def submit(documents: list[dict]) -> dict:
    """Send approved documents: [{file_name, fields: {key: value}, line_items}].

    Returns: {reference: str}
    """
    time.sleep(0.8)
    return {"reference": f"BATCH-{int(time.time())}"}
