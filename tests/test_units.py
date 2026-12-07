import pytest

from shelflife.units import UnitError, compatible, convert, fmt_quantity, normalize


def test_convert_mass_and_volume():
    assert convert(1, "kg", "g") == 1000
    assert convert(250, "g", "kg") == 0.25
    assert convert(1.5, "l", "ml") == 1500


def test_convert_refuses_other_dimension():
    with pytest.raises(UnitError):
        convert(1, "kg", "l")


def test_aliases_and_unknown():
    assert normalize(" Grams ") == "g"
    assert normalize("st") == "pcs"
    with pytest.raises(UnitError):
        normalize("cups")


def test_compatible():
    assert compatible("g", "kg")
    assert not compatible("pcs", "g")


@pytest.mark.parametrize("q,text", [(1.0, "1"), (0.75, "0.75"), (1 / 3, "0.333"), (0.0, "0")])
def test_fmt_quantity(q, text):
    assert fmt_quantity(q) == text
