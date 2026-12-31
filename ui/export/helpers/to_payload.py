import json


def to_payload(doc):
    return {
        "file_name": doc["name"],
        "fields": doc["values"],
        "line_items": json.loads(doc["items"].to_json(orient="records")),
    }
