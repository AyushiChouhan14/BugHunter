from samplelib import ops


def test_values_equal():
    assert ops.values_equal(1, 1) is True
    assert ops.values_equal(1, 2) is False, "1 and 2 differ"
