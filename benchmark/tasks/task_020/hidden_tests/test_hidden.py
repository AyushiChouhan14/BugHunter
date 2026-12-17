from samplelib import ops


def test_count_from():
    assert ops.count_from(1, 4) == [1, 2, 3], "range stop is exclusive"
