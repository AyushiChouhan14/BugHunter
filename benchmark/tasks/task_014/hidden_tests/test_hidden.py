from samplelib import ops


def test_middle():
    assert ops.middle([0, 1, 2, 3]) == [1, 2], "middle slice"
