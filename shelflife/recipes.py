'''Recipe handling for shelflife.

Recipes are stored in a JSON file located alongside the main store file.
Each recipe has a name (case‑insensitive), a number of servings, and a mapping
of ingredient name -> (quantity, unit).
'''

from __future__ import annotations

import json
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from .units import normalize, compatible, convert, UnitError


@dataclass
class Recipe:
    name: str
    serves: int
    ingredients: Dict[str, Tuple[float, str]] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "serves": self.serves,
            "ingredients": [
                {"name": n, "quantity": q, "unit": u} for n, (q, u) in self.ingredients.items()
            ],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Recipe":
        ing = {item["name"]: (float(item["quantity"]), item["unit"]) for item in d["ingredients"]}
        return cls(name=d["name"], serves=int(d["serves"]), ingredients=ing)


def _recipes_path(store_path: Path) -> Path:
    # Store recipes in the same directory as the items store, file name "recipes.json"
    return store_path.parent / "recipes.json"


def load_recipes(store_path: Path) -> Dict[str, Recipe]:
    path = _recipes_path(store_path)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise RuntimeError(f"{path} is not valid JSON: {e}") from e
    recipes = {}
    for entry in data.get("recipes", []):
        r = Recipe.from_dict(entry)
        recipes[r.name.lower()] = r
    return recipes


def save_recipes(store_path: Path, recipes: Dict[str, Recipe]) -> None:
    path = _recipes_path(store_path)
    data = {"recipes": [r.to_dict() for r in recipes.values()]}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
