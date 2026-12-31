"""Force model output into the shape of the canonical template."""

import re
from decimal import Decimal


def iter_leaves(node, path: str = ""):
    """Yield (path, container, key) for every scalar leaf."""
    if isinstance(node, dict):
        children = ((f"{path}.{key}".lstrip("."), key) for key in node)
    else:
        children = ((f"{path}[{index}]", index) for index in range(len(node)))
    for child_path, key in children:
        if isinstance(node[key], (dict, list)):
            yield from iter_leaves(node[key], child_path)
        else:
            yield child_path, node, key


def as_decimal(value) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return Decimal(str(value))


def squash(text: str) -> str:
    return " ".join(re.sub(r"\W+", " ", text.casefold()).split())


def conform(template, value, path: str, issues: list[str]):
    """Force a model answer into the exact shape of the canonical template."""
    if isinstance(template, dict):
        if not isinstance(value, dict):
            if value is not None:
                issues.append(f"{path}: expected an object, dropped")
            value = {}
        for key in sorted(value.keys() - template.keys()):
            issues.append(f"{path}.{key}".lstrip(".") + ": not in the canonical structure, dropped")
        return {
            key: conform(sub, value.get(key), f"{path}.{key}".lstrip("."), issues)
            for key, sub in template.items()
        }
    if isinstance(template, list):
        if not isinstance(value, list):
            if value is not None:
                issues.append(f"{path}: expected an array, dropped")
            return []
        if not template:
            return [item for item in value if item not in (None, "")]
        items = [
            conform(template[0], item, f"{path}[{index}]", issues)
            for index, item in enumerate(value)
        ]
        # Models often echo the all-null placeholder record.
        return [
            item for item in items
            if any(node[key] is not None for _, node, key in iter_leaves(item))
        ]
    if template is not None:
        return template
    if isinstance(value, (dict, list)):
        issues.append(f"{path}: expected a single value, nested value flattened")
        value = ", ".join(
            str(node[key]) for _, node, key in iter_leaves(value) if node[key] is not None
        )
    if isinstance(value, str) and not value.strip():
        return None
    return value
