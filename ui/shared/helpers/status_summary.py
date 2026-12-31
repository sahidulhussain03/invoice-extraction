from shared.constants import APPROVED, DUPLICATE, EXTRACTED, FAILED, PENDING, PROCESSED
from shared.helpers.docs_with import docs_with


def status_summary() -> str:
    statuses = (PENDING, FAILED, PROCESSED, DUPLICATE, EXTRACTED, APPROVED)
    counts = [(s, len(docs_with(s))) for s in statuses]
    return " | ".join(f"{s}: {n}" for s, n in counts if n) or "No files added"
