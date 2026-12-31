import re
from collections.abc import Iterable
from decimal import Decimal, InvalidOperation

NUMBER_RE = re.compile(r"(?P<sign>[-\u2212]\s*[^\w\s]?\s*)?(?P<digits>\d[\d.,]*)")
_APOSTROPHE_GROUP_RE = re.compile(r"(?<=\d)['\u2019](?=\d{3})")
_SPACE_GROUP_RE = re.compile(r"(?<=\d)[ \u00a0\u202f](?=\d{3}(?!\d))")


def find_numbers(text: str, decimal_separator: str) -> list[Decimal]:
    text = _APOSTROPHE_GROUP_RE.sub("", text)
    if decimal_separator == ",":
        # Space-grouped thousands only occur with comma decimals.
        text = _SPACE_GROUP_RE.sub("", text)
    thousands = "," if decimal_separator == "." else "."
    numbers = []
    for match in NUMBER_RE.finditer(text):
        digits = match["digits"].rstrip(".,").replace(thousands, "")
        try:
            value = Decimal(digits.replace(decimal_separator, "."))
        except InvalidOperation:
            continue
        numbers.append(-value if match["sign"] else value)
    return numbers


def infer_decimal_separator(texts: Iterable[str]) -> str:
    votes = {".": 0, ",": 0}
    for text in texts:
        for match in NUMBER_RE.finditer(text):
            token = match["digits"].rstrip(".,")
            last = max(token.rfind("."), token.rfind(","))
            if last == -1 or token.count(token[last]) != 1:
                continue
            other = "," if token[last] == "." else "."
            # One or two trailing digits can only be decimals; three is ambiguous.
            if other in token or len(token) - last - 1 in (1, 2):
                votes[token[last]] += 1
    return "," if votes[","] > votes["."] else "."
