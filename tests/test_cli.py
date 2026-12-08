import json


def test_add_and_list(run):
    assert run("add", "Flour", "1", "kg", "--expires", "2027-03-01")[0] == 0
    code, out, _ = run("list")
    assert code == 0
    assert "flour: 1 kg (pantry, expires 2027-03-01)" in out


def test_add_separate_batches_for_different_expiry(run):
    # Adding same item with different expiry dates should create separate batches
    run("add", "milk", "1", "l", "-l", "fridge", "-e", "2026-12-10")
    run("add", "milk", "1", "l", "-l", "fridge", "-e", "2026-12-05")
    items = run.items()
    # Expect two batches for milk
    assert len(items) == 2
    # Find batch with earlier expiry
    early = next(i for i in items if i["expires"] == "2026-12-05")
    assert early["quantity"] == 1
    # Find batch with later expiry
    later = next(i for i in items if i["expires"] == "2026-12-10")
    assert later["quantity"] == 1


def test_add_in_other_unit_is_refused(run):
    run("add", "rice", "2", "kg")
    code, _, err = run("add", "rice", "500", "g")
    assert code == 1
    assert "stored in kg" in err


def test_use_same_unit(run):
    run("add", "eggs", "12", "pcs")
    code, out, _ = run("use", "eggs", "4", "pcs")
    assert code == 0
    assert "eggs: 8 pcs" in out


def test_use_all_removes_item(run):
    run("add", "eggs", "2", "pcs")
    code, out, _ = run("use", "eggs", "2", "pcs")
    assert code == 0 and "used up" in out
    assert run.items() == []


def test_use_unknown_item(run):
    code, _, err = run("use", "caviar", "1", "g")
    assert code == 1 and "no such item" in err


def test_list_json_and_filter(run):
    run("add", "milk", "1", "l", "-l", "fridge")
    run("add", "pasta", "500", "g")
    code, out, _ = run("list", "--json", "--location", "fridge")
    data = json.loads(out)
    assert [d["name"] for d in data] == ["milk"]


def test_list_sort_by_expiry(run):
    run("add", "a", "1", "pcs", "-e", "2026-12-20")
    run("add", "b", "1", "pcs")
    run("add", "c", "1", "pcs", "-e", "2026-12-02")
    _, out, _ = run("list", "--sort", "expires")
    names = [line.split(":")[0] for line in out.splitlines()]
    assert names == ["c", "a", "b"]


def test_expiring(run):
    run("add", "milk", "1", "l", "-e", "2026-12-02")
    run("add", "yoghurt", "1", "pcs", "-e", "2026-11-30")
    run("add", "rice", "1", "kg", "-e", "2027-06-01")
    _, out, _ = run("expiring", "--days", "3")
    assert "EXPIRED: yoghurt" in out
    assert "in 1 days: milk" in out
    assert "rice" not in out


def test_unknown_unit_is_usage_error(run):
    code, _, err = run("add", "tea", "3", "cups")
    assert code == 2 and "unknown unit" in err


def test_remove(run):
    run("add", "tea", "20", "pcs")
    assert run("remove", "tea")[0] == 0
    assert run.items() == []
