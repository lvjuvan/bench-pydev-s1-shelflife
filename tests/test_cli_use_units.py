import json

def test_use_different_unit_success(run):
    run("add", "flour", "1", "kg")
    code, out, _ = run("use", "flour", "250", "g")
    assert code == 0
    assert "flour: 0.75 kg" in out
    # ensure item left
    items = run.items()
    assert items[0]["quantity"] == 0.75
    assert items[0]["unit"] == "kg"

def test_use_different_unit_too_much(run):
    run("add", "flour", "1", "kg")
    code, _, err = run("use", "flour", "1500", "g")
    assert code == 1
    assert "only 1 kg" in err
    # item unchanged
    items = run.items()
    assert items[0]["quantity"] == 1

def test_use_incompatible_unit(run):
    run("add", "flour", "1", "kg")
    code, _, err = run("use", "flour", "2", "pcs")
    assert code == 2
    assert "cannot use pcs" in err
    # unchanged
    items = run.items()
    assert items[0]["quantity"] == 1
