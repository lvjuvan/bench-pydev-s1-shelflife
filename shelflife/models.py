"""The data model: one Item per thing on the shelf."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .units import fmt_quantity, normalize


@dataclass
class Item:
    name: str
    quantity: float
    unit: str
    location: str = "pantry"
    expires: date | None = None
    added: date = field(default_factory=date.today)

    def __post_init__(self) -> None:
        self.name = self.name.strip().lower()
        self.unit = normalize(self.unit)
        self.location = self.location.strip().lower() or "pantry"
        if self.quantity < 0:
            raise ValueError("quantity cannot be negative")

    def days_left(self, today: date) -> int | None:
        if self.expires is None:
            return None
        return (self.expires - today).days

    def describe(self) -> str:
        exp = f", expires {self.expires.isoformat()}" if self.expires else ""
        return f"{self.name}: {fmt_quantity(self.quantity)} {self.unit} ({self.location}{exp})"

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "quantity": self.quantity,
            "unit": self.unit,
            "location": self.location,
            "expires": self.expires.isoformat() if self.expires else None,
            "added": self.added.isoformat(),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Item":
        return cls(
            name=d["name"],
            quantity=float(d["quantity"]),
            unit=d["unit"],
            location=d.get("location") or "pantry",
            expires=date.fromisoformat(d["expires"]) if d.get("expires") else None,
            added=date.fromisoformat(d["added"]) if d.get("added") else date.today(),
        )
