"""Recipe handling for shelflife."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

from .units import normalize, UnitError

RECIPE_FILE_DEFAULT = Path.home() / ".shelflife_recipes.json"


@dataclass
class Ingredient:
    name: str
    quantity: float
    unit: str

    def to_dict(self) -> dict:
        return {"name": self.name, "quantity": self.quantity, "unit": self.unit}

    @classmethod
    def from_dict(cls, d: dict) -> "Ingredient":
        return cls(name=d["name"], quantity=float(d["quantity"]), unit=d["unit"])


@dataclass
class Recipe:
    name: str
    serves: int
    ingredients: List[Ingredient]

    def to_dict(self) -> dict:
        return {"name": self.name, "serves": self.serves,
                "ingredients": [ing.to_dict() for ing in self.ingredients]}

    @classmethod
    def from_dict(cls, d: dict) -> "Recipe":
        return cls(name=d["name"], serves=int(d["serves"]),
                   ingredients=[Ingredient.from_dict(i) for i in d["ingredients"]])


class RecipeStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or RECIPE_FILE_DEFAULT
        self.recipes: List[Recipe] = []
        if self.path.exists():
            self._load()

    def _load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise ValueError(f"{self.path} invalid JSON: {e}") from e
        self.recipes = [Recipe.from_dict(d) for d in data.get("recipes", [])]

    def save(self) -> None:
        data = {"recipes": [r.to_dict() for r in self.recipes]}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def find(self, name: str) -> Recipe | None:
        key = name.strip().lower()
        for r in self.recipes:
            if r.name.lower() == key:
                return r
        return None

    def add(self, recipe: Recipe) -> None:
        existing = self.find(recipe.name)
        if existing:
            self.recipes.remove(existing)
        self.recipes.append(recipe)
        self.save()

    def list_names(self) -> List[str]:
        return sorted(r.name for r in self.recipes)

