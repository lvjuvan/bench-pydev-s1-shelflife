"""JSON-file storage for items."""

from __future__ import annotations

import json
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

    def add(self, item: Item) -> Item:
        """Add an item; an existing item with the same name and unit is topped up."""
        existing = self.find(item.name)
        if existing is None:
            self.items.append(item)
            return item
        if existing.unit != item.unit:
            raise StoreError(
                f"{item.name} is stored in {existing.unit}; add it in {existing.unit} too")
        existing.quantity += item.quantity
        if item.expires and (existing.expires is None or item.expires < existing.expires):
            existing.expires = item.expires
        return existing

    def remove(self, name: str) -> Item:
        item = self.find(name)
        if item is None:
            raise StoreError(f"no such item: {name}")
        self.items.remove(item)
        return item
