"""Command-line interface."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path
from typing import List, Tuple

from . import __version__
from .models import Item
from .store import Store, StoreError
from .units import UnitError, fmt_quantity, normalize, convert, compatible
from .recipes import RecipeStore, Recipe, Ingredient

EXIT_OK, EXIT_FAIL, EXIT_USAGE = 0, 1, 2


def today() -> date:
    override = os.environ.get("SHELFLIFE_TODAY")
    return date.fromisoformat(override) if override else date.today()


def default_store_path() -> Path:
    return Path(os.environ.get("SHELFLIFE_STORE") or Path.home() / ".shelflife.json")


def parse_date(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a date (YYYY-MM-DD): {text}")


def positive_number(text: str) -> float:
    try:
        value = float(text.replace(",", "."))
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number: {text}")
    if value <= 0:
        raise argparse.ArgumentTypeError(f"must be more than 0: {text}")
    return value


def cmd_add(store: Store, args) -> int:
    item = Item(args.name, args.quantity, args.unit, args.location or "pantry",
                args.expires, today())
    stored = store.add(item)
    store.save()
    print(f"added: {stored.describe()}")
    return EXIT_OK


def cmd_list(store: Store, args) -> int:
    items = store.items
    if args.location:
        items = [i for i in items if i.location == args.location.lower()]
    if args.sort == "expires":
        items = sorted(items, key=lambda i: (i.expires is None, i.expires or date.max, i.name))
    else:
        items = sorted(items, key=lambda i: i.name)
    if args.json:
        print(json.dumps([i.to_dict() for i in items], indent=2))
        return EXIT_OK
    if not items:
        print("nothing here")
    for item in items:
        print(item.describe())
    return EXIT_OK


def cmd_use(store: Store, args) -> int:
    # Find all batches for the item
    batches = [i for i in store.items if i.name == args.name]
    if not batches:
        print(f"error: no such item: {args.name}", file=sys.stderr)
        return EXIT_FAIL
    unit = normalize(args.unit)
    # Check unit compatibility
    if not all(compatible(b.unit, unit) for b in batches):
        print(f"error: unit {unit} incompatible with stored unit", file=sys.stderr)
        return EXIT_USAGE
    amount = args.quantity
    # Total available in requested unit
    total_avail = sum(convert(b.quantity, b.unit, unit) for b in batches)
    if amount > total_avail:
        print(f"error: only {fmt_quantity(total_avail)} {unit} of {args.name} left",
              file=sys.stderr)
        return EXIT_FAIL
    # Sort batches: earliest expiry first, None last, then oldest added
    batches.sort(key=lambda b: (b.expires is None, b.expires or date.max, b.added))
    remaining = amount
    for b in batches:
        avail = convert(b.quantity, b.unit, unit)
        take = min(avail, remaining)
        # Reduce batch quantity accordingly
        b.quantity = convert(avail - take, unit, b.unit)
        remaining -= take
        if b.quantity <= 0:
            store.items.remove(b)  # remove this batch
        if remaining <= 0:
            break
    # After consumption, report status
    # Recompute remaining total
    new_total = sum(convert(b.quantity, b.unit, unit) for b in store.items if b.name == args.name)
    if new_total == 0:
        print(f"used up: {args.name}")
    else:
        print(f"left: {fmt_quantity(new_total)} {unit}")
    store.save()
    return EXIT_OK


def cmd_remove(store: Store, args) -> int:
    item = store.remove(args.name)
    store.save()
    print(f"removed: {item.name}")
    return EXIT_OK


def cmd_expiring(store: Store, args) -> int:
    now = today()
    soon = [i for i in store.items
            if i.expires is not None and i.days_left(now) <= args.days]
    soon.sort(key=lambda i: (i.expires, i.name))
    if not soon:
        print(f"nothing expires within {args.days} days")
        return EXIT_OK
    for item in soon:
        left = item.days_left(now)
        when = "EXPIRED" if left < 0 else ("today" if left == 0 else f"in {left} days")
        print(f"{when}: {item.describe()}")
    return EXIT_OK

# Recipe commands

def parse_recipe_file(path: str) -> Recipe:
    lines = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            lines.append(line)
    name = ""
    serves = 1
    ingredients: List[Ingredient] = []
    for line in lines:
        if line.lower().startswith("name:"):
            name = line.split(":", 1)[1].strip()
        elif line.lower().startswith("serves:"):
            serves = int(line.split(":", 1)[1].strip())
        else:
            parts = line.split()
            if len(parts) < 3:
                continue
            unit = parts[-1]
            qty = float(parts[-2])
            ing_name = " ".join(parts[:-2])
            ingredients.append(Ingredient(name=ing_name, quantity=qty, unit=unit))
    if not name:
        raise ValueError("recipe file missing name")
    return Recipe(name=name, serves=serves, ingredients=ingredients)

def cmd_recipe_add(store: Store, args) -> int:
    # store not used; use separate recipe store
    rs = RecipeStore()
    try:
        recipe = parse_recipe_file(args.file)
    except Exception as e:
        print(f"error: {e}", file=sys.stderr)
        return EXIT_FAIL
    rs.add(recipe)
    print(f"added: {recipe.name}")
    return EXIT_OK

def cmd_recipe_list(store: Store, args) -> int:
    rs = RecipeStore()
    for name in rs.list_names():
        print(name)
    return EXIT_OK

def can_cook_recipe(store: Store, recipe: Recipe, servings: int) -> Tuple[bool, List[str]]:
    # returns (can_cook, missing_messages)
    factor = servings / recipe.serves
    missing = []
    for ing in recipe.ingredients:
        needed = ing.quantity * factor
        # find batches
        batches = [i for i in store.items if i.name == ing.name]
        if not batches:
            missing.append(f"missing: {ing.name} {fmt_quantity(needed)} {ing.unit}")
            continue
        if not all(compatible(b.unit, ing.unit) for b in batches):
            missing.append(f"missing: {ing.name} {fmt_quantity(needed)} {ing.unit}")
            continue
        total = sum(convert(b.quantity, b.unit, ing.unit) for b in batches)
        if total < needed:
            short = needed - total
            missing.append(f"missing: {ing.name} {fmt_quantity(short)} {ing.unit}")
    return (len(missing) == 0, missing)

def cmd_cook(store: Store, args) -> int:
    rs = RecipeStore()
    recipe = rs.find(args.name)
    if recipe is None:
        print(f"error: no such recipe: {args.name}", file=sys.stderr)
        return EXIT_FAIL
    servings = args.servings if args.servings is not None else recipe.serves
    can, missing = can_cook_recipe(store, recipe, servings)
    if not can:
        for m in missing:
            print(m, file=sys.stderr)
        return EXIT_FAIL
    # consume ingredients
    factor = servings / recipe.serves
    for ing in recipe.ingredients:
        needed = ing.quantity * factor
        # similar to use logic
        batches = [i for i in store.items if i.name == ing.name]
        batches.sort(key=lambda b: (b.expires is None, b.expires or date.max, b.added))
        remaining = needed
        for b in batches:
            avail = convert(b.quantity, b.unit, ing.unit)
            take = min(avail, remaining)
            b.quantity = convert(avail - take, ing.unit, b.unit)
            remaining -= take
            if b.quantity <= 0:
                store.items.remove(b)
            if remaining <= 0:
                break
    store.save()
    print(f"cooked: {recipe.name}")
    return EXIT_OK

def cmd_can_cook(store: Store, args) -> int:
    rs = RecipeStore()
    names = []
    for recipe in rs.recipes:
        can, _ = can_cook_recipe(store, recipe, recipe.serves)
        if can:
            names.append(recipe.name)
    for n in sorted(names, key=str.lower):
        print(n)
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="shelflife", description=__doc__)
    p.add_argument("--version", action="version", version=f"shelflife {__version__}")
    p.add_argument("--store", type=Path, help="data file (default: $SHELFLIFE_STORE or ~/.shelflife.json)")
    sub = p.add_subparsers(dest="command", required=True)

    a = sub.add_parser("add", help="add something (tops up an item that exists)")
    a.add_argument("name")
    a.add_argument("quantity", type=positive_number)
    a.add_argument("unit")
    a.add_argument("--location", "-l")
    a.add_argument("--expires", "-e", type=parse_date)
    a.set_defaults(func=cmd_add)

    ls = sub.add_parser("list", help="show what there is")
    ls.add_argument("--location", "-l")
    ls.add_argument("--sort", choices=["name", "expires"], default="name")
    ls.add_argument("--json", action="store_true")
    ls.set_defaults(func=cmd_list)

    u = sub.add_parser("use", help="take some of an item")
    u.add_argument("name")
    u.add_argument("quantity", type=positive_number)
    u.add_argument("unit")
    u.set_defaults(func=cmd_use)

    r = sub.add_parser("remove", help="remove an item completely")
    r.add_argument("name")
    r.set_defaults(func=cmd_remove)

    e = sub.add_parser("expiring", help="what expires soon (or already has)")
    e.add_argument("--days", "-d", type=int, default=3)
    e.set_defaults(func=cmd_expiring)

    # recipe subcommands
    r = sub.add_parser("recipe", help="manage recipes")
    r_sub = r.add_subparsers(dest="subcommand", required=True)
    ra = r_sub.add_parser("add", help="add a recipe from file")
    ra.add_argument("file")
    ra.set_defaults(func=cmd_recipe_add)
    rl = r_sub.add_parser("list", help="list recipe names")
    rl.set_defaults(func=cmd_recipe_list)
    rc = r_sub.add_parser("cook", help="cook a recipe")
    rc.add_argument("name")
    rc.add_argument("--servings", type=int)
    rc.set_defaults(func=cmd_cook)
    cca = r_sub.add_parser("can-cook", help="list recipes that can be cooked now")
    cca.set_defaults(func=cmd_can_cook)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        store = Store(args.store or default_store_path())
        return args.func(store, args)
    except (StoreError, UnitError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return EXIT_USAGE if isinstance(e, UnitError) else EXIT_FAIL


if __name__ == "__main__":
    sys.exit(main())
