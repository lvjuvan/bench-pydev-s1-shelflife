import json

import pytest

from shelflife.cli import main


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    """run("add", "flour", "1", "kg") -> (exit code, stdout, stderr)"""
    store = tmp_path / "store.json"
    monkeypatch.setenv("SHELFLIFE_STORE", str(store))
    monkeypatch.setenv("SHELFLIFE_TODAY", "2026-12-01")

    def _run(*argv):
        code = main(list(argv))
        out, err = capsys.readouterr()
        return code, out, err

    _run.store = store
    _run.items = lambda: json.loads(json.dumps(
        json.loads(store.read_text())["items"] if store.exists() else []))
    return _run
