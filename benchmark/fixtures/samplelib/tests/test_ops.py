import pytest

from samplelib import ops


def test_is_positive():
    assert ops.is_positive(1) is True, "1 should be positive"
    assert ops.is_positive(0) is False
    assert ops.is_positive(-3) is False


def test_is_negative():
    assert ops.is_negative(-1) is True, "-1 should be negative"
    assert ops.is_negative(0) is False


def test_is_adult():
    assert ops.is_adult(18) is True, "18 is an adult"
    assert ops.is_adult(17) is False, "17 is not an adult"


def test_is_child():
    assert ops.is_child(12) is True
    assert ops.is_child(13) is False, "13 is not a child"


def test_is_senior():
    assert ops.is_senior(65) is True, "65 is a senior"
    assert ops.is_senior(64) is False


def test_at_most():
    assert ops.at_most(5, 5) is True
    assert ops.at_most(6, 5) is False, "6 is not at most 5"


def test_at_least():
    assert ops.at_least(5, 5) is True
    assert ops.at_least(4, 5) is False, "4 is not at least 5"


def test_values_equal():
    assert ops.values_equal(1, 1) is True
    assert ops.values_equal(1, 2) is False, "1 and 2 differ"


def test_values_differ():
    assert ops.values_differ(1, 2) is True
    assert ops.values_differ(1, 1) is False, "same values do not differ"


def test_has_items():
    assert ops.has_items([1]) is True
    assert ops.has_items([]) is False, "empty has no items"


def test_is_freezing():
    assert ops.is_freezing(0) is True, "0 is freezing"
    assert ops.is_freezing(1) is False


def test_is_boiling():
    assert ops.is_boiling(100) is True, "100 is boiling"
    assert ops.is_boiling(99) is False


def test_first_n():
    assert ops.first_n([1, 2, 3, 4], 2) == [1, 2], "first 2 items"


def test_middle():
    assert ops.middle([0, 1, 2, 3]) == [1, 2], "middle slice"


def test_head():
    assert ops.head([7, 8, 9]) == [7], "head is the first item"


def test_tail():
    assert ops.tail([0, 1, 2, 3]) == [2, 3], "tail drops the first two"


def test_first_fixed():
    assert ops.first_fixed([1, 2, 3, 4, 5]) == [1, 2, 3, 4]


def test_count_up():
    assert ops.count_up(3) == [0, 1, 2], "count_up(3)"


def test_count_fixed():
    assert ops.count_fixed() == [0, 1, 2]


def test_count_from():
    assert ops.count_from(1, 4) == [1, 2, 3], "range stop is exclusive"


def test_safe_div():
    assert ops.safe_div(4, 2) == 2
    assert ops.safe_div(1, 0) is None, "divide by zero returns None"


def test_first_or_none():
    assert ops.first_or_none([]) is None, "empty returns None"
    assert ops.first_or_none([3, 4]) == 3


def test_parse_positive():
    assert ops.parse_positive(2) == 2
    with pytest.raises(ValueError):
        ops.parse_positive(-1)


def test_require_key():
    assert ops.require_key({"a": 1}, "a") == 1
    with pytest.raises(KeyError):
        ops.require_key({}, "a")


def test_repeat():
    assert ops.repeat("ab") == "abab", "default times is 2"
    assert ops.repeat("a", 3) == "aaa"


def test_greet():
    assert ops.greet("Ada") == "Ada", "default is not excited"
    assert ops.greet("Ada", excited=True) == "Ada!"


def test_pad():
    assert ops.pad("ab") == "ab00", "default width is 4"
    assert ops.pad("abcd") == "abcd"
    assert ops.pad("abcde") == "abcde"


def test_step_by():
    assert ops.step_by(1) == 2, "default increment is 1"


def test_both():
    assert ops.both(True, False) is False
    assert ops.both(True, True) is True


def test_either():
    assert ops.either(False, False) is False, "neither is false"
    assert ops.either(True, False) is True


def test_in_bounds():
    assert ops.in_bounds(5, 1, 5) is True, "high bound is inclusive"
    assert ops.in_bounds(0, 1, 5) is False
    assert ops.in_bounds(6, 1, 5) is False


def test_can_ship():
    assert ops.can_ship(True, False) is True
    assert ops.can_ship(False, False) is False, "closed shop does not ship"
    assert ops.can_ship(True, True) is False


def test_balance_after():
    assert ops.balance_after(10, 3) == 7, "debit is subtracted"


def test_ratio():
    assert ops.ratio(1, 2) == 0.5


def test_labeled():
    assert ops.labeled("admin", "ada") == "admin-ada"


def test_has_prefix():
    assert ops.has_prefix("foobar", "foo") is True
    assert ops.has_prefix("foobar", "bar") is False
