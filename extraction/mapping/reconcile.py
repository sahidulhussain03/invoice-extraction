"""Check that the mapped totals add up."""

import json
from decimal import Decimal

from extraction.mapping.conform import as_decimal

# Document totals that are added to the subtotal to reach the grand total.
ADDITION_KEYS = (
    "freight_charges", "shipping_charges", "handling_charges", "insurance_charges",
    "other_charges", "total_tax_amount", "rounding_amount",
)


def reconcile(document: dict, tolerance: Decimal) -> list[tuple[str, str]]:
    """Return (field path, message) for every total that does not add up."""
    problems: list[tuple[str, str]] = []

    def close(left: Decimal, right: Decimal) -> bool:
        return abs(left - right) <= tolerance

    lines = document.get("line_item_information") or []
    seen: dict[str, int] = {}
    for index, line in enumerate(lines):
        base = f"line_item_information[{index}]"
        fingerprint = json.dumps(line, sort_keys=True)
        if fingerprint in seen:
            problems.append((base, f"identical to line item {seen[fingerprint]}; kept"))
        seen.setdefault(fingerprint, index)

        quantity = as_decimal(line.get("quantity"))
        price = as_decimal(line.get("unit_price"))
        stated = [
            amount
            for amount in map(as_decimal, (line.get("gross_amount"), line.get("line_net_amount")))
            if amount is not None
        ]
        if (
            quantity is not None and price is not None and stated
            and not line.get("discounts")
            and not any(close(quantity * price, amount) for amount in stated)
        ):
            problems.append((
                f"{base}.unit_price",
                f"quantity x unit_price is {quantity * price}, which matches neither "
                "gross_amount nor line_net_amount",
            ))
        net, tax, gross = (
            as_decimal(line.get(key))
            for key in ("line_net_amount", "line_tax_amount", "line_gross_amount")
        )
        if None not in (net, tax, gross) and not close(net + tax, gross):
            problems.append((
                f"{base}.line_gross_amount",
                f"line_net_amount plus line_tax_amount is {net + tax}, not {gross}",
            ))

    totals = document.get("financial_information") or {}
    taxes = document.get("tax_information") or {}
    components = [as_decimal(c.get("tax_amount")) for c in taxes.get("tax_components") or []]
    total_tax = as_decimal(taxes.get("total_tax_amount"))
    if (
        total_tax is not None and components and None not in components
        and not close(sum(components), total_tax)
    ):
        problems.append((
            "tax_information.total_tax_amount",
            f"tax components add up to {sum(components)}, not {total_tax}",
        ))

    subtotal = as_decimal(totals.get("subtotal"))
    grand = as_decimal(totals.get("grand_total"))
    if subtotal is not None and grand is not None:
        additions = sum(as_decimal(totals.get(key)) or 0 for key in ADDITION_KEYS)
        expected = subtotal - abs(as_decimal(totals.get("discount_total")) or 0) + additions
        if not close(expected, grand):
            problems.append((
                "financial_information.grand_total",
                f"subtotal less discounts plus charges and taxes is {expected}, not {grand}",
            ))
    paid = as_decimal(totals.get("amount_paid"))
    balance = as_decimal(totals.get("balance_due"))
    if None not in (grand, paid, balance):
        expected = grand - paid - (as_decimal(totals.get("prepaid_amount")) or 0)
        if not close(expected, balance):
            problems.append((
                "financial_information.balance_due",
                f"grand_total less payments is {expected}, not {balance}",
            ))
    nets = [as_decimal(line.get("line_net_amount")) for line in lines]
    if subtotal is not None and nets and None not in nets and not close(sum(nets), subtotal):
        problems.append((
            "financial_information.subtotal",
            f"line net amounts add up to {sum(nets)}, not {subtotal}",
        ))
    return problems
