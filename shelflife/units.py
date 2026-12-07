"""Units of measure and conversion between them."""

from __future__ import annotations

# unit -> (dimension, factor to the dimension's base unit)
UNITS: dict[str, tuple[str, float]] = {
    "g": ("mass", 1.0),
    "kg": ("mass", 1000.0),
    "ml": ("volume", 1.0),
    "l": ("volume", 1000.0),
    "pcs": ("count", 1.0),
}


class UnitError(ValueError):
    """An unknown unit, or a conversion between different kinds of unit."""


def normalize(unit: str) -> str:
    """Return the canonical spelling of a unit, or raise UnitError."""
    u = unit.strip().lower()
    aliases = {"gram": "g", "grams": "g", "kilo": "kg", "liter": "l", "litre": "l",
               "st": "pcs", "pc": "pcs", "piece": "pcs", "pieces": "pcs"}
    u = aliases.get(u, u)
    if u not in UNITS:
        raise UnitError(f"unknown unit: {unit!r} (known: {', '.join(UNITS)})")
    return u


def dimension(unit: str) -> str:
    return UNITS[normalize(unit)][0]


def compatible(a: str, b: str) -> bool:
    return dimension(a) == dimension(b)


def convert(quantity: float, from_unit: str, to_unit: str) -> float:
    """Convert a quantity between two units of the same dimension."""
    f, t = normalize(from_unit), normalize(to_unit)
    if UNITS[f][0] != UNITS[t][0]:
        raise UnitError(f"cannot convert {f} ({UNITS[f][0]}) to {t} ({UNITS[t][0]})")
    return quantity * UNITS[f][1] / UNITS[t][1]


def fmt_quantity(quantity: float) -> str:
    """1.0 -> '1', 0.75 -> '0.75', 0.3333333 -> '0.333'."""
    text = f"{quantity:.3f}".rstrip("0").rstrip(".")
    return text if text not in ("", "-0") else "0"
