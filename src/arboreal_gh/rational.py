"""Utilities for the exact rational numeric contract."""

from decimal import Decimal
from fractions import Fraction
from numbers import Integral, Rational
from typing import Any


def as_fraction(value: Any) -> Fraction:
    """Convert a supported exact value to :class:`fractions.Fraction`.

    Floats are deliberately rejected.  Accepting ``0.1`` as the exact binary
    floating-point value that Python stores is almost never what a metric-tree
    input author intends.  Decimal strings such as ``"0.1"`` are exact.
    """

    if isinstance(value, bool):
        raise TypeError("boolean values are not valid edge lengths")
    if isinstance(value, Fraction):
        return value
    if isinstance(value, Integral):
        return Fraction(int(value), 1)
    if isinstance(value, Decimal):
        return Fraction(value)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise ValueError("an edge length cannot be an empty string")
        try:
            return Fraction(text)
        except (ValueError, ZeroDivisionError) as exc:
            raise ValueError("invalid rational edge length: {!r}".format(value)) from exc
    if isinstance(value, float):
        raise TypeError(
            "floating-point edge lengths are not accepted; use an integer, "
            "Fraction, Decimal, or a string such as '3/2'"
        )
    if isinstance(value, Rational):
        return Fraction(value)
    raise TypeError("unsupported edge-length type: {}".format(type(value).__name__))


def format_fraction(value: Fraction) -> str:
    """Return a stable human-readable representation of a rational value."""

    value = as_fraction(value)
    if value.denominator == 1:
        return str(value.numerator)
    return "{}/{}".format(value.numerator, value.denominator)
