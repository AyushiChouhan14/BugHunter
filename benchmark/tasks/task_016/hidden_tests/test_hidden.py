from samplelib import ops


def test_tail():
    assert ops.tail([0, 1, 2, 3]) == [2, 3], "tail drops the first two"
