from samplelib import ops


def test_first_fixed():
    assert ops.first_fixed([1, 2, 3, 4, 5]) == [1, 2, 3, 4]
