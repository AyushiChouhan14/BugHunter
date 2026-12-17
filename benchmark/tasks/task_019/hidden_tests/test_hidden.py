from samplelib import ops


def test_count_fixed():
    assert ops.count_fixed() == [0, 1, 2]
