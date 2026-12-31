import pandas as pd

from shared.constants import EXTRACTED


def load_extraction(doc):
    result = doc["result"]
    doc["values"] = {f["key"]: f["value"] for f in result["fields"]}
    doc["items"] = pd.DataFrame(result["line_items"])
    doc["editor_version"] = doc.get("editor_version", 0) + 1
    doc["status"] = EXTRACTED
    doc["note"] = result["message"]
