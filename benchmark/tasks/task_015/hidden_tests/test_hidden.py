from samplelib import ops


def test_head():
    assert ops.head([7, 8, 9]) == [7], "head is the first item"
