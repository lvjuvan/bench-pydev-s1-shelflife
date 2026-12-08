"""JSON-file storage for items."""

from __future__ import annotations

import json
from datetime import date
import os
import tempfile
from pathlib import Path

from .models import Item

FORMAT_VERSION = 1


class StoreError(Exception):
    pass


class Store:
    """All items, loaded from and saved to one JSON file."""

    def __init__(self, path: str | os.PathLike) -> None:
        self.path = Path(path)
        self.items: list[Item] = []
        if self.path.exists():
            self._load()

    def _load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise StoreError(f"{self.path} is not valid JSON: {e}") from e
        version = data.get("version", 1)
        if version > FORMAT_VERSION:
            raise StoreError(f"{self.path} was written by a newer shelflife (format {version})")
        self.items = [Item.from_dict(d) for d in data.get("items", [])]

    def save(self) -> None:
        data = {"version": FORMAT_VERSION, "items": [i.to_dict() for i in self.items]}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # write to a temp file and rename, so a crash never leaves half a file
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".shelflife-")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
        os.replace(tmp, self.path)

    def find(self, name: str) -> Item | None:
        key = name.strip().lower()
        for item in self.items:
            if item.name == key:
                return item
        return None

    def _find_batches(self, name: str) -> list[Item]:
        """Return all batches for a given item name, unsorted."""
        key = name.strip().lower()
        return [item for item in self.items if item.name == key]

    def _sorted_batches(self, name: str) -> list[Item]:
        """Return batches sorted by earliest expiry (None last), then by added date."""
        batches = self._find_batches(name)
        # sort: expiry None last, otherwise earliest date first; then added
        def sort_key(i: Item):
            return (i.expires is None, i.expires or date.max, i.added)
        return sorted(batches, key=sort_key)

    def add(self, item: Item) -> Item:
        """Add an item batch.

        If a batch with the same name, unit, and expiry (or both no expiry) exists, it is topped up.
        Otherwise a new batch is created. Adding with a different unit for the same name raises StoreError.
        """
        # Find any existing batch with same name and unit
        existing_same = [b for b in self._find_batches(item.name) if b.unit == item.unit]
        if not existing_same:
            # No batches with this unit -> check if any other unit exists for name
            if self._find_batches(item.name):
                raise StoreError(
                    f"{item.name} is stored in {self._find_batches(item.name)[0].unit}; add it in {self._find_batches(item.name)[0].unit} too"
                )
            # No batches at all, just add
            self.items.append(item)
            return item
        # Look for batch with same expiry (or both None)
        for batch in existing_same:
            if batch.expires == item.expires:
                batch.quantity += item.quantity
                return batch
        # No matching expiry batch, create new batch
        self.items.append(item)
        return item

    def total_quantity(self, name: str, unit: str) -> float:
        """Total quantity of an item across all batches, converted to the requested unit."""
        from .units import convert, compatible, normalize
        unit = normalize(unit)
        total = 0.0
        for batch in self._find_batches(name):
            if not compatible(batch.unit, unit):
                raise StoreError(f"cannot compare units {batch.unit} and {unit} for {name}")
            total += convert(batch.quantity, batch.unit, unit)
        return total

    def consume(self, name: str, quantity: float, unit: str) -> None:
        """Consume a quantity of an item, using batches in expiry order.
        Raises StoreError if insufficient quantity.
        """
        from .units import convert, compatible, normalize
        unit = normalize(unit)
        # Verify item exists
        batches = self._find_batches(name)
        if not batches:
            raise StoreError(f"no such item: {name}")
        # Verify sufficient total
        total = self.total_quantity(name, unit)
        if total < quantity - 1e-9:
            raise StoreError(f"not enough {name}: need {quantity} {unit}, have {total:.3f} {unit}")
        # Consume from batches
        remaining = quantity
        for batch in self._sorted_batches(name):
            # Convert batch qty to requested unit
            batch_qty_in_req = convert(batch.quantity, batch.unit, unit)
            if batch_qty_in_req >= remaining:
                # Reduce this batch
                new_qty_in_batch_unit = convert(batch_qty_in_req - remaining, unit, batch.unit)
                batch.quantity = new_qty_in_batch_unit
                if batch.quantity <= 0:
                    self.items.remove(batch)
                break
            else:
                # Use up this batch completely
                remaining -= batch_qty_in_req
                self.items.remove(batch)
        # After consumption, ensure any zero-quantity batches are removed
        self.items = [b for b in self.items if b.quantity > 0]


    def remove(self, name: str) -> Item:
        item = self.find(name)
        if item is None:
            raise StoreError(f"no such item: {name}")
        self.items.remove(item)
        return item
