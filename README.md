# shelflife

A small command-line tool that keeps track of food at home: what you have, how much,
where it is, and when it expires.

```sh
shelflife add flour 1 kg --location pantry --expires 2027-03-01
shelflife add milk 1 l --location fridge --expires 2026-12-10
shelflife list
shelflife use flour 250 g
shelflife expiring --days 3
```

Data is kept in a JSON file: `~/.shelflife.json`, or the path in `SHELFLIFE_STORE`,
or `--store PATH`. `SHELFLIFE_TODAY=YYYY-MM-DD` overrides today's date (for tests).

Units: `g`, `kg` (mass), `ml`, `l` (volume) and `pcs` (count).

## Development

```sh
pip install -e ".[test]"
pytest
```
