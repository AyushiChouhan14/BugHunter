from samplelib import ops


def test_is_negative():
    assert ops.is_negative(-1) is True, "-1 should be negative"
    assert ops.is_negative(0) is False
