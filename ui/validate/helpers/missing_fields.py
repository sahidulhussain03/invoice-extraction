def missing_fields(doc):
    return [
        f["label"]
        for f in doc["result"]["fields"]
        if f["required"] and not (doc["values"][f["key"]] or "").strip()
    ]
