from samplelib import ops


def test_first_n():
    assert ops.first_n([1, 2, 3, 4], 2) == [1, 2], "first 2 items"
