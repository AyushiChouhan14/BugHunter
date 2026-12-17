from samplelib import ops


def test_first_or_none():
    assert ops.first_or_none([]) is None, "empty returns None"
    assert ops.first_or_none([3, 4]) == 3
