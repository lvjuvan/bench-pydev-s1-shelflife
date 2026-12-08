"""Command-line interface."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

from . import __version__
from .models import Item
from .store import Store, StoreError
from .units import UnitError, fmt_quantity, normalize, compatible, convert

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
    item = store.find(args.name)
    if item is None:
        print(f"error: no such item: {args.name}", file=sys.stderr)
        return EXIT_FAIL
    # Normalize the unit provided by the user
    unit = normalize(args.unit)
    # Ensure the unit is compatible with the stored item's unit
    if not compatible(unit, item.unit):
        print(f"error: cannot use {unit} with item stored in {item.unit}", file=sys.stderr)
        return EXIT_USAGE
    # Convert the requested amount to the item's unit
    amount = convert(args.quantity, args.unit, item.unit)
    # Check if enough quantity is available
    if amount > item.quantity:
        print(f"error: only {fmt_quantity(item.quantity)} {item.unit} of {item.name} left",
              file=sys.stderr)
        return EXIT_FAIL
    # Subtract the amount and handle removal if depleted
    item.quantity -= amount
    if item.quantity <= 0:
        store.remove(item.name)
        print(f"used up: {item.name}")
    else:
        print(f"left: {item.describe()}")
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
