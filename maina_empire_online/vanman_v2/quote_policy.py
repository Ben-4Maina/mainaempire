"""Validation helpers for administrator-issued customer quotations."""
from decimal import Decimal, InvalidOperation


def parse_quote(value):
    """Return a finite, strictly positive KES quote as Decimal."""
    try:
        amount = Decimal(str(value).strip())
    except (InvalidOperation, TypeError, ValueError, AttributeError) as exc:
        raise ValueError("A valid quote amount is required.") from exc
    if not amount.is_finite() or amount <= 0:
        raise ValueError("Quote amount must be finite and greater than zero.")
    if amount.as_tuple().exponent < -2:
        raise ValueError("KES quotes may have at most two decimal places.")
    return amount
