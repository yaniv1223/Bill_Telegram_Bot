"""Parse free text into a name and an amount."""

from decimal import Decimal, InvalidOperation


def parse_amount_text(amount: str) -> Decimal | None:
    """Return the text as a Decimal, or None if it is not a number."""
    try:
        clean_amount = Decimal(amount.replace(",", ""))
    except InvalidOperation:
        return None
    return clean_amount


def split_name_and_amount(text: str) -> tuple[str, Decimal] | None:
    """Split text into a name and an amount found at the end or start."""
    parts = text.split()
    if len(parts) < 2:
        return None
    price = parse_amount_text(parts[-1])
    if price is not None:
        return " ".join(parts[:-1]), price
    price = parse_amount_text(parts[0])
    if price is not None:
        return " ".join(parts[1:]), price
    return None
