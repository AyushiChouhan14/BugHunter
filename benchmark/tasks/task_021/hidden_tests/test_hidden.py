from samplelib import ops


def test_safe_div():
    assert ops.safe_div(4, 2) == 2
    assert ops.safe_div(1, 0) is None, "divide by zero returns None"
