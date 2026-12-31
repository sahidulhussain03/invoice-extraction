import streamlit as st

from validate.helpers.save_field import save_field


def draw(doc):
    state = st.session_state
    issues = doc["result"]["issues"]
    if issues:
        with st.expander(f"Issues to check ({len(issues)})"):
            st.text("\n".join(issues))  # plain text: these quote the document
    columns = st.columns(2, gap="small")
    for i, field in enumerate(doc["result"]["fields"]):
        widget_key = f"field_{doc['id']}_{field['key']}"
        if widget_key not in state:
            state[widget_key] = doc["values"][field["key"]]
        label = field["label"] + (" *" if field["required"] else "")
        if field["check"]:
            label += " :orange[(check)]"
        columns[i % 2].text_input(
            label, key=widget_key, on_change=save_field, args=(doc["id"], field["key"])
        )
