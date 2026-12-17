from samplelib import ops


def test_count_up():
    assert ops.count_up(3) == [0, 1, 2], "count_up(3)"
